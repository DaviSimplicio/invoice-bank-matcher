# Invoice Bank Matcher

Receivables teams can confuse similar bank deposits or lose track of partial settlements. This SQLite ledger keeps statement entries, suggested matches and reviewed allocations separate.

## Quick start

Use Python 3.14. Create a virtual environment and run the synthetic demonstration.

```
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements-dev.txt
python -m demo
```

On macOS or Linux use `source .venv/bin/activate` to activate the environment.

## Example

The synthetic ledger imports six original entries and ignores one overlapping statement line. The final report shows invoice `B1` reopened after a reversal and a total outstanding balance of 20000 minor currency units.

## Tests

```
python -m pytest -q
python -m ruff check .
```

## Limits

The ledger uses one currency and full reversals. An operator must confirm every allocation. The demo uses synthetic bank and cash entries and writes no payment instructions.
