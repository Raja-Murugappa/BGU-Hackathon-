"""The shape of one finding. Every agent returns a list of these."""
from typing import Literal
from pydantic import BaseModel

Status = Literal["met", "not_met", "red_flag", "unanswered", "manual"]


class Finding(BaseModel):
    card_id: str                 # requirement card, or "GENERAL" if not about one card
    status: Status
    evidence_level: int = 0      # 0 claimed, 1 documented, 2 cross-checked, 3 independently tested
    reason: str
    evidence_file: str = ""
    evidence_quote: str = ""
    agent: str = ""
    code: str = ""               # short name of the problem found, e.g. "battery_physics"
    red_flag: bool = False       # costs RED_FLAG_PENALTY points
    patent_no: str = ""          # set by the patent agent, for the officer's InPASS check
    mismatch: bool = False       # claim disagrees with a document, costs MISMATCH_PENALTY points
