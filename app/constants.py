"""Shared vocabulary: departments, roles, statuses, categories."""

DEPARTMENTS = [
    "Missions/Outreach",
    "Children & Youth Ministry",
    "Facilities & Operations",
    "Finance/Stewardship",
    "Communications/Media",
    "Pastoral Care",
]

ROLES = ("staff", "dept_head", "admin", "apostle")
REVIEW_ROLES = ("dept_head", "admin", "apostle")

CHANNELS = ("email", "phone", "meeting", "spreadsheet", "form", "manual")

# Fixed set of review states (NFR-4). Labels are what the UI shows.
STATUS_LABELS = {
    "unverified": "Unverified",
    "verified": "Verified",
    "conflicting": "Conflicting",
    "pending_dept_head_review": "Pending dept-head review",
    "pending_apostolic_review": "Pending Apostolic review",
    "resolved": "Resolved",
}
STATUSES = tuple(STATUS_LABELS)

# Restrictive states the system may set by rule. They only slow things down or
# ask a human to look; they never conclude anything. Permissive states
# (verified, resolved) are written only by the Review Workbench.
HOLD_STATUSES = ("conflicting", "pending_dept_head_review", "pending_apostolic_review")

SENSITIVE_CATEGORIES = ("doctrine", "discipline", "financial_approval", "whole_church")
CATEGORIES = ("routine", "scheduling", "budget", "information_request") + SENSITIVE_CATEGORIES

CANDIDATE_LABEL = "candidate — not yet reviewed"

QUEUE_DEPT_HEAD = "department_head"
QUEUE_APOSTOLIC = "apostolic"

# Fields a reviewer may correct, and the columns they map to.
CORRECTABLE_FIELDS = ("due_date", "field_value", "description", "title")
