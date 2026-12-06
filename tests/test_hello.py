import httpx


async def test_hello(client: httpx.AsyncClient) -> None:
    response = await client.get("/hello")

    assert response.status_code == 200
    assert response.json() == {"hello": "world"}
