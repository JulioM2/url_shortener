import asyncio
from collections.abc import AsyncIterator, Iterator

import httpx
import pytest
from sqlalchemy import make_url, text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

import models  # noqa: F401  (registers the tables on Base.metadata)
from config import settings
from database import CONNECT_ARGS, Base, get_db
from main import app
from routers import redirect as redirect_router


def _get_test_database_url() -> str:
    """Return the test database URL, refusing to run against anything else.

    The test setup drops every table when it finishes, so pointing it at the
    development database by mistake would delete real data.
    """
    url = settings.test_database_url
    if not url:
        pytest.exit("TEST_DATABASE_URL is not set (see .env.example)", returncode=2)
    database = make_url(url).database or ""
    if not database.endswith("_test") or url == settings.database_url:
        pytest.exit(
            f"Refusing to run tests: database {database!r} does not end in '_test'",
            returncode=2,
        )
    return url


TEST_DATABASE_URL = _get_test_database_url()


def _new_engine() -> AsyncEngine:
    # NullPool opens a fresh connection each time and closes it right after, so a
    # test that fails halfway can't leave a connection open that blocks drop_all.
    return create_async_engine(
        TEST_DATABASE_URL, poolclass=NullPool, connect_args=CONNECT_ARGS
    )


async def _create_all() -> None:
    engine = _new_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await engine.dispose()


async def _drop_all() -> None:
    engine = _new_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest.fixture(scope="session", autouse=True)
def database_tables() -> Iterator[None]:
    """Create the tables once per test session and drop them at the end."""
    asyncio.run(_drop_all())
    asyncio.run(_create_all())
    yield
    asyncio.run(_drop_all())


@pytest.fixture
async def engine() -> AsyncIterator[AsyncEngine]:
    engine = _new_engine()
    yield engine
    await engine.dispose()


@pytest.fixture
def session_maker(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)


@pytest.fixture(autouse=True)
async def clean_tables(engine: AsyncEngine) -> None:
    """Empty every table before each test so tests can't affect each other."""
    tables = ", ".join(table.name for table in Base.metadata.sorted_tables)
    async with engine.begin() as conn:
        await conn.execute(text(f"TRUNCATE TABLE {tables} RESTART IDENTITY CASCADE"))


@pytest.fixture
async def db_session(
    session_maker: async_sessionmaker[AsyncSession],
) -> AsyncIterator[AsyncSession]:
    """A session on the test database, for inserting or reading rows directly."""
    async with session_maker() as session:
        yield session


@pytest.fixture
async def anonymous_client(
    session_maker: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
) -> AsyncIterator[httpx.AsyncClient]:
    """An HTTP client for the app that sends no API key.

    get_db, and the session the click-recording background task opens for itself,
    both point at the test database. Redirects are not followed, so tests can look
    at the 302 itself.
    """
    monkeypatch.setattr(redirect_router, "AsyncSessionLocal", session_maker)

    async def override_get_db() -> AsyncIterator[AsyncSession]:
        async with session_maker() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(
        transport=transport, base_url="http://test", follow_redirects=False
    ) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
async def client(anonymous_client: httpx.AsyncClient) -> httpx.AsyncClient:
    """The same client, sending the correct API key with every request."""
    anonymous_client.headers["X-API-Key"] = settings.api_key.get_secret_value()
    return anonymous_client
