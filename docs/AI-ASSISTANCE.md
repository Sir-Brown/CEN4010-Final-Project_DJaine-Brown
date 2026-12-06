# AI assistance log

Generative AI (Claude, Anthropic) assisted with this project. I remain responsible for the design
decisions, the code in this repository, and the claims in the report.

## What the AI did
- Proposed the module breakdown from my Assignment 2 architecture, and drafted code, tests, and documentation.
- Proposed the synthetic seed data and the demo script.

## What I reviewed, rejected, or changed
- I have double checked the app using both the scripted and browser methods and both methods produce the results observed in `docs/evidence/demo-output.txt`.
- All files not 100% created by me have been thoroughly reviewed to ensure accuracy and that they respect the framework introduced by my Assignment 2 document.
- Template rendering bug found by tests (macros lacked template context); fixed.
- A structural test flagged `demo.py` for referencing `set_status`; I kept the demo (it shows the block) and allow-listed that one file with a comment.
- A demo line printed the wrong audit row (first denial, not the latest); fixed.
- Test run with the authority check and the access check deliberately removed: tests failed as they should.

## Known limitations of the AI-assisted work
The suggestion layer is rules-based, not a language model. The prototype has had one short stakeholder review, with an associate pastor on 2026-12-04, and has not been reviewed by a Church Administrator.
