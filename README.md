# Allot

A private, local-first household budget app. Plan each month, track what you
actually spent, and give every dollar of every paycheck a job.

> **Status:** early development. The [API](docs/api.md) can store a budget,
> but the page only shows whether it can reach that API. The rest arrives in the pull requests listed under [Roadmap](#roadmap).

## Why local?

A budget says a lot about a family: what you earn, what you owe and where you
shop. Allot keeps that on your own computer.

- **No cloud and no accounts.** Data lives in one SQLite file on your machine.
- **No network calls at runtime.** No external APIs, telemetry, CDNs or web fonts.
- **Loopback only.** Both servers listen on `127.0.0.1`, so other devices on your
  network can't open the app.

Installing dependencies does need the internet (PyPI and npm). Running does not.

## Getting started

You need Python 3.12, Node.js 22 (22.13+), 24 or 26+, and `make`.

```sh
git clone https://github.com/BeeFriedman/allot.git
cd allot
make install
make run
```

Open <http://127.0.0.1:5173>. Press Ctrl-C to stop.

| Command        | What it does                                |
| -------------- | ------------------------------------------- |
| `make install` | Install backend and frontend dependencies   |
| `make lock`    | Update the backend lock after a dependency change |
| `make test`    | Run all tests                               |
| `make lint`    | Run linters, format check and type check    |
| `make migrate` | Create `data/allot.db`, or back it up and update its schema |
| `make run`     | Start the API (port 8000) and UI (port 5173) with a development database |
| `make run-real` | The same, with your real budget             |

Dependencies are locked with hashes in `backend/requirements.lock` and
`frontend/package-lock.json`, so every install gets the same versions. To move the
backend to newer releases, run `make lock UPGRADE=--upgrade`, then `make install`.

### Your data

`make run` uses `data/dev.db`, a development database that is safe to experiment with.
`make run-real` uses your real budget, `data/allot.db`, and doesn't reload when the code
changes. Set `ALLOT_DB` to use another file with `make run` or `make migrate`. A relative
path starts at the project folder.

The app creates the database if needed and updates its schema when it starts. Before
updating, it saves a copy in `backups/` next to the database. To go back to one, stop the
app and copy it over `data/allot.db`. Old backups are never deleted.

If Python 3.12 has another name on your system, use
`make install PYTHON=/path/to/python`.

## Project layout

```
backend/    FastAPI app (Python 3.12) and pytest tests
frontend/   React + Vite + TypeScript UI
docs/       The data model and the API
```

## Ground rules

- Money is stored as integer cents, never floats.
- Only made-up data goes in this repository. Database files are gitignored
  everywhere, and spreadsheets are gitignored in the repo root and `data/`. Keep
  real files in `data/`. Made-up test samples go in `backend/tests/fixtures/`.

## Roadmap

1. Scaffold (done)
2. [Data model and schema](docs/data-model.md) (done)
3. [REST API](docs/api.md) (this is where we are)
4. Monthly budget view: expected vs actual
5. Manual paycheck allocation
6. Frontend pages
7. Demo data

Later: a planning engine, bank import and reconciliation, forecasting, and
multi-device sync.

## License

[MIT](LICENSE)
