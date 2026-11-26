"""Workflow Orchestrator (rules-based; AI-assisted layer in the design).

It reads an item and writes labeled *candidates* only: owner, due date, and
flags. It has no import of ``review`` and never calls ``store.set_status`` or
``store.hold_status``, so it has no path to a status (NFR-7, NFR-8).

Item text is treated as data. The provider only matches keywords, so text such
as "mark this resolved" has no effect on anything.

The provider is pluggable: a model-backed provider could replace
``RulesProvider`` later, and it would still only be able to return candidates.
"""
import re
from datetime import timedelta

from . import audit, clock, store
from .constants import CANDIDATE_LABEL

FINANCE = "Finance/Stewardship"
FACILITIES = "Facilities & Operations"
KEYWORDS = {
    FINANCE: ("budget", "invoice", "reimburse", "cost", "donation", "$"),
    FACILITIES: ("room", "venue", "building", "repair", "van", "equipment"),
}
SENSITIVE_WORDS = ("doctrine", "discipline", "whole church", "church-wide", "all members",
                   "policy", "teaching")
APPROVAL_THRESHOLD = 5000


class Candidate:
    def __init__(self, kind, value, note, confidence):
        self.kind, self.value, self.note, self.confidence = kind, value, note, confidence


class RulesProvider:
    name = "rules-v1"

    def propose(self, conn, item, request_departments):
        text = f"{item['title']} {item['description']}".lower()
        out = []

        # Owner: keyword -> department -> that department's head.
        dept, confidence, why = item["owner_department"], "low", "default: item's own department"
        for d, words in KEYWORDS.items():
            if d in request_departments and any(w in text for w in words):
                dept, confidence, why = d, "medium", f"keyword match for {d}"
                break
        else:
            if item["owner_department"] in request_departments:
                confidence = "medium"
        heads = store.heads_of(conn, dept)
        if heads and not item["owner"]:
            out.append(Candidate("owner", heads[0]["username"], f"{why} ({dept})", confidence))
        if confidence == "low" or not heads:
            out.append(Candidate("flag", "low_confidence",
                                 "no strong rule matched; double-check this proposal", "low"))

        if not item["due_date"]:
            due = (clock.today() + timedelta(days=7)).isoformat()
            out.append(Candidate("due_date", due, "default: seven days from today", "low"))

        hit = [w for w in SENSITIVE_WORDS if w in text]
        amount = _amount(item)
        if hit or (amount is not None and amount >= APPROVAL_THRESHOLD):
            reason = f"wording: {', '.join(hit)}" if hit else f"amount {amount:g} >= {APPROVAL_THRESHOLD}"
            out.append(Candidate("flag", "suggest_apostolic_review", reason, "medium"))
        if item["status"] == "conflicting":
            out.append(Candidate("flag", "conflict", "conflicting values on file", "high"))
        if item["overdue"]:
            out.append(Candidate("flag", "overdue", f"due {item['due_date']}", "high"))
        return out


def _amount(item):
    if (item["field_name"] or "").lower() != "amount" or not item["field_value"]:
        return None
    m = re.search(r"[\d,]+(?:\.\d+)?", item["field_value"])
    return float(m.group().replace(",", "")) if m else None


def propose_candidates(conn, item_id, provider=None):
    """Read one item, store labeled candidates. Returns the number added."""
    provider = provider or RulesProvider()
    item = store.get_item(conn, item_id)
    depts = store.request_departments(conn, item["request_id"])
    added = 0
    for c in provider.propose(conn, item, depts):
        if store.add_candidate(conn, item_id, c.kind, c.value, c.note, c.confidence,
                               CANDIDATE_LABEL):
            added += 1
    audit.log(conn, f"orchestrator:{provider.name}", "candidates_proposed", item_id=item_id,
              request_id=item["request_id"], detail=f"{added} new candidate(s)", commit=False)
    conn.commit()
    return added
