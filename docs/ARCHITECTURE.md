# Architecture (planned vs. implemented)

The design follows the **Case and Workflow Intelligence** pipeline from the course guide:
intake, state store, workflow orchestration, task/deadline monitoring, human workbench, audit record.

| Assignment 2 component | Implemented in | Status |
|---|---|---|
| Request Intake Service | `app/intake.py` | Implemented. Source channel and timestamp are mandatory. |
| Request Record & State Store | `app/store.py`, `app/db.py` (SQLite) | Implemented. |
| Workflow Orchestrator (GenAI-assisted) | `app/orchestrator.py` | Implemented as **rules-based** (`RulesProvider`). The provider is pluggable; no model is called. |
| Task & Queue Service | `app/tasks.py` | Implemented. Ownership and due dates are set by a person. |
| Deadline & SLA Monitor | `app/deadline.py` | Implemented. |
| Review Workbench | `app/review.py` | Implemented. Only module that can set `verified` or `resolved`. |
| Outcome & Audit Record | `app/audit.py` | Implemented. Append-only (database triggers). |
| Identity & Access Control (external) | `app/access.py`, login in `app/routes.py` | Prototype stand-in: seeded users, hashed passwords, role and department rules. |
| Notification Service (external) | `app/notify.py` | Stub. Can be switched off to prove overdue visibility does not depend on it. |

## Changes made during implementation, and why

1. **Restrictive vs. permissive status writes.** Assignment 2 said only the Workbench may write
   status. Building it showed that conflict detection and sensitive-category routing must put an
   item on hold the moment they happen, without waiting for a person. So `store.hold_status`
   lets rules set only *restrictive* states (conflicting, pending review); `store.set_status`
   (verified, resolved) needs a token only the Workbench holds. Nothing the system does can conclude anything.
2. **Item categories.** A category field (routine, budget, doctrine, ...) was added so Apostolic
   routing (FR-6) is a stated rule, not a guess. Sensitive categories are held for the Apostle at intake.
3. **Apostle sees only the Apostolic queue.** Makes "see only what genuinely requires Apostolic
   attention" (Assignment 1 goal) true in the access rules.
4. **Optimistic version check.** Each item carries a version; a review against an old version is
   refused (stale-state exception from Assignment 2).

## Authority boundary: how it is enforced

- `store.set_status` raises `AuthorityViolation` unless called with the token registered by `review.py`.
- `orchestrator.py` does not import `review` or call any status function. `tests/test_quality.py`
  checks this by parsing the source, so the boundary is checked structurally, not just by behavior.
- Item text is only keyword-matched, never executed or interpreted as instructions.
- No route or function exists for a doctrinal, disciplinary, or financial-approval decision.

## Out of scope (by design)

Real model calls, email/SMS delivery, real single sign-on, document extraction, multi-church support.
