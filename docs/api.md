# API

The API runs at `http://127.0.0.1:8000` and only answers requests from this computer.
The full schema is at `/openapi.json`. [The data model](data-model.md) explains what
each table means.

## Endpoints

Each of these paths works the same way:

| Path                     | Holds                                   |
| ------------------------ | --------------------------------------- |
| `/api/members`           | People in the household                 |
| `/api/accounts`          | Checking, savings and prepaid cards     |
| `/api/income-sources`    | Paychecks and their schedules           |
| `/api/categories`        | Groups such as Groceries or Utilities   |
| `/api/expenses`          | Bills and planned spending              |
| `/api/budget-months`     | Months                                  |
| `/api/extra-income`      | One-off income                          |
| `/api/expense-overrides` | A different amount for one month        |
| `/api/income-overrides`  | A different amount for one paycheck     |

| Request              | What it does                | Success |
| -------------------- | --------------------------- | ------- |
| `GET /api/members`   | List everything             | 200     |
| `POST /api/members`  | Create one                  | 201     |
| `GET /api/members/1` | Read one                    | 200     |
| `PUT /api/members/1` | Replace one                 | 200     |
| `DELETE /api/members/1` | Delete one               | 204     |

`PUT` replaces the whole row and needs every field. Leaving one out is an error, so
nothing is cleared by accident. Send `null` to clear an optional field such as `end_date`.
`POST` accepts missing optional fields and uses their defaults.

## Values

- Money is whole cents in `amount_cents`: `185000` is $1,850.00. `1850.00` and
  `"185000"` are rejected.
- Dates are `"2027-01-31"` and months are `"2027-01"`.
- Unknown fields are rejected, so a typo can't be silently ignored.

## Errors

| Status | Meaning                                                                     |
| ------ | --------------------------------------------------------------------------- |
| 404    | No row has that id                                                          |
| 409    | It conflicts with saved data: a duplicate, a row in use, or a change that would leave an override that no longer fits |
| 422    | The request is invalid: a bad value, a link to a missing row, or an override that doesn't fit its schedule |

`detail` says what went wrong. It is a list of problems for a badly formed value, and a
sentence for everything else.

## Example

```sh
curl -X POST http://127.0.0.1:8000/api/members \
  -H 'Content-Type: application/json' -d '{"name": "Alex Example"}'
```

## Adding to it

A new table needs models in `models.py` and an entry in `resources.py`. Views that
combine tables, such as the monthly budget, get their own router.
