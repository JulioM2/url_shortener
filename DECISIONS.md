Decision: Choose the database
Options: SQLite and PostgreSQL
Chosen: PostgreSQL
Why: This is a database used in real world projects and expected in many jobs

Decision: Which role owns database
Options: A new role for this project or reuse a old one
Chosen: A new role
Why: This is close to real world production and I want to use a database for each project

Decision: Which async driver to use
Options: psycopg and asyncpg
Chosen: psycopg
Why: I'm somewhat familiar with this driver, as I've used it before.

Decision: Where dependencies are listed
Options: requirements.txt or pyproject.toml with uv
Chosen: requirements.txt
Why: It's what I'm already used to. I'd rather learn the project's patterns than a new tool at the same time.

Decision: Code column length
Options: Short limit (10), medium (32), or unlimited text
Chosen: String(10)
Why: Generated codes are short, and 10 characters is enough for custom aliases.

Decision: Target URL column type
Options: Unlimited Text or limited String
Chosen: String(2048)
Why: 2048 is a common practical limit for URLs. The database rejects longer values as a second safety net, and Pydantic gives the user a clean 422 before that point.

Decision: Primary key
Options: Use code as primary key or a separate integer id
Chosen: Separate integer id, with code as a unique column
Why: The clicks table in Phase 5 will point at the id, so a code can change later (renaming) without touching other tables, and this approach seems more simple to me.

Decision: How created_at is set
Options: Python default (datetime.now(UTC)) or database server_default (func.now())
Chosen: server_default=func.now()
Why: The database stamps every row with one clock, even for rows not inserted by my app.

Decision: How timezone-aware datetimes are configured
Options: DateTime(timezone=True) on every column or one type_annotation_map entry on Base
Chosen: type_annotation_map on Base
Why: Every future datetime column, like expires_at, is timezone-aware by default, and I can't forget it on one of them.

Decision: How to create tables
Options: Use migrations with alembic or create_all
Chosen: Alembic
Why: Alembic is what's used in real world with migrations, and it is more useful after the initial set up. And I'd need to change later to use it anyway.


Decision: Which package and function to use to generate random code for url
Options: random or secrets packages from Python. In case of secrets package, secrets.choice or secrets.token_urlsafe
Chosen: secrets, and secrets.token_urlsafe
Why: secrets package is safer than random and secrets.token_urlsafe produces code that rarely collide, has more than 1 trillion code possibilities, and has simpler code.


Decision: Is short_url stored or calculated
Options: Store the full URL in a column, or calculate base_url + "/" + code when building the response
Chosen: Calculated by using a computed_field in LinkResponse schema and BASE_URL from settings
Why: The domain changes between environments, and storing it would need a data migration to change it. Calculating make the process simpler.


Decision: Same URL submitted twice
Options: Return the existing link, or create a new one each time
Chosen: Create a new link each time
Why: Each link needs its own alias, expiry date and stats, and sharing one link between clients would mix their click counts. It also fits target_url not being unique.


Decision: Which redirect status code
Options: 301 (permanent), 302 (temporary), 307/308 (like 302/301 but keep the HTTP method)
Chosen: 302
Why: Browsers cache a 301 and stop asking the server, so later clicks could not be counted and expired links would keep working for visitors who already followed them. 302 makes every click reach the server, which Phase 3 (expiry) and Phase 5 (click recording) need. FastAPI's RedirectResponse defaults to 307, so the status is set explicitly.


Decision: Where the redirect route lives
Options: In the links router, or in its own router without a prefix
Chosen: Its own router (routers/redirect.py), included last in main.py
Why: "/{code}" matches any single-segment path, so it has to be registered after every fixed single-segment route. A separate router also keeps it public when the /api routes get an API key later.


Decision: How development dependencies are listed
Options: One requirements.txt for everything, or requirements.txt for the app plus requirements-dev.txt for tools
Chosen: Two files; requirements-dev.txt starts with "-r requirements.txt"
Why: The app (and the Docker image) only needs the runtime packages, while pytest and ruff are only needed while developing. requirements.txt was also out of date (it was missing alembic), so it is regenerated from the working environment, with every version pinned.


Decision: Which database the tests use
Options: A separate PostgreSQL database, SQLite in memory, or the development database with every test rolled back
Chosen: A separate PostgreSQL database (url_shortener_test)
Why: The tests run on the same database engine as the app, so date, constraint and unique-violation behaviour is the real one. It already exists from the database setup.


Decision: When test tables are created and emptied
Options: Create and drop the tables for every test, or create them once per session
Chosen: Create them once per session from the models, and TRUNCATE them before every test
Why: Creating tables once is fast, and emptying them before each test means a leftover link such as "promo" can't break another test. The tests check the models, not the migrations (the migration chain is checked separately in Step 7.1).


Decision: Where the test database URL comes from
Options: Hardcoded in conftest.py, a TEST_DATABASE_URL in .env, or an environment variable set when running pytest
Chosen: TEST_DATABASE_URL in Settings (read from .env or the environment); it is optional, so the app itself does not need it
Why: Keeps the password out of committed files. The test setup refuses to run unless the database name ends in "_test", because it drops every table at the end of the session.


Decision: Which characters and lengths a custom alias may have
Options: Letters and digits only, or also hyphens and underscores; different minimum and maximum lengths
Chosen: 3 to 10 characters, letters, digits, "-" and "_" (^[A-Za-z0-9_-]+$)
Why: The code column is String(10), so 10 is the maximum the database accepts. 3 is the minimum so aliases are not trivially guessable. "-" and "_" are the same characters the generated codes can contain.


Decision: Are aliases case sensitive
Options: Case sensitive ("Promo" and "promo" are different), or case insensitive
Chosen: Case sensitive
Why: Generated codes are mixed case, and PostgreSQL compares strings case sensitively, so there is nothing to normalise and the database unique constraint matches the rule exactly. The cost is that two people typing "Promo" and "promo" reach different links.


Decision: Reserved aliases
Options: Block nothing, or block the paths the app already uses
Chosen: api, docs, redoc and health are rejected (compared case insensitively; "hello" was also reserved until the hello endpoint was replaced by /health), by a validator in the request schema
Why: "/{code}" is registered last, so these fixed paths always win and an alias with the same name would never work. The check only needs the input, so it belongs in the schema and gives a 422 before the route runs.


Decision: How a taken alias is detected
Options: Query first and return 409 if it exists, or let the unique constraint reject the insert and catch the error
Chosen: Rely only on the unique constraint on links.code; catch IntegrityError, check it is a unique violation (SQLSTATE 23505), roll back and return 409
Why: A check-then-insert query has a race: two simultaneous requests can both see the alias as free. Only the database sees both writes. A test sends five simultaneous requests for one alias and gets exactly one 201 and four 409s. The extra "nice error" query is not worth it, because the 409 message is already clear.


Decision: What to do when a generated code is already taken
Options: Fail with an error, or generate a new code and retry (and how many times)
Chosen: Retry up to 5 times with a new code each time; if every attempt collides, return 503
Why: The client chose nothing, so the collision is the server's problem. With 2^40 possible codes five failures in a row are practically impossible, so reaching the limit means something is wrong on the server (503 and "try again"), not that the client did something wrong (4xx). A custom alias is never retried, because the client asked for that exact code.


Decision: How the collision handling is tested
Options: Create billions of links, or replace the code generator with a fake one during the test
Chosen: pytest's monkeypatch replaces routers.links.random_code with a fake that returns an existing code first
Why: Collisions almost never happen naturally, so the only way to test them is to force one.


Decision: What an expiry date in the past means, and which status code
Options: Accept it, reject it with 422 from a schema validator, or reject it with 400 from the route
Chosen: Reject with 422, using a validator in LinkRequest
Why: The rule only needs the input and the current time, so it stays with the other input rules in the schema and shows up in the same error format. The validator compares against datetime.now(UTC).


Decision: Expiry dates without a time zone
Options: Assume UTC, assume the server's local time, or reject them
Chosen: Reject them (422); the field is a Pydantic AwareDatetime
Why: Guessing a time zone silently changes when a link expires. Clients can send any offset ("-03:00", "Z"); it is the same instant once stored.


Decision: Time zone of database connections
Options: Leave the server's time zone, or force UTC on every connection
Chosen: Force UTC with the connection option "-c timezone=UTC"
Why: Without it, response times use whatever time zone the PostgreSQL server has, so the same API would answer with "-03:00" on this machine and "+00:00" in Docker. Columns are stored as TIMESTAMP WITH TIME ZONE either way.


Decision: How expired links are tested
Options: Insert an already expired link directly into the test database, or create a link that expires soon and fake the current time (or wait)
Chosen: Insert the expired link directly with a session
Why: The API rejects past expiry dates, so there is no other way to create one without extra libraries. Waiting would make slow, flaky tests, and a time-faking library adds a dependency for one test.


Decision: Where the API key lives, and its type
Options: A setting in .env, or a database table of keys; a plain str or a SecretStr
Chosen: One API_KEY setting in .env, typed as SecretStr
Why: There is one client and one key, so a table of keys is a later feature. SecretStr prints as "**********" in repr, logs and error messages, so the key cannot leak through a traceback or a debug print; the real value is only read with get_secret_value() where it is compared.


Decision: Which header carries the API key
Options: X-API-Key: <key>, or Authorization: Bearer <key>
Chosen: X-API-Key
Why: It is the common convention for plain API keys. Authorization: Bearer is for tokens such as JWTs, and this key is a fixed shared secret.


Decision: How the key is compared
Options: Normal ==, or secrets.compare_digest
Chosen: secrets.compare_digest on the encoded bytes
Why: == stops at the first differing character, so response times can leak how much of a guess was right (a timing attack). compare_digest takes the same time either way; encoding to bytes also avoids a TypeError when a header contains non-ASCII characters.


Decision: How /api routes are protected
Options: Add the dependency to each route, or to the whole router
Chosen: The links router has prefix "/api/links" and dependencies=[Depends(require_api_key)]
Why: A route added to the router later is protected automatically; with per-route dependencies, forgetting one line would leave a route open and nothing would warn about it. A test reads every /api path from the OpenAPI schema and checks it answers 401 without a key. The redirect router has no prefix and no dependency, so short links stay public.


Decision: Switch to FastAPI's APIKeyHeader helper, and how it reports a missing key
Options: Keep reading the header by hand, use APIKeyHeader with its default error, or use APIKeyHeader(auto_error=False) and raise my own 401
Chosen: APIKeyHeader(name="X-API-Key", auto_error=False), with require_api_key raising the 401
Why: The helper puts the key in the OpenAPI schema, so /docs gets an Authorize button. Its default error for a missing header is 401 "Not authenticated" in this FastAPI version, but older versions returned 403, and the message differs from the one for a wrong key. With auto_error=False both cases give the same 401 and message, and the existing tests did not need to change.


Decision: What is stored for each click
Options: Time, user agent and referrer only; also the IP address; a hash of the IP address
Chosen: Time, user agent (up to 512 characters) and referrer (up to 2048); no IP address
Why: The IP address is personal data under GDPR and Brazil's LGPD, and none of the stats the API offers (total, per day, top referrers) needs it. Not storing it is simpler than protecting it, and a column can be added later if unique visitors are ever needed.


Decision: Raw referrer or only the domain
Options: Store the domain, or store the raw referrer and extract the domain when calculating stats
Chosen: Store the raw referrer (cut to the column length)
Why: Nothing is lost, and the "top referrers" query can group by domain with a SQL expression. If the grouping rule changes, old clicks are still correct.


Decision: What happens to clicks when a link is deleted
Options: Delete them too (ON DELETE CASCADE), or block deleting a link that has clicks
Chosen: ON DELETE CASCADE on clicks.link_id
Why: Clicks have no meaning without their link. The rule lives in the database, so it also holds for deletes that do not go through the ORM; a test checks it.


Decision: Which index clicks get
Options: No index, one on link_id, or one on (link_id, clicked_at)
Chosen: One composite index on (link_id, clicked_at)
Why: Every stats query filters by link and the per-day one also groups by time. The composite index serves both and any lookup by link_id alone, so a separate link_id index would be redundant.


Decision: How a click is recorded
Options: Save it inside the request before redirecting, a background task, a task queue, or Redis with batched writes
Chosen: A FastAPI background task, run after the redirect response is sent
Why: The visitor only cares about the redirect. Losing an occasional click if the server crashes right after responding is acceptable for this project (stats are approximate, not billing), and that is what makes a background task a valid choice. A queue or Redis would be overkill at this scale.


Decision: Which database session the background task uses
Options: Reuse the request's session from get_db, or open its own
Chosen: record_click opens its own session from AsyncSessionLocal
Why: I checked this FastAPI version (0.165): the clean-up of a dependency with yield runs after the background tasks, so the request's session would still be open. That behaviour has changed between versions, so relying on it would break silently on an upgrade. A task with its own session works either way. If saving fails, the error is logged and the visitor is not affected.


Decision: Empty and very long User-Agent and Referer headers
Options: Store them as they come, or treat empty as missing and cut long ones to the column length
Chosen: Empty becomes NULL; user agents are cut to 512 and referrers to 2048 characters
Why: Both headers are optional (curl or a directly typed link sends no Referer), and an unlimited header would otherwise make the insert fail and lose the click.


Decision: Shared "get link or 404" as a dependency or a helper function
Options: A dependency injected into the route parameters, or a helper function called from inside the route
Chosen: A dependency, get_link_or_404 in dependencies.py
Why: The redirect, details and stats routes all start with the same lookup, and a dependency keeps their bodies short. If the 404 rule changes (case-insensitive codes, hiding deleted links) it changes in one place. None of the routes needs extra arguments for the lookup, which is the case where a plain helper would be better.


Decision: Is the expiry check part of the shared dependency
Options: Check expiry in get_link_or_404, or only in the redirect route
Chosen: Only in the redirect route
Why: An API client may want to see the details and stats of an expired link, so those endpoints return 200 for it. Only a visitor following the short link gets 410.


Decision: Does GET /api/links/{code} include the click count
Options: Include total clicks in the details, or only in the stats endpoint
Chosen: Only in the stats endpoint; the details use the same LinkResponse as creating a link
Why: A count query on every details request would be paid even by clients that do not want the number. The stats endpoint is where counts belong, and one response schema keeps POST and GET consistent.


Decision: Which time zone defines a "day" in the stats
Options: UTC, or the time zone of the client or server
Chosen: UTC
Why: It is the same for every client and every server. A click at 23:30 in Brazil counts for the next day, and a test checks exactly that case. The conversion is done in SQL with timezone('UTC', clicked_at).


Decision: Days with zero clicks in clicks_per_day
Options: Leave them out, or fill them in with 0
Chosen: Leave them out
Why: Simpler, and the client can fill gaps if it needs a continuous series. Filling them in would need a date range, which the endpoint does not take.


Decision: How many top referrers, and what clicks without a referrer look like
Options: A fixed number or a query parameter; null or a label such as "direct"
Chosen: Query parameter "top" (default 5, between 1 and 20); referrers are grouped by lower-case domain and clicks without a usable referrer are reported as null
Why: A parameter with a maximum keeps the response small and still flexible. null is explicit and cannot be confused with a real domain. A referrer that is not an http(s) URL also ends up as null, because no domain can be extracted from it.


Decision: Should stats be limited to a date range
Options: Optional from/to query parameters, or always all time
Chosen: Always all time
Why: Not needed for the MVP, and a range would also be needed for filling empty days. It can be added later without breaking the response format.


Decision: How the migrations are verified
Options: Rely on the tests (which build tables from the models), or also run the whole migration chain on an empty database
Chosen: Run the chain by hand on an empty database: alembic upgrade head, alembic check, alembic downgrade base, alembic upgrade head
Why: The tests use create_all, so they would not catch a mistake in a migration. This was run against the empty test database (DATABASE_URL pointed at it for the commands): all four revisions applied, "alembic check" reported no difference between the models and the migrations, downgrade left only alembic_version, and upgrading again worked. The Docker setup runs "alembic upgrade head" on a fresh database every time it starts, which repeats part of this check. The empty first migration stays in the history, because it was already applied.


Decision: Error response format
Options: Keep FastAPI's default {"detail": ...}, or design a custom format with exception handlers
Chosen: Keep the default
Why: Clients already expect it and FastAPI's own 422 responses use it, so a custom format would also need handlers for validation errors to stay consistent. A test calls each error the API can produce (401, 404, 405, 409, 410, 422, 503) and checks the status, the shape and the message.


Decision: What the health check reports
Options: Only "the app is running", or also whether the database can be reached
Chosen: GET /health runs SELECT 1; it answers {"status": "ok"}, or 503 {"detail": "Database unavailable"} if that fails. It is public and replaces the /hello endpoint from the first setup
Why: Deployment platforms and monitoring tools call it without an API key, and a running app that cannot reach its database is not healthy. /health is a single path segment like /{code}, so it is included before the redirect router and "health" is a reserved alias.


Decision: How the project is run in Docker
Options: A Dockerfile for the app only, or a Dockerfile plus docker compose with the database
Chosen: Dockerfile for the app, and docker-compose.yml that starts it next to PostgreSQL 18
Why: The app cannot run without a database, so the Dockerfile alone would not make the project reproducible. The app container runs "alembic upgrade head" before starting uvicorn, so a fresh database gets its tables on the first start. It runs as a non-root user, has a health check on /health, and gets its settings from environment variables (the .env file is not copied into the image). The database is not published on a host port. Only the runtime requirements are installed, and tests are not part of the image; they run locally against the test database.
