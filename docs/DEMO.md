# Demonstration path

## A. Scripted (no browser): `python -m app.demo`
Walks one normal path and seven exception paths and prints what happened. Saved output: `docs/evidence/demo-output.txt`.

## B. In the browser
```
python -m app.seed        # creates tracker.db with synthetic data
python -m flask --app app run
```
Open http://127.0.0.1:5000 . Password for every demo user: `demo-pass` (or your `DEMO_PASSWORD`).

| Sign in as | Try this | You should see |
|---|---|---|
| `head.youth` | Dashboard -> Youth Summer Retreat | Three items, owner, due date, a red OVERDUE on the van report |
| `head.facilities` | Open "Confirm retreat venue" | Dashed suggestions labeled "candidate - not yet reviewed". Accept the owner, then Validate, then Resolve. History lists each step |
| `head.finance` | Open "Retreat budget estimate" | State Conflicting, both values shown. Validate is refused; use Correct to choose a value |
| `head.missions` | Open /items/1 | Access denied (403). Sign in as `church.admin` -> Audit log shows the denial |
| `church.admin` | Open "Review volunteer conduct policy wording", try Resolve | Refused: requires Apostolic review |
| `apostle.sam` | Apostolic queue | Only items awaiting a person's decision; Resolve is the Apostle's own action |
