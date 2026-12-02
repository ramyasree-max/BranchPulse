
CREATE TABLE IF NOT EXISTS branch (
    branch_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    city TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS calendar_day (
    day DATE PRIMARY KEY
);

CREATE TABLE IF NOT EXISTS bank_transaction (
    transaction_id TEXT PRIMARY KEY,
    branch_id TEXT NOT NULL REFERENCES branch(branch_id),
    day DATE NOT NULL REFERENCES calendar_day(day),
    channel TEXT NOT NULL CHECK (channel IN ('UPI','ATM','Branch','Mobile')),
    status TEXT NOT NULL CHECK (status IN ('Success','Failed','Pending')),
    amount_paise BIGINT NOT NULL CHECK (amount_paise > 0),
    processing_seconds INTEGER CHECK (processing_seconds >= 0)
);

CREATE INDEX IF NOT EXISTS bank_transaction_day_branch
ON bank_transaction(day, branch_id);
