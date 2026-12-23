# Data model

The schema is plain SQL in [`backend/allot/migrations`](../backend/allot/migrations).
The database itself enforces the rules below, except those listed under
[Rules the API must enforce](#rules-the-api-must-enforce).

| Spreadsheet                             | Table                                                |
| --------------------------------------- | ---------------------------------------------------- |
| One sheet per month                     | `budget_months`                                      |
| Fixed Expenses, Discretionary Expenses  | `expenses`, grouped by `categories`                  |
| Fixed Income                            | `income_sources`                                     |
| Extra Income                            | `extra_income`                                       |
| "Expected" sheet                        | Worked out from the amounts and schedules in `income_sources` and `expenses`, plus any `income_overrides` and `expense_overrides` |

Two more tables describe the household: `members`, and `accounts` (checking,
savings and prepaid debit cards). An account with no member is shared.

Each expense belongs to one category, a named group such as Groceries, Utilities or
Gas. The category, not the expense, is marked `fixed` or `discretionary`. That lets
the monthly view compare each group as well as the two totals.

## Rules

- **Money** is a whole number of cents and always positive, except that an override
  can be zero. The table says whether it is income or spending.
- **Dates** are `YYYY-MM-DD` and months are `YYYY-MM`.
- **Schedules** are data: repeat every `interval_count` `interval_unit`s from
  `start_date`. Weeks and months are the only units.

  | Schedule      | `interval_count` | `interval_unit` |
  | ------------- | ---------------- | --------------- |
  | Biweekly      | 2                | `week`          |
  | Monthly       | 1                | `month`         |
  | Quarterly     | 3                | `month`         |
  | Yearly        | 12               | `month`         |
  | Twice a month | Two monthly rows, one per payday  | |

- **Changing an amount:** set `end_date` on the old row and add a new one. Editing
  the amount in place would also change what past months expected.
- **Changing one month only:** add an `expense_overrides` or `income_overrides` row for
  that month, for example for holiday groceries or a paycheck with unpaid days off. It
  replaces the row's whole total for the month, even if it comes due several times:
  for biweekly pay, enter what all of that month's paychecks add up to. Zero means
  nothing is expected. Other months don't change.
- **One-off bills:** add an expense with the same `start_date` and `end_date`, so it
  comes due once. Use an override instead when the bill adds to an existing expense.
- **Deleting:** a row that others point at can't be deleted. Archive members,
  accounts and categories instead.
- **Extra income** has both a date and a budget month, so money received on
  January 31 can count toward February.

## Rules the API must enforce

The database can't check these, because they compare rows in different tables. Part 3
must enforce each one, with tests.

- An override's month must overlap the dates its expense or income source applies. For
  example, groceries that ended in March can't have an override for April.
- Changing `start_date` or `end_date` must be rejected if it would leave an existing
  override outside those dates.

## Open questions

The schema stores when a schedule starts and how often it repeats. It does not say
what happens in these cases, and nothing should assume an answer until one is chosen
and written here.

- **Short months.** A monthly item that starts on the 29th, 30th or 31st has no
  matching day in some months. Does it move to the last day of the month, move to the
  1st of the next month, or get skipped? If it moves to the last day, does it return
  to its original day the month after?
- **Weekends and holidays.** Does a payday or due date that lands on one move earlier,
  move later, or stay put? Paychecks and bills may need different answers, and
  employers and billers differ, so this may have to be a setting on each row. Holidays
  would also need a local list, since the app makes no network calls.

Moving a date can move it into another month. That affects the monthly view (part 4)
as well as the planning engine, so the parts that change a month's expected total need
an answer before part 4.

## Changing the schema

Add the next numbered file, such as `0003_add_actuals.sql`, and run `make migrate`.
Don't edit a migration once it is merged, because existing databases won't run it
again. Leave out `BEGIN` and `COMMIT`: all pending migrations run in one transaction,
and a failure leaves the database unchanged.

Actual amounts per month and paycheck allocations are not here yet. They arrive as
their own migrations with the features that use them. Account and card balances are
planned too, but wait until forecasting is built.
