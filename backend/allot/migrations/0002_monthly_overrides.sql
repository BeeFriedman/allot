-- A different expected amount for one expense or paycheck in one month, such as extra
-- groceries in a holiday month or a smaller paycheck after unpaid days off. It replaces
-- the row's whole total for that month, not the amount of each occurrence. Zero means
-- nothing is expected that month.
--
-- A CHECK cannot see other tables, so the API must reject an override for a month
-- outside the row's start and end dates. See docs/data-model.md.

CREATE TABLE expense_overrides (
    id INTEGER PRIMARY KEY,
    expense_id INTEGER NOT NULL REFERENCES expenses (id),
    budget_month_id INTEGER NOT NULL REFERENCES budget_months (id),
    amount_cents INTEGER NOT NULL CHECK (amount_cents >= 0),
    note TEXT NOT NULL DEFAULT '',
    UNIQUE (expense_id, budget_month_id)
) STRICT;

CREATE TABLE income_overrides (
    id INTEGER PRIMARY KEY,
    income_source_id INTEGER NOT NULL REFERENCES income_sources (id),
    budget_month_id INTEGER NOT NULL REFERENCES budget_months (id),
    amount_cents INTEGER NOT NULL CHECK (amount_cents >= 0),
    note TEXT NOT NULL DEFAULT '',
    UNIQUE (income_source_id, budget_month_id)
) STRICT;
