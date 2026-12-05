import json
from contextlib import closing

import pytest

import ledger
from demo import DATA, run


@pytest.fixture
def database():
    with closing(ledger.connect(":memory:")) as db:
        ledger.add_invoices(db, [("a", "Acorn", 10000), ("b", "Birch", 10000)])
        yield db


def test_ledger_matches_independent_fixture():
    assert run() == json.loads((DATA / "expected.json").read_text(encoding="utf-8"))


def test_receipt_id_collision_rolls_back_the_statement(database):
    entry = ("wire", "Acorn", 10000, "bank", None)
    ledger.import_statement(database, [entry])
    assert ledger.import_statement(database, [entry]) == 1
    with pytest.raises(ValueError, match="different"):
        ledger.import_statement(database, [("new", "Acorn", 1000, "bank", None),
                                           ("wire", "Acorn", 1001, "bank", None)])
    assert ledger.report(database)["originals"] == 1


def test_equal_amounts_use_customer_evidence_and_require_approval(database):
    ledger.import_statement(database, [("wire", "Birch", 10000, "bank", None)])
    assert ledger.suggest(database, "wire")["candidates"] == ["b"]
    assert ledger.invoice_balances(database) == {"a": 10000, "b": 10000}


def test_overallocation_is_rejected_without_changing_balances(database):
    ledger.import_statement(database, [("cash", "Acorn", 1000, "cash", None)])
    with pytest.raises(ValueError, match="exceed"):
        ledger.approve(database, "cash", [("a", 700), ("b", 700)])
    assert ledger.report(database)["unapplied_minor"] == 1000
    assert ledger.invoice_balances(database) == {"a": 10000, "b": 10000}


def test_reviewed_reversal_is_idempotent(database):
    ledger.import_statement(database, [("wire", "Acorn", 1000, "bank", None),
                                       ("returned", "Acorn", -1000, "reversal", "wire")])
    ledger.approve(database, "wire", [("a", 1000)])
    ledger.reverse(database, "returned")
    ledger.reverse(database, "returned")
    assert ledger.invoice_balances(database)["a"] == 10000
