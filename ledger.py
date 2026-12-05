import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path


def connect(path):
    database = sqlite3.connect(path, timeout=10)
    database.executescript(Path(__file__).with_name("schema.sql").read_text(encoding="utf-8"))
    return database


@contextmanager
def write(database):
    with database:
        database.execute("BEGIN IMMEDIATE")
        yield


def add_invoices(database, rows):
    with database:
        database.executemany("INSERT INTO invoices VALUES (?, ?, ?)", rows)


def import_statement(database, rows):
    replays = 0
    with write(database):
        for row in rows:
            identifier, payer, amount, channel, original = row
            if not isinstance(identifier, str) or not identifier or not isinstance(payer, str) or not payer.strip():
                raise ValueError("Entry ID and payer are required")
            if type(amount) is not int:
                raise ValueError("Use integer minor currency units")
            saved = database.execute("SELECT * FROM receipts WHERE id = ?", (identifier,)).fetchone()
            if saved is not None:
                if saved != tuple(row):
                    raise ValueError("An existing bank ID has different values")
                replays += 1
                continue
            if channel == "reversal":
                previous = database.execute("SELECT amount FROM receipts WHERE id = ?", (original,)).fetchone()
                if previous is None or previous[0] != -amount:
                    raise ValueError("A reversal must reference one original positive entry in full")
            database.execute("INSERT INTO receipts VALUES (?, ?, ?, ?, ?)", row)
    return replays


def invoice_balances(database):
    return dict(database.execute(
        "SELECT i.id, i.amount - COALESCE(SUM(a.amount), 0) FROM invoices i "
        "LEFT JOIN allocations a ON a.invoice = i.id GROUP BY i.id ORDER BY i.id"
    ))


def suggest(database, receipt):
    with write(database):
        entry = database.execute("SELECT payer, amount, channel FROM receipts WHERE id = ?", (receipt,)).fetchone()
        if entry is None or entry[2] != "bank":
            raise ValueError("A bank entry is required")
        balances = invoice_balances(database)
        candidates = [key for (key,) in database.execute(
            "SELECT id FROM invoices WHERE customer = ? ORDER BY id", (entry[0],)
        ) if balances[key] > 0]
        reason = "review_required"
        if len(candidates) == 1 and entry[1] <= balances[candidates[0]]:
            reason = "single_customer_invoice"
        database.execute("INSERT OR REPLACE INTO proposals VALUES (?, ?, ?)",
                         (receipt, json.dumps(candidates), reason))
    return {"candidates": candidates, "reason": reason}


def approve(database, receipt, parts):
    with write(database):
        entry = database.execute("SELECT amount FROM receipts WHERE id = ?", (receipt,)).fetchone()
        if not entry or entry[0] <= 0 or not parts:
            raise ValueError("A positive receipt and allocations are required")
        if database.execute("SELECT 1 FROM allocations WHERE receipt = ?", (receipt,)).fetchone():
            raise ValueError("Receipt was already approved")
        balances = invoice_balances(database)
        invoices = set()
        total = 0
        for invoice, part in parts:
            if invoice in invoices or type(part) is not int or not 0 < part <= balances.get(invoice, 0):
                raise ValueError("Allocation exceeds the open balance or repeats an invoice")
            invoices.add(invoice)
            total += part
        if total > entry[0]:
            raise ValueError("Allocations exceed receipt amount")
        database.executemany("INSERT INTO allocations VALUES (?, ?, ?)",
                             ((receipt, invoice, part) for invoice, part in parts))


def reverse(database, receipt):
    with write(database):
        row = database.execute("SELECT reverses FROM receipts WHERE id = ? AND channel = 'reversal'",
                               (receipt,)).fetchone()
        if row is None:
            raise ValueError("Expected an imported reversal")
        allocations = database.execute("SELECT invoice, amount FROM allocations WHERE receipt = ?", row).fetchall()
        if not allocations:
            raise ValueError("Review the original allocation before applying the reversal")
        database.executemany("INSERT OR IGNORE INTO allocations VALUES (?, ?, ?)",
                             ((receipt, invoice, -amount) for invoice, amount in allocations))


def report(database):
    balances = invoice_balances(database)
    original_count, receipt_sum = database.execute("SELECT COUNT(*), COALESCE(SUM(amount), 0) FROM receipts").fetchone()
    allocated, = database.execute("SELECT COALESCE(SUM(amount), 0) FROM allocations").fetchone()
    return {"originals": original_count, "balances": balances, "unapplied_minor": receipt_sum - allocated,
            "outstanding_minor": sum(balances.values())}
