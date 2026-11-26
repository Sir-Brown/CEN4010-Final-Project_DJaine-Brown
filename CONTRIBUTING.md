# Contributing

This is a course project and portfolio piece, but improvements are welcome.

1. Fork, then create a branch: `git checkout -b feature/short-name`.
2. Set up: `python -m venv .venv && source .venv/bin/activate && pip install -r requirements-dev.txt`.
3. Run `python -m pytest` before and after your change. All tests must pass.
4. Keep the design rules intact (see `docs/ARCHITECTURE.md`):
   - Only `app/review.py` may set `verified` or `resolved`.
   - `app/orchestrator.py` writes labeled candidates only.
   - Access is denied by default and every denial is logged.
   A change that weakens one of these needs a test change and a written reason in the pull request.
5. Add or update a test for every behavior change. Use only synthetic data. Never commit real names, personal data, or credentials.
6. Write clear commit messages (what changed and why), then open a pull request.
