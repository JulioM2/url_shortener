import secrets
from typing import Annotated

from fastapi import Header, HTTPException, status

from config import settings


async def require_api_key(
    x_api_key: Annotated[str | None, Header()] = None,
) -> None:
    """Raise 401 unless the X-API-Key header matches the API_KEY setting."""
    expected = settings.api_key.get_secret_value().encode()
    # compare_digest takes the same time whether the first or the last character
    # differs, so response times don't help someone guess the key (a timing attack).
    # Comparing bytes avoids a TypeError for non-ASCII header values.
    if x_api_key is None or not secrets.compare_digest(x_api_key.encode(), expected):
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, detail="Invalid or missing API key"
        )
