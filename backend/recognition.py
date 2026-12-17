"""Which government department chose which startup. One record per problem, written when the officer marks a
final choice. Running the checks again does not remove it; deleting the problem does."""
import db


def record(problem: dict, startup: dict, chosen_at: str, sample: bool = False):
    product = db.get("products", startup.get("product_id", "")) or {}
    db.put("recognitions", problem["id"], {
        "problem_id": problem["id"], "problem_title": problem["title"], "department": problem["department"],
        "domain": problem["domain"], "startup_id": startup["id"], "company_name": startup["company_name"],
        "seller_id": startup.get("seller_id", ""), "product_id": startup.get("product_id", ""),
        "product_name": product.get("name", ""), "chosen_at": chosen_at, "sample": sample})


def rows() -> list[dict]:
    """Newest first."""
    return sorted(db.rows("recognitions"), key=lambda r: r["chosen_at"], reverse=True)


def of_seller(seller_id: str) -> list[dict]:
    return [r for r in rows() if r["seller_id"] == seller_id]


def of_product(product_id: str) -> list[dict]:
    return [r for r in rows() if r["product_id"] == product_id]
