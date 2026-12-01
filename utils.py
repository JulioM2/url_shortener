import secrets


def random_code() -> str:
    return secrets.token_urlsafe(5)
