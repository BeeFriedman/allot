-- One-time changes to an expected amount. Zero means nothing is expected.
--
-- A CHECK cannot see other tables, so the API must reject overrides that don't fit the
-- schedule of their expense or income source. See docs/data-model.md.

-- One expense in one month, such as extra groceries in a holiday month. It replaces the
-- expense's whole total for that month, not the amount of each occurrence.
CREATE TABLE expense_overrides (
    id INTEGER PRIMARY KEY,
    expense_id INTEGER NOT NULL REFERENCES expenses (id),
    budget_month_id INTEGER NOT NULL REFERENCES budget_months (id),
    amount_cents INTEGER NOT NULL CHECK (amount_cents >= 0),
    note TEXT NOT NULL DEFAULT '',
    UNIQUE (expense_id, budget_month_id)
) STRICT;

-- One paycheck, such as a smaller one after unpaid days off. Paychecks are allocated one
-- at a time, so the app has to know which one changed, not just the month's total.
CREATE TABLE income_overrides (
    id INTEGER PRIMARY KEY,
    income_source_id INTEGER NOT NULL REFERENCES income_sources (id),
    -- The payday from the income source's schedule, before any move for a weekend or
    -- holiday.
    pay_date TEXT NOT NULL CHECK (date(pay_date) IS pay_date),
    amount_cents INTEGER NOT NULL CHECK (amount_cents >= 0),
    note TEXT NOT NULL DEFAULT '',
    UNIQUE (income_source_id, pay_date)
) STRICT;
