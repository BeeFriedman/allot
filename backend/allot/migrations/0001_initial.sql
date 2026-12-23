-- Conventions:
--   * Money is a whole number of cents in a *_cents column. STRICT tables reject
--     fractional values, so a float like 10.5 cannot be stored.
--   * Dates are 'YYYY-MM-DD' text and months are 'YYYY-MM'. The CHECKs compare each
--     value with SQLite's own formatting of it, which rejects dates like 2027-02-30.
--   * "Repeats every interval_count interval_unit, starting on start_date":
--     biweekly is 2 week, quarterly is 3 month, yearly is 12 month. How short months,
--     weekends and holidays shift a date is undecided: see docs/data-model.md.
--   * Rows that are in use cannot be deleted. Archive or end them instead.

CREATE TABLE members (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL COLLATE NOCASE UNIQUE CHECK (trim(name) <> ''),
    is_archived INTEGER NOT NULL DEFAULT 0 CHECK (is_archived IN (0, 1))
) STRICT;

CREATE TABLE accounts (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL COLLATE NOCASE UNIQUE CHECK (trim(name) <> ''),
    kind TEXT NOT NULL CHECK (kind IN ('checking', 'savings', 'prepaid_debit')),
    -- NULL means the account is shared by the household.
    member_id INTEGER REFERENCES members (id),
    is_archived INTEGER NOT NULL DEFAULT 0 CHECK (is_archived IN (0, 1))
) STRICT;

-- Paychecks. For a raise, end this row and add a new one, so past months keep the
-- old amount. Twice-a-month pay is two monthly rows, one per payday.
CREATE TABLE income_sources (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL CHECK (trim(name) <> ''),
    member_id INTEGER NOT NULL REFERENCES members (id),
    -- Where it is deposited, if known.
    account_id INTEGER REFERENCES accounts (id),
    amount_cents INTEGER NOT NULL CHECK (amount_cents > 0),
    interval_count INTEGER NOT NULL CHECK (interval_count > 0),
    interval_unit TEXT NOT NULL CHECK (interval_unit IN ('week', 'month')),
    start_date TEXT NOT NULL CHECK (date(start_date) IS start_date),
    -- Last day it applies. NULL means it is ongoing.
    end_date TEXT CHECK (date(end_date) IS end_date),
    CHECK (end_date IS NULL OR end_date >= start_date)
) STRICT;

-- Named groups such as Groceries or Utilities, so a month can be compared per group.
CREATE TABLE categories (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL COLLATE NOCASE UNIQUE CHECK (trim(name) <> ''),
    kind TEXT NOT NULL CHECK (kind IN ('fixed', 'discretionary')),
    is_archived INTEGER NOT NULL DEFAULT 0 CHECK (is_archived IN (0, 1))
) STRICT;

-- Bills and planned spending. The amount is what we expect each time it comes due.
-- For a price change, end this row and add a new one.
CREATE TABLE expenses (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL CHECK (trim(name) <> ''),
    category_id INTEGER NOT NULL REFERENCES categories (id),
    -- The account or card it is usually paid from, if known.
    account_id INTEGER REFERENCES accounts (id),
    amount_cents INTEGER NOT NULL CHECK (amount_cents > 0),
    interval_count INTEGER NOT NULL CHECK (interval_count > 0),
    interval_unit TEXT NOT NULL CHECK (interval_unit IN ('week', 'month')),
    -- First due date.
    start_date TEXT NOT NULL CHECK (date(start_date) IS start_date),
    end_date TEXT CHECK (date(end_date) IS end_date),
    CHECK (end_date IS NULL OR end_date >= start_date)
) STRICT;

CREATE TABLE budget_months (
    id INTEGER PRIMARY KEY,
    month TEXT NOT NULL UNIQUE CHECK (strftime('%Y-%m', month || '-01') IS month),
    note TEXT NOT NULL DEFAULT ''
) STRICT;

-- One-off income such as gifts, refunds or bonuses. The month is stored separately
-- from the date so money received on Jan 31 can count toward February.
CREATE TABLE extra_income (
    id INTEGER PRIMARY KEY,
    budget_month_id INTEGER NOT NULL REFERENCES budget_months (id),
    description TEXT NOT NULL CHECK (trim(description) <> ''),
    amount_cents INTEGER NOT NULL CHECK (amount_cents > 0),
    received_on TEXT NOT NULL CHECK (date(received_on) IS received_on),
    member_id INTEGER REFERENCES members (id),
    account_id INTEGER REFERENCES accounts (id)
) STRICT;
