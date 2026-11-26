# AI assistance log

Generative AI (Claude, Anthropic) assisted with this project. I remain responsible for the design
decisions, the code in this repository, and the claims in the report.

## What the AI did
- Proposed the module breakdown from my Assignment 2 architecture, and drafted code, tests, and documentation.
- Proposed the synthetic seed data and the demo script.

## What I reviewed, rejected, or changed
<!-- D'JAINE: replace this block with your own notes. Examples of what graders look for:
     - which AI-proposed behavior you changed, and why;
     - what you checked line by line (access control, authority boundary);
     - bugs you or the tests found. -->
- Template rendering bug found by tests (macros lacked template context); fixed.
- A structural test flagged `demo.py` for referencing `set_status`; I kept the demo (it shows the block) and allow-listed that one file with a comment.
- A demo line printed the wrong audit row (first denial, not the latest); fixed.
- Test run with the authority check and the access check deliberately removed: tests failed as they should.

## Known limitations of the AI-assisted work
The suggestion layer is rules-based, not a language model. Nothing here has been reviewed by a real church administrator.
