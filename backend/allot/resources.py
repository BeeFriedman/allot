"""Every table the API exposes. Views that combine tables belong in their own router."""

from allot import models, rules
from allot.crud import Resource

RESOURCES = [
    Resource("members", "members", "member", models.MemberIn, models.Member),
    Resource(
        "accounts",
        "accounts",
        "account",
        models.AccountIn,
        models.Account,
        links={"member_id": "members"},
    ),
    Resource(
        "income-sources",
        "income_sources",
        "income source",
        models.IncomeSourceIn,
        models.IncomeSource,
        links={"member_id": "members", "account_id": "accounts"},
        check=rules.check_income_source,
    ),
    Resource("categories", "categories", "category", models.CategoryIn, models.Category),
    Resource(
        "expenses",
        "expenses",
        "expense",
        models.ExpenseIn,
        models.Expense,
        links={"category_id": "categories", "account_id": "accounts"},
        check=rules.check_expense,
    ),
    Resource(
        "budget-months",
        "budget_months",
        "budget month",
        models.BudgetMonthIn,
        models.BudgetMonth,
        check=rules.check_budget_month,
    ),
    Resource(
        "extra-income",
        "extra_income",
        "extra income",
        models.ExtraIncomeIn,
        models.ExtraIncome,
        links={
            "budget_month_id": "budget_months",
            "member_id": "members",
            "account_id": "accounts",
        },
    ),
    Resource(
        "expense-overrides",
        "expense_overrides",
        "expense override",
        models.ExpenseOverrideIn,
        models.ExpenseOverride,
        links={"expense_id": "expenses", "budget_month_id": "budget_months"},
        check=rules.check_expense_override,
    ),
    Resource(
        "income-overrides",
        "income_overrides",
        "income override",
        models.IncomeOverrideIn,
        models.IncomeOverride,
        links={"income_source_id": "income_sources"},
        check=rules.check_income_override,
    ),
]
