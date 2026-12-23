-- A different expected amount for one expense in one month, such as extra groceries in
-- a holiday month. It replaces the expense's whole total for that month, not the
-- amount of each occurrence. Zero means nothing is expected that month.
CREATE TABLE expense_overrides (
    id INTEGER PRIMARY KEY,
    expense_id INTEGER NOT NULL REFERENCES expenses (id),
    budget_month_id INTEGER NOT NULL REFERENCES budget_months (id),
    amount_cents INTEGER NOT NULL CHECK (amount_cents >= 0),
    note TEXT NOT NULL DEFAULT '',
    UNIQUE (expense_id, budget_month_id)
) STRICT;
