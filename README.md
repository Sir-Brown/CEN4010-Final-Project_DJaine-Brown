# Inter-Department Follow-Up Tracker

CEN 4010 Final Project, D'Jaine Brown. A small, source-traceable tracker for cross-department follow-up in a
multi-department church. It keeps one record of what is outstanding, who owns it, when it is due, and where the
information came from, and it **suggests but never decides**. All data in this repository is synthetic.

Repository: https://github.com/Sir-Brown/CEN4010-Final-Project_DJaine-Brown

## The problem
Requests that need more than one department (or the Apostle) travel through email, calls, spreadsheets, and
conversations. The Church Administrator and department heads rebuild the current state by hand before they can tell what
is missing, who owns the next step, or whether something needs the Apostle. (Full problem framing, stakeholders,
and requirements are in the Solution Design Report.)

## What the prototype demonstrates
- **Intake with a mandatory source** (channel + timestamp). No source, no item.
- **Conflicts are held, not overwritten**: a Finance figure that disagrees with the requesting department is kept beside the original and the item turns *Conflicting* until a person chooses.
- **Retained human authority**: only the Review Workbench can mark something verified or resolved. Doctrinal, disciplinary, financial-approval, and whole-church items go to an Apostolic queue that only the Apostle can act on.
- **Suggestions are labeled candidates** ("candidate - not yet reviewed") and never change a status.
- **Overdue indicators** that do not depend on the notification service.
- **Deny-by-default access** by department, with every denial logged.
- **Append-only audit history** of every action, with who and when.

## Architecture summary
Case and Workflow Intelligence pattern: Intake -> State Store -> Orchestrator (suggests) -> Task/Queue + Deadline Monitor -> Review Workbench (decides) -> Audit Record.
Details, changes from the plan, and how the authority boundary is enforced: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).
Requirement-to-code-to-test table: [docs/TRACEABILITY.md](docs/TRACEABILITY.md).

```
app/
  intake.py  store.py  tasks.py  deadline.py  review.py  audit.py
  orchestrator.py  access.py  notify.py  routes.py  seed.py  demo.py
  templates/  static/
tests/        40 tests: functional, quality attributes, web
docs/         architecture, traceability, demo path, AI log, screenshots, evidence
```

## Prerequisites
Python 3.11 or newer. No API keys or paid services are needed.

## Setup
```
git clone https://github.com/Sir-Brown/CEN4010-Final-Project_DJaine-Brown.git
cd CEN4010-Final-Project_DJaine-Brown
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
```
If you later see `No module named flask`, the dependencies are not installed in the Python you are running. Activate the virtual environment and run the `pip install` line again.

## Configuration
Optional environment variables (see `.env.example`; never commit a real `.env`):
`TRACKER_DB` (database file, default `tracker.db`), `SECRET_KEY` (session signing; random per start if unset),
`DEMO_PASSWORD` (password for the synthetic demo users, default `demo-pass`).

## Run
```
python -m app.seed                 # create the database with synthetic data
python -m flask --app app run      # http://127.0.0.1:5000
```
Sign in with any seeded user (for example `head.youth`, `head.finance`, `church.admin`, `apostle.sam`), password `demo-pass`.
Step-by-step walkthrough: [docs/DEMO.md](docs/DEMO.md). No browser? Run `python -m app.demo`.

## Test
```
python -m pytest -v
```
Expected: `40 passed`. Saved results: `docs/evidence/test-results.txt`.

## Evaluate it
1. Run the tests and the scripted demo.
2. Follow [docs/DEMO.md](docs/DEMO.md) in the browser and compare with the screenshots in `docs/screenshots/`.
3. Check [docs/TRACEABILITY.md](docs/TRACEABILITY.md) for the test behind each requirement.

## Data guidance
Only synthetic data is included. If you adapt this for a real church, use authorized data only, replace the demo users, and do not commit databases or credentials (`*.db` and `.env` are git-ignored).

## Known limitations
- Suggestions are **rules-based**; no language model is called (the provider interface allows one later).
- **NFR-2 (encryption in transit and at rest) and NFR-10 (availability) are not implemented.** Serve behind HTTPS and add monitoring before any real use.
- Login is a seeded-user stand-in, not single sign-on. The Flask development server is not for production.
- SQLite, one process, small data sets. The 3-second response check was run on the seeded data only.
- Notification delivery is a stub.
- Stakeholder review so far is one short walkthrough with an associate pastor (2026-12-04): the concept was received well, and they asked for an interface that is easier for people with limited technical experience and for more time to evaluate it. It has not been validated with a Church Administrator.

## License
MIT. See [LICENSE](LICENSE). Contributions: [CONTRIBUTING.md](CONTRIBUTING.md).
