from config import settings


def test_api_key_is_hidden_when_printed() -> None:
    secret = settings.api_key.get_secret_value()

    assert secret
    assert secret not in repr(settings)
    assert secret not in str(settings.api_key)
    assert str(settings.api_key) == "**********"
