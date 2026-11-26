# Traceability: requirement -> component -> code -> test

Run `python -m pytest -v` to reproduce. Saved output: `docs/evidence/test-results.txt`.

| Req | Component | Code | Test(s) |
|---|---|---|---|
| FR-1 source recorded | Intake, State Store | `intake._validate_source`, `submit_request` | `test_fr1_item_traceable_to_source`, `test_fr1_intake_rejects_missing_source` |
| FR-2 items, owner, due visible together | Task & Queue, State Store | `routes.request_view`, `templates/request.html` | `test_fr2_request_lists_items_owner_dept_due`, `test_nfr5_items_owner_due_visible_from_landing_in_two_clicks` |
| FR-3 three distinct states | State Store, Workbench | `constants.STATUS_LABELS`, badge CSS | `test_fr3_distinct_states`, `test_web_labels_candidates_and_states` |
| FR-4 conflict flagged, not overwritten | Intake, Orchestrator | `intake.submit_update` | `test_fr4_conflict_flagged_not_overwritten`, `test_fr4_matching_update_is_not_a_conflict` |
| FR-5 correction with who/when | Workbench, Audit | `review.submit_review` (`correct`) | `test_fr5_correction_history`, `test_fr5_validate_blocked_while_conflicting` |
| FR-6 Apostolic routing, no auto-resolve | Workbench, Task & Queue | `review.submit_review`, `intake` routing | `test_fr6_*` (3 tests), `test_web_apostolic_queue_visibility` |
| FR-7 overdue indicator | Deadline Monitor | `deadline.scan` | `test_fr7_*` (3 tests) |
| FR-8 restricted visibility | Access Control | `access.py` | `test_fr8_cross_department_denied_and_logged`, `test_web_unauthorized_view_is_403_and_logged` |
| FR-9 reconstructable history | Audit, State Store | `audit.history` | `test_fr9_history_reconstructs_status` |
| NFR-1 privacy, 100% denials logged | Access Control | `access.deny` | `test_nfr1_every_denial_is_logged`, `test_nfr1_denial_leaks_no_content` |
| NFR-2 auth, role-based login | Access Control | `routes.login`, CSRF check | `test_nfr2_*` (2 tests). **Encryption in transit/at rest: not implemented** |
| NFR-3 source traceability | Intake | schema `NOT NULL` source columns | `test_nfr3_all_items_have_source` |
| NFR-4 fixed state labels | State Store | `constants.STATUSES` | `test_nfr4_every_item_has_fixed_state` |
| NFR-5 within 3 clicks | UI | dashboard -> request page (1 click) | `test_nfr5_items_owner_due_visible_from_landing_in_two_clicks` |
| NFR-6 under 3 seconds | UI | | `test_nfr6_status_view_loads_under_3_seconds` (small data set only) |
| NFR-7 candidates labeled, never auto-promoted | Orchestrator | `orchestrator.py`, `store.hold_status` | `test_nfr7_*` (3 tests, incl. prompt-injection) |
| NFR-8 no decision capability | Workbench, Orchestrator | `store.set_status` token | `test_nfr8_*` (3 tests) |
| NFR-9 audit with identity and time | Audit | append-only triggers | `test_nfr9_*` (2 tests) |
| NFR-10 availability | n/a | **Not implemented** (needs deployment and monitoring) | none |

Also tested: stale concurrent review (`test_stale_review_is_rejected_not_overwritten`), orchestrator
low-confidence marking, assignment rules (`test_assignment_requires_human_and_valid_owner`).

I also deliberately broke the authority check and the access check once to confirm the tests fail
when the rules are removed (the corresponding tests failed; code was then restored).
