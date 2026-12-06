from pathlib import Path

from config import Settings, settings


def test_api_key_is_hidden_when_printed() -> None:
    secret = settings.api_key.get_secret_value()

    assert secret
    assert secret not in repr(settings)
    assert secret not in str(settings.api_key)
    assert str(settings.api_key) == "**********"


def test_unrelated_entries_in_the_env_file_are_ignored(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "DATABASE_URL=postgresql+psycopg://u:p@localhost/db\n"
        "API_KEY=secret\n"
        "POSTGRES_PASSWORD=only-used-by-docker-compose\n"
    )

    loaded = Settings(_env_file=env_file)  # type: ignore[call-arg]

    assert loaded.api_key.get_secret_value() == "secret"
    assert not hasattr(loaded, "postgres_password")
