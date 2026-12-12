from __future__ import annotations

from pathlib import Path

import pytest

from matchbraid.config import ConfigError, Settings

REPO_ROOT = Path(__file__).parents[3]


def test_defaults_are_synthetic_ai_disabled_loopback_and_ignored_db_location() -> None:
    settings = Settings.from_env({})
    assert settings.data_mode == "synthetic"
    assert settings.ai_provider == "disabled"
    assert settings.ai_session_max_requests == 20
    assert settings.ai_session_max_tokens == 50000
    assert settings.api_host == "127.0.0.1"
    assert settings.app_db == REPO_ROOT / ".local" / "app" / "matchbraid.sqlite"


@pytest.mark.parametrize("value", ["grid", "GRID", " grid "])
def test_grid_mode_is_explicitly_rejected(value: str) -> None:
    with pytest.raises(ConfigError) as error:
        Settings.from_env({"MATCHBRAID_DATA_MODE": value})
    assert error.value.code == "GRID_MODE_DISABLED"


def test_unknown_data_mode_is_rejected() -> None:
    with pytest.raises(ConfigError) as error:
        Settings.from_env({"MATCHBRAID_DATA_MODE": "live"})
    assert error.value.code == "DATA_MODE_INVALID"


def test_deterministic_provider_requires_explicit_test_opt_in() -> None:
    with pytest.raises(ConfigError) as error:
        Settings.from_env({"MATCHBRAID_AI_PROVIDER": "test"})
    assert error.value.code == "AI_PROVIDER_NOT_IMPLEMENTED"
    settings = Settings.from_env(
        {
            "MATCHBRAID_AI_PROVIDER": "test",
            "MATCHBRAID_ALLOW_TEST_PROVIDER": "true",
        }
    )
    assert settings.ai_provider == "test"
    assert settings.ai_allow_test_provider is True


@pytest.mark.parametrize("provider", ["anthropic", "local"])
def test_unsupported_runtime_ai_providers_are_rejected(provider: str) -> None:
    with pytest.raises(ConfigError) as error:
        Settings.from_env({"MATCHBRAID_AI_PROVIDER": provider})
    assert error.value.code == "AI_PROVIDER_NOT_IMPLEMENTED"


def test_openai_provider_requires_a_server_side_key() -> None:
    with pytest.raises(ConfigError) as error:
        Settings.from_env({"MATCHBRAID_AI_PROVIDER": "openai"})
    assert error.value.code == "AI_API_KEY_REQUIRED"


def test_openai_configuration_is_bounded_and_keeps_the_key_secret() -> None:
    settings = Settings.from_env(
        {
            "MATCHBRAID_AI_PROVIDER": "openai",
            "MATCHBRAID_AI_API_KEY": "sk-test-secret-key",
            "MATCHBRAID_AI_MODEL": "gpt-4o-mini",
        }
    )
    assert settings.ai_provider == "openai"
    assert settings.ai_model == "gpt-4o-mini"
    assert settings.ai_api_key is not None
    assert settings.ai_api_key.get_secret_value() == "sk-test-secret-key"
    assert "sk-test-secret-key" not in str(settings)
    assert "sk-test-secret-key" not in repr(settings)


@pytest.mark.parametrize("host", ["0.0.0.0", "192.168.1.20", "example.com"])  # noqa: S104
def test_non_loopback_hosts_are_rejected(host: str) -> None:
    with pytest.raises(ConfigError) as error:
        Settings.from_env({"MATCHBRAID_API_HOST": host})
    assert error.value.code == "API_HOST_NOT_LOOPBACK"


def test_container_bind_requires_explicit_opt_in() -> None:
    settings = Settings.from_env({"MATCHBRAID_API_HOST": "0.0.0.0", "MATCHBRAID_BIND_ALL_INTERFACES": "true"})  # noqa: S104
    assert settings.api_host == "0.0.0.0"  # noqa: S104


@pytest.mark.parametrize("origin", ["*", "https://example.com", "http://10.0.0.5:5173", "http://localhost:5173/app"])
def test_cors_origins_must_be_loopback(origin: str) -> None:
    with pytest.raises(ConfigError) as error:
        Settings.from_env({"MATCHBRAID_CORS_ORIGINS": origin})
    assert error.value.code == "CORS_ORIGIN_NOT_LOOPBACK"


def test_relative_database_paths_resolve_against_repository_root() -> None:
    settings = Settings.from_env({"MATCHBRAID_APP_DB": ".local/app/custom.sqlite"})
    assert settings.app_db == REPO_ROOT / ".local" / "app" / "custom.sqlite"
    with pytest.raises(ConfigError):
        Settings.from_env({"MATCHBRAID_APP_DB": "backend/app.sqlite"})


def test_database_inside_repository_must_be_under_ignored_local_dir() -> None:
    with pytest.raises(ConfigError) as error:
        Settings.from_env({"MATCHBRAID_APP_DB": str(REPO_ROOT / "docs" / "app.sqlite")})
    assert error.value.code == "APP_DB_LOCATION_REJECTED"


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("MATCHBRAID_API_PORT", "eighty"),
        ("MATCHBRAID_API_PORT", "70000"),
        ("MATCHBRAID_LOG_LEVEL", "verbose"),
        ("MATCHBRAID_AI_SESSION_MAX_REQUESTS", "0"),
        ("MATCHBRAID_AI_SESSION_MAX_TOKENS", "999"),
    ],
)
def test_invalid_values_raise_safe_errors(key: str, value: str) -> None:
    with pytest.raises(ConfigError) as error:
        Settings.from_env({key: value})
    assert value not in str(error.value)
