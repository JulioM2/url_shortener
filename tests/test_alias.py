import httpx
import pytest


async def create(client: httpx.AsyncClient, alias: str | None) -> httpx.Response:
    return await client.post(
        "/api/links", json={"target_url": "https://example.com/", "alias": alias}
    )


async def test_alias_is_used_as_the_code(client: httpx.AsyncClient) -> None:
    response = await create(client, "promo")

    assert response.status_code == 201
    assert response.json()["code"] == "promo"
    assert response.json()["short_url"].endswith("/promo")


async def test_alias_link_can_be_followed(client: httpx.AsyncClient) -> None:
    await create(client, "promo")

    response = await client.get("/promo")

    assert response.status_code == 302
    assert response.headers["location"] == "https://example.com/"


async def test_without_alias_a_code_is_generated(client: httpx.AsyncClient) -> None:
    omitted = await client.post(
        "/api/links", json={"target_url": "https://example.com/"}
    )
    null = await create(client, None)

    assert omitted.status_code == null.status_code == 201
    assert len(omitted.json()["code"]) == len(null.json()["code"]) == 7


@pytest.mark.parametrize(
    "alias", ["abc", "my-link", "my_link", "A1b2C3d4e5", "ABC-123"]
)
async def test_valid_aliases_are_accepted(
    client: httpx.AsyncClient, alias: str
) -> None:
    response = await create(client, alias)

    assert response.status_code == 201
    assert response.json()["code"] == alias


@pytest.mark.parametrize(
    "alias",
    [
        "my link",
        "promo!",
        "a/b",
        "a.b",
        "caf\u00e9",
        "promo\n",
        "<script>",
        "%20%20%20",
    ],
)
async def test_aliases_with_invalid_characters_are_rejected(
    client: httpx.AsyncClient, alias: str
) -> None:
    response = await create(client, alias)

    assert response.status_code == 422


@pytest.mark.parametrize("alias", ["", "a", "ab", "abcdefghijk"])
async def test_aliases_with_the_wrong_length_are_rejected(
    client: httpx.AsyncClient, alias: str
) -> None:
    response = await create(client, alias)

    assert response.status_code == 422


@pytest.mark.parametrize(
    "alias", ["api", "docs", "redoc", "health", "hello", "DOCS", "Api"]
)
async def test_reserved_aliases_are_rejected(
    client: httpx.AsyncClient, alias: str
) -> None:
    response = await create(client, alias)

    assert response.status_code == 422


async def test_aliases_are_case_sensitive(client: httpx.AsyncClient) -> None:
    upper = await create(client, "Promo")
    lower = await create(client, "promo")

    assert upper.status_code == lower.status_code == 201
    assert upper.json()["code"] == "Promo"
    assert lower.json()["code"] == "promo"
    assert (await client.get("/Promo")).status_code == 302
    assert (await client.get("/promo")).status_code == 302
