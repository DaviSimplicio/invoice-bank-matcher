import json
from contextlib import closing
from pathlib import Path

import ledger

DATA = Path(__file__).with_name("data")


def run():
    case = json.loads((DATA / "ledger.json").read_text(encoding="utf-8"))
    with closing(ledger.connect(":memory:")) as database:
        ledger.add_invoices(database, case["invoices"])
        ledger.import_statement(database, case["statements"][0])
        manual = [identifier for identifier, *_ in case["statements"][0]
                  if ledger.suggest(database, identifier)["reason"] == "review_required"]
        replay = ledger.import_statement(database, case["statements"][1])
        for identifier, parts in case["approvals"]:
            ledger.approve(database, identifier, parts)
        ledger.reverse(database, "wire-b-reversed")
        return ledger.report(database) | {"overlap_replays": replay, "unresolved_before_review": manual}


if __name__ == "__main__":
    observed = run()
    print(json.dumps(observed, indent=2))
    if observed != json.loads((DATA / "expected.json").read_text(encoding="utf-8")):
        raise SystemExit("Ledger does not reconcile to the expected fixture")
