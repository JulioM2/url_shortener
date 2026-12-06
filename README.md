# URL Shortener

![Python](https://img.shields.io/badge/Python-3.15-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.165-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-18-4169E1?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![Code style: ruff](https://img.shields.io/badge/code%20style-ruff-D7FF64?logo=ruff&logoColor=black)

A URL shortener API built with FastAPI, SQLAlchemy (async) and PostgreSQL.

An API client, holding an API key, sends a long URL and gets back a short link. Anyone who opens the short link is redirected to the original page, and each visit is recorded so the client can see how the link performs.

## Features

- Create short links, with a generated code or a custom alias, and an optional expiry date
- Public redirect (`302`) that answers `404` for unknown codes and `410 Gone` for expired links
- Click recording (time, user agent, referrer) done after the redirect is sent, so visitors never wait for it
- Link details and stats: total clicks, clicks per day (UTC) and top referring domains
- API key authentication on every `/api` route; short links stay public
- Health check that also verifies the database connection
- Alembic migrations, automated tests against a separate PostgreSQL database, and a Docker setup

## Tech stack

Python 3.15, FastAPI, SQLAlchemy 2 (async) with psycopg 3, PostgreSQL 18, Alembic, Pydantic v2, pytest, ruff.

## Quick start with Docker

You only need Docker with the Compose plugin.

```bash
cp .env.example .env
```

Edit `.env` and set `API_KEY` and `POSTGRES_PASSWORD` (letters and digits only for the password, because it is placed inside a URL). A good key: `python3 -c "import secrets; print(secrets.token_urlsafe(32))"`. Compose ignores the `DATABASE_URL` line, because it builds the URL for the database container itself.

```bash
docker compose up --build
```

This starts PostgreSQL, applies the migrations and serves the API on <http://localhost:8000>. Interactive documentation is at <http://localhost:8000/docs>; use the **Authorize** button there to enter your API key.

Stop it with `docker compose down`. Add `-v` to also delete the database volume.

## Local development

Requirements: Python 3.15 and PostgreSQL 18 (other recent versions should work, but the pinned requirements and the Docker image use these).

**1. Create the role and the two databases.** One database is for development and one is for the tests:

```bash
sudo -u postgres createuser shortener -P
sudo -u postgres createdb url_shortener --owner shortener
sudo -u postgres createdb url_shortener_test --owner shortener
```

The role must be allowed to log in with a password over `localhost` (see `pg_hba.conf`). Check with `psql -h localhost -U shortener -d url_shortener`.

**2. Install the dependencies:**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

**3. Configure.** Copy `.env.example` to `.env` and fill it in:

```bash
cp .env.example .env
```

| Setting | Required | Description |
|---|---|---|
| `DATABASE_URL` | yes | Development database, for example `postgresql+psycopg://shortener:PASSWORD@localhost/url_shortener`. The `+psycopg` part selects the async driver |
| `API_KEY` | yes | The key clients send in the `X-API-Key` header |
| `BASE_URL` | no | Public address used to build `short_url` (default `http://localhost:8000`) |
| `TEST_DATABASE_URL` | for tests | Test database. Its name must end in `_test`, because the tests drop all tables when they finish |
| `POSTGRES_PASSWORD` | Docker only | Password of the database container |

Passwords containing `@`, `/`, `:` or `#` must be percent-encoded in a URL.

**4. Create the tables and start the app:**

```bash
alembic upgrade head
uvicorn main:app --reload
```

The API is now at <http://localhost:8000>.

### Tests and linting

```bash
pytest
ruff check .
ruff format --check .
```

The tests run against the database in `TEST_DATABASE_URL`, create the tables from the models, and empty them before every test. They refuse to run if the database name does not end in `_test`.

### Migrations

After changing a model, generate a migration, read it, then apply it:

```bash
alembic revision --autogenerate -m "describe the change"
alembic upgrade head
```

`alembic downgrade -1` undoes the last migration and `alembic current` shows where the database is.

## API

Every `/api` route needs the header `X-API-Key: <your key>`. Short links and `/health` are public.

| Method and path | Auth | Description |
|---|---|---|
| `POST /api/links` | key | Create a short link (`201`) |
| `GET /api/links/{code}` | key | Details of a link |
| `GET /api/links/{code}/stats` | key | Total clicks, clicks per day, top referrers |
| `GET /{code}` | none | Redirect (`302`) to the original URL |
| `GET /health` | none | `200` when the app and database are up, `503` otherwise |

The examples below assume `API_KEY` is set in your shell (`export API_KEY=...`).

### Create a link

```bash
curl -X POST http://localhost:8000/api/links \
  -H "X-API-Key: $API_KEY" -H "Content-Type: application/json" \
  -d '{"target_url": "https://example.com/some/long/page"}'
```

```json
{
  "target_url": "https://example.com/some/long/page",
  "code": "qMP0eFI",
  "created_at": "2026-12-06T21:43:48.630182Z",
  "expires_at": null,
  "short_url": "http://localhost:8000/qMP0eFI"
}
```

| Field | Required | Rules |
|---|---|---|
| `target_url` | yes | An `http` or `https` URL, at most 2048 characters |
| `alias` | no | Your own code: 3 to 10 letters, digits, `-` or `_`. Case sensitive. `api`, `docs`, `redoc` and `health` are reserved. Without it, a random 7-character code is generated |
| `expires_at` | no | A date and time in the future that includes a time zone, for example `2030-12-31T23:59:59Z` or `2030-12-31T23:59:59-03:00`. Without it, the link never expires |

With a custom alias and an expiry date:

```bash
curl -X POST http://localhost:8000/api/links \
  -H "X-API-Key: $API_KEY" -H "Content-Type: application/json" \
  -d '{"target_url": "https://example.com/promo", "alias": "promo", "expires_at": "2030-12-31T23:59:59Z"}'
```

If the alias is already taken, the response is `409 Conflict`:

```json
{"detail": "Alias already taken"}
```

Submitting the same URL twice creates two separate links, so each can have its own alias, expiry and stats.

### Follow a link

```bash
curl -i http://localhost:8000/qMP0eFI
```

```
HTTP/1.1 302 Found
location: https://example.com/some/long/page
```

### Link details and stats

```bash
curl -H "X-API-Key: $API_KEY" http://localhost:8000/api/links/qMP0eFI
curl -H "X-API-Key: $API_KEY" "http://localhost:8000/api/links/qMP0eFI/stats?top=5"
```

The details endpoint returns the same fields as creating a link. A stats response looks like this:

```json
{
  "total_clicks": 3,
  "clicks_per_day": [
    {"day": "2026-12-05", "clicks": 1},
    {"day": "2026-12-06", "clicks": 2}
  ],
  "top_referrers": [
    {"referrer": "news.example.org", "clicks": 2},
    {"referrer": null, "clicks": 1}
  ]
}
```

- Days are UTC days, and days without clicks are left out.
- Referrers are grouped by lower-case domain. `null` means the visit had no usable referrer.
- `top` is the number of referrers to return (1 to 20, default 5).
- Details and stats stay available after a link has expired.

### Errors

All errors use FastAPI's standard format, `{"detail": ...}`.

| Status | When |
|---|---|
| `401` | The API key is missing or wrong |
| `404` | The code does not exist |
| `409` | The requested alias is already taken |
| `410` | The link has expired (only when following the short link) |
| `422` | The request body or a query parameter is invalid; `detail` lists each problem |
| `503` | A random code could not be generated after 5 attempts, or `/health` cannot reach the database |

## Project layout

```
main.py             App creation and router registration
config.py           Settings read from .env or the environment
database.py         Async engine, session factory, Base, get_db dependency
models.py           Link and Click tables
schemas.py          Request and response schemas, input validation
auth.py             API key check
dependencies.py     Shared "get link or 404" dependency
utils.py            Random code generator
routers/            links (/api/links), redirect (/{code}), health (/health)
alembic/            Database migrations
tests/              pytest tests
DECISIONS.md        Log of the design decisions and the reasons for them
```

## Design highlights

- **Uniqueness is enforced by the database.** Codes have a unique constraint, and a violation is turned into `409` (custom alias) or a retry with a new code (generated code). Checking first and inserting afterwards would let two simultaneous requests take the same code.
- **Codes come from `secrets`,** not `random`, so they cannot be predicted.
- **`302`, not `301`.** Browsers do not cache the redirect, so every click is counted and expiry takes effect immediately.
- **Expiry is checked when the link is opened,** so it is exact to the second and needs no cleanup job.
- **Clicks are saved in a background task** with their own database session, after the response is sent.
- **Stats are computed in SQL** (`COUNT`, `GROUP BY`), so only the final numbers leave the database.
- **The API key is checked once, on the router,** with a constant-time comparison, so a new `/api` route is protected automatically.
- **Only `http` and `https` URLs are accepted,** so a short link can never run a `javascript:` URL in a visitor's browser.

Every choice, with the options that were considered and the reason, is written down in [DECISIONS.md](DECISIONS.md).
