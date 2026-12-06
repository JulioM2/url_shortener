import secrets
from typing import Annotated

from fastapi import HTTPException, Security, status
from fastapi.security import APIKeyHeader

from config import settings

# Reads the X-API-Key header and documents it in the OpenAPI schema, which is what
# makes the Authorize button appear in /docs. auto_error=False means a missing
# header gives None here instead of FastAPI's own error, so a missing key and a
# wrong key produce the same 401 response.
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


async def require_api_key(
    api_key: Annotated[str | None, Security(api_key_header)],
) -> None:
    """Raise 401 unless the X-API-Key header matches the API_KEY setting."""
    expected = settings.api_key.get_secret_value().encode()
    # compare_digest takes the same time whether the first or the last character
    # differs, so response times don't help someone guess the key (a timing attack).
    # Comparing bytes avoids a TypeError for non-ASCII header values.
    if api_key is None or not secrets.compare_digest(api_key.encode(), expected):
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key",
            headers={"WWW-Authenticate": "APIKey"},
        )
