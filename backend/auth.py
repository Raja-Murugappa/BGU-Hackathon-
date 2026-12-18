"""Logins. There are two kinds of account and neither has an email address:
  * government: an Officer ID and a password. Officers are added by the administrator, never by the website.
  * startup: a username and a password. One startup account owns exactly one company (a seller).
Passwords are kept as salted scrypt hashes. A login gives a random token that the website sends in the Authorization
header. Only a hash of the token is stored, so a copy of the database cannot be used to sign in.

From this folder (each asks for the password):
  python auth.py officer <officer-id> "<name>"       add a government officer
  python auth.py company <username> <company-id>     give a login to a company registered before logins existed"""
import hashlib
import hmac
import re
import secrets
import sys
import time
from fastapi import HTTPException, Request
import config
import db
import sellers

ROLES = ("government", "startup")
SESSION_SECONDS = 12 * 3600
NAME = re.compile(r"[a-z0-9][a-z0-9._-]{2,29}")        # 3 to 30 characters. No "@", so an email address is not accepted.
MIN_PASSWORD, MAX_PASSWORD = 8, 128
ATTEMPTS, WINDOW = 8, 600                               # this many wrong passwords in 10 minutes locks that ID for a while

# The sample accounts of the prototype. SAMPLE_LOGINS=0 in backend/.env removes them.
SAMPLE = {"government": ("officer", "officer123", "Sample officer (fictional)"), "startup_password": "startup123"}

_failures: dict[str, list[float]] = {}


# ---------------- passwords ----------------
def hash_password(password: str, salt: bytes | None = None) -> dict:
    salt = salt or secrets.token_bytes(16)
    return {"salt": salt.hex(), "hash": hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32).hex()}


def right_password(password: str, stored: dict) -> bool:
    return hmac.compare_digest(hash_password(password, bytes.fromhex(stored["salt"]))["hash"], stored["hash"])


_NOBODY = hash_password(secrets.token_hex(8))          # an unknown ID costs the same time as a wrong password


# ---------------- accounts ----------------
def key(role: str, username: str) -> str:
    return f"{role}:{username.strip().lower()}"


def public(account: dict) -> dict:
    """What the website may know about a signed-in user."""
    out = {"role": account["role"], "username": account["username"], "name": account["name"]}
    if account["role"] == "startup":
        out["seller_id"] = account["seller_id"]
        try:
            out["name"] = sellers.load(account["seller_id"])["company_name"]
        except KeyError:
            pass
    return out


def add_account(role: str, username: str, password: str, name: str, seller_id: str = "") -> dict:
    account = {"role": role, "username": username, "name": name, "password": hash_password(password)}
    if role == "startup":
        account["seller_id"] = seller_id
    db.put("accounts", key(role, username), account)
    return account


def check_new(username: str, password: str) -> str:
    """The cleaned username, or a ValueError the website shows to the person."""
    username = username.strip().lower()
    if not NAME.fullmatch(username):
        raise ValueError("The username needs 3 to 30 letters, digits, dots, dashes or underscores. An email address is not used here.")
    if not MIN_PASSWORD <= len(password) <= MAX_PASSWORD:
        raise ValueError(f"The password needs at least {MIN_PASSWORD} characters")
    return username


def register(username: str, password: str, company_name: str, about: str = "") -> tuple[str, dict]:
    """A new startup account and its company. Returns the session token and the user."""
    username = check_new(username, password)
    if db.get("accounts", key("startup", username)):
        raise ValueError("That username is already taken")
    seller = sellers.create({"company_name": company_name, "about": about, "details": {}})
    account = add_account("startup", username, password, seller["company_name"], seller["id"])
    return start_session(account), public(account)


def seed():
    """The sample officer and one sample login for each sample company. Safe to run again."""
    if not config.SAMPLE_LOGINS:
        return
    officer, password, name = SAMPLE["government"]
    if not db.get("accounts", key("government", officer)):
        add_account("government", officer, password, name)
    for seller in db.rows("sellers"):
        username = seller["id"][1:].lower()
        if seller.get("sample") and not db.get("accounts", key("startup", username)):
            add_account("startup", username, SAMPLE["startup_password"], seller["company_name"], seller["id"])


def samples() -> dict:
    """What the login pages show so a visitor can try the prototype. Empty when SAMPLE_LOGINS=0."""
    if not config.SAMPLE_LOGINS:
        return {}
    officer, password, name = SAMPLE["government"]
    companies = [{"username": s["id"][1:].lower(), "name": s["company_name"]} for s in db.rows("sellers") if s.get("sample")]
    return {"government": {"username": officer, "password": password, "name": name},
            "startup": {"password": SAMPLE["startup_password"], "companies": sorted(companies, key=lambda c: c["name"])}}


# ---------------- sessions ----------------
def digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def start_session(account: dict) -> str:
    now = time.time()
    for old in db.rows("sessions"):                    # expired sessions are cleared whenever someone signs in
        if old["expires"] < now:
            db.delete("sessions", old["id"])
    token = secrets.token_urlsafe(32)
    db.put("sessions", digest(token), {"id": digest(token), "account": key(account["role"], account["username"]),
                                       "expires": now + SESSION_SECONDS})
    return token


def login(role: str, username: str, password: str) -> tuple[str, dict]:
    if role not in ROLES:
        raise ValueError("Choose government or startup")
    who = key(role, username)
    now = time.time()
    recent = [t for t in _failures.get(who, []) if now - t < WINDOW]
    if len(recent) >= ATTEMPTS:
        raise HTTPException(429, "Too many wrong attempts. Wait a few minutes and try again.")
    account = db.get("accounts", who) if len(password) <= MAX_PASSWORD else None
    if not right_password(password, account["password"] if account else _NOBODY) or not account:
        _failures[who] = recent + [now]
        if len(_failures) > 5000:                      # never let a stream of made-up IDs grow this without end
            _failures.clear()
        raise HTTPException(401, "Wrong ID or password")
    _failures.pop(who, None)
    return start_session(account), public(account)


def logout(request: Request):
    token = token_of(request)
    if token:
        db.delete("sessions", digest(token))


def token_of(request: Request) -> str:
    header = request.headers.get("authorization", "")
    return header[7:].strip() if header[:7].lower() == "bearer " else ""


def current(request: Request) -> dict | None:
    """The signed-in user, or None."""
    token = token_of(request)
    session = db.get("sessions", digest(token)) if token else None
    if not session or session["expires"] < time.time():
        return None
    account = db.get("accounts", session["account"])
    return public(account) if account else None


# ---------------- who may do what (used as FastAPI dependencies) ----------------
def signed_in(request: Request) -> dict:
    user = current(request)
    if not user:
        raise HTTPException(401, "Please log in")
    return user


def government(request: Request) -> dict:
    user = signed_in(request)
    if user["role"] != "government":
        raise HTTPException(403, "This is only for government officers")
    return user


def startup(request: Request) -> dict:
    user = signed_in(request)
    if user["role"] != "startup":
        raise HTTPException(403, "This is only for startups")
    return user


def owns(user: dict | None, seller_id: str) -> bool:
    return bool(user) and user["role"] == "startup" and user["seller_id"] == seller_id


if __name__ == "__main__":
    import getpass
    if len(sys.argv) == 4 and sys.argv[1] == "officer":
        who, name, secret = sys.argv[2], sys.argv[3], getpass.getpass("Password: ")
        add_account("government", check_new(who, secret), secret, name)
        print(f"Officer {who.strip().lower()} can now log in.")
    elif len(sys.argv) == 4 and sys.argv[1] == "company":          # a company registered before logins existed
        who, company = sys.argv[2], sys.argv[3]
        secret = getpass.getpass("Password: ")
        who = check_new(who, secret)
        if db.get("accounts", key("startup", who)):
            sys.exit("That username is already taken")
        if any(a["role"] == "startup" and a["seller_id"] == company for a in db.rows("accounts")):
            sys.exit("That company already has a login")
        add_account("startup", who, secret, sellers.load(company)["company_name"], company)
        print(f"{who} can now log in as that company.")
    else:
        print(__doc__)
