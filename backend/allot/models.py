"""What the API accepts and returns.

``SomethingIn`` is the body of a POST. A PUT takes the same fields but requires all of
them: see ``require_all_fields``. ``Something`` is what comes back, with its id.
"""

import re
from calendar import monthrange
from datetime import date
from typing import Annotated, Any, Literal, Self

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    create_model,
    model_validator,
)

# One billion dollars. Keeps sums well inside what SQLite and JavaScript store exactly.
MAX_CENTS = 100_000_000_000
MAX_ID = 2**63 - 1


def _require_iso_date(value: Any) -> Any:
    # Pydantic would also accept timestamps and numbers.
    if isinstance(value, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        return value
    raise ValueError("must be a date like 2027-01-31")


Id = Annotated[int, Field(strict=True, ge=1, le=MAX_ID)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Note = Annotated[str, StringConstraints(max_length=2000)]
IsoDate = Annotated[date, BeforeValidator(_require_iso_date)]
Month = Annotated[str, StringConstraints(pattern=r"^[0-9]{4}-(0[1-9]|1[0-2])$")]
# Strict, so 10.0 and "10" are rejected instead of guessed at.
PositiveCents = Annotated[int, Field(strict=True, gt=0, le=MAX_CENTS)]
CentsOrZero = Annotated[int, Field(strict=True, ge=0, le=MAX_CENTS)]


class Body(BaseModel):
    # Reject unknown fields, so a misspelled one is an error and not silently ignored.
    model_config = ConfigDict(extra="forbid")


def require_all_fields(model: type[Body]) -> type[Body]:
    """Copy a model without its defaults, so leaving a field out is an error.

    A PUT replaces the whole row. Without this, a client that forgot ``end_date`` would
    silently clear it. Sending null still clears it.
    """
    required = {
        name: (info.rebuild_annotation(), ...)
        for name, info in model.model_fields.items()
        if not info.is_required()
    }
    return create_model(f"{model.__name__}Replace", __base__=model, **required)


class Schedule(Body):
    """Repeats every ``interval_count`` ``interval_unit``s from ``start_date``."""

    interval_count: Annotated[int, Field(strict=True, ge=1, le=1200)]
    interval_unit: Literal["week", "month"]
    start_date: IsoDate
    end_date: IsoDate | None = None

    @model_validator(mode="after")
    def _ends_after_it_starts(self) -> Self:
        if self.end_date is not None and self.end_date < self.start_date:
            raise ValueError("end_date must not be before start_date")
        return self

    def applies_in_month(self, month: str) -> bool:
        """Whether any day of a 'YYYY-MM' month is within the start and end dates."""
        first = self.start_date.isoformat()[:7]
        last = self.end_date.isoformat()[:7] if self.end_date else month
        return first <= month <= last

    def occurs_on(self, day: date) -> bool:
        """Whether the schedule lands exactly on this day.

        In a month too short for the day number of ``start_date``, a monthly schedule
        lands on the last day. It never moves for weekends or holidays.
        """
        if day < self.start_date or (self.end_date is not None and day > self.end_date):
            return False
        if self.interval_unit == "week":
            return (day - self.start_date).days % (7 * self.interval_count) == 0
        months = (day.year - self.start_date.year) * 12 + day.month - self.start_date.month
        last_day = monthrange(day.year, day.month)[1]
        due_day = min(self.start_date.day, last_day)
        return day.day == due_day and months % self.interval_count == 0


class MemberIn(Body):
    name: Name
    is_archived: bool = False


class Member(MemberIn):
    id: int


class AccountIn(Body):
    name: Name
    kind: Literal["checking", "savings", "prepaid_debit"]
    member_id: Id | None = None
    is_archived: bool = False


class Account(AccountIn):
    id: int


class IncomeSourceIn(Schedule):
    name: Name
    member_id: Id
    account_id: Id | None = None
    amount_cents: PositiveCents


class IncomeSource(IncomeSourceIn):
    id: int


class CategoryIn(Body):
    name: Name
    kind: Literal["fixed", "discretionary"]
    is_archived: bool = False


class Category(CategoryIn):
    id: int


class ExpenseIn(Schedule):
    name: Name
    category_id: Id
    account_id: Id | None = None
    amount_cents: PositiveCents


class Expense(ExpenseIn):
    id: int


class BudgetMonthIn(Body):
    month: Month
    note: Note = ""


class BudgetMonth(BudgetMonthIn):
    id: int


class ExtraIncomeIn(Body):
    budget_month_id: Id
    description: Name
    amount_cents: PositiveCents
    received_on: IsoDate
    member_id: Id | None = None
    account_id: Id | None = None


class ExtraIncome(ExtraIncomeIn):
    id: int


class ExpenseOverrideIn(Body):
    expense_id: Id
    budget_month_id: Id
    amount_cents: CentsOrZero
    note: Note = ""


class ExpenseOverride(ExpenseOverrideIn):
    id: int


class IncomeOverrideIn(Body):
    income_source_id: Id
    pay_date: IsoDate
    amount_cents: CentsOrZero
    note: Note = ""


class IncomeOverride(IncomeOverrideIn):
    id: int
