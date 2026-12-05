PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS invoices (
    id TEXT PRIMARY KEY,
    customer TEXT NOT NULL,
    amount INTEGER NOT NULL CHECK (amount > 0)
);

CREATE TABLE IF NOT EXISTS receipts (
    id TEXT PRIMARY KEY,
    payer TEXT NOT NULL,
    amount INTEGER NOT NULL,
    channel TEXT NOT NULL CHECK (channel IN ('bank', 'cash', 'reversal')),
    reverses TEXT UNIQUE REFERENCES receipts(id),
    CHECK ((amount > 0 AND channel != 'reversal' AND reverses IS NULL) OR
           (amount < 0 AND channel = 'reversal' AND reverses IS NOT NULL))
);

CREATE TABLE IF NOT EXISTS proposals (
    receipt TEXT PRIMARY KEY REFERENCES receipts(id),
    candidates TEXT NOT NULL,
    reason TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS allocations (
    receipt TEXT NOT NULL REFERENCES receipts(id),
    invoice TEXT NOT NULL REFERENCES invoices(id),
    amount INTEGER NOT NULL CHECK (amount != 0),
    PRIMARY KEY (receipt, invoice)
);
