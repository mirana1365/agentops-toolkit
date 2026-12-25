"""Unit tests for Pydantic v2 ToolkitConfig, TOML loading, and precedence."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError as PydanticValidationError
from pydantic_core import InitErrorDetails

import agentops_toolkit.core as core_pkg
from agentops_toolkit.core import ConfigurationError, ToolkitConfig
from agentops_toolkit.core.config import _format_validation_error
from agentops_toolkit.core.security import DEFAULT_MAX_OUTPUT_CHARS


def test_config_defaults_and_exports() -> None:
    cfg = ToolkitConfig()
    assert cfg.db_path == "agentops.db"
    assert cfg.default_provider == "mock"
    assert cfg.log_level == "INFO"
    assert cfg.request_timeout_seconds == 30.0
    assert cfg.openai_base_url == "https://api.openai.com/v1"
    assert cfg.ollama_base_url == "http://127.0.0.1:11434"
    assert cfg.api_key_env is None
    assert cfg.max_retries == 2
    assert cfg.allow_insecure_http is False
    assert cfg.strict_no_tools is False
    assert cfg.busy_timeout_ms == 5_000
    assert cfg.max_response_bytes == 10_485_760
    assert cfg.max_output_chars == DEFAULT_MAX_OUTPUT_CHARS
    assert "LogLevel" in core_pkg.__all__
    assert "ToolkitConfig" in core_pkg.__all__


def test_config_frozen_and_extra_forbid() -> None:
    cfg = ToolkitConfig()
    with pytest.raises(PydanticValidationError):
        cfg.db_path = "other.db"  # type: ignore[misc]
    with pytest.raises(PydanticValidationError):
        ToolkitConfig.model_validate({"unknown_key": 1})


def test_from_env_parses_all_supported_variables_and_ignores_toml(tmp_path: Path) -> None:
    (tmp_path / ".agentops.toml").write_text('db_path = "from-toml.db"\n', encoding="utf-8")
    env = {
        "AGENTOPS_DB_PATH": "env.db",
        "AGENTOPS_DEFAULT_PROVIDER": "ollama",
        "AGENTOPS_LOG_LEVEL": "  debug  ",
        "AGENTOPS_TIMEOUT_SECONDS": "15.5",
        "OPENAI_BASE_URL": "http://remote.example/v1",
        "OLLAMA_BASE_URL": "http://127.0.0.1:11435",
        "AGENTOPS_MAX_RETRIES": "0",
        "AGENTOPS_ALLOW_INSECURE_HTTP": "yes",
        "AGENTOPS_STRICT_NO_TOOLS": "on",
        "AGENTOPS_BUSY_TIMEOUT_MS": "2500",
        "AGENTOPS_MAX_RESPONSE_BYTES": "2048",
        "AGENTOPS_MAX_OUTPUT_CHARS": "0",
    }
    cfg = ToolkitConfig.from_env(env)
    assert cfg.db_path == "env.db"
    assert cfg.default_provider == "ollama"
    assert cfg.log_level == "DEBUG"
    assert cfg.request_timeout_seconds == 15.5
    assert cfg.openai_base_url == "http://remote.example/v1"
    assert cfg.ollama_base_url == "http://127.0.0.1:11435"
    assert cfg.max_retries == 0
    assert cfg.allow_insecure_http is True
    assert cfg.strict_no_tools is True
    assert cfg.busy_timeout_ms == 2500
    assert cfg.max_response_bytes == 2048
    assert cfg.max_output_chars == 0

    # from_env must ignore ambient .agentops.toml when env is empty
    assert ToolkitConfig.from_env({}).db_path == "agentops.db"


@pytest.mark.parametrize("raw", ["1", "true", "TRUE", " yes ", "On"])
def test_boolean_env_parsing_true(raw: str) -> None:
    cfg = ToolkitConfig.from_env(
        {"AGENTOPS_ALLOW_INSECURE_HTTP": raw, "AGENTOPS_STRICT_NO_TOOLS": raw}
    )
    assert cfg.allow_insecure_http is True
    assert cfg.strict_no_tools is True


@pytest.mark.parametrize("raw", ["0", "false", "FALSE", " no ", "Off"])
def test_boolean_env_parsing_false(raw: str) -> None:
    cfg = ToolkitConfig.from_env(
        {"AGENTOPS_ALLOW_INSECURE_HTTP": raw, "AGENTOPS_STRICT_NO_TOOLS": raw}
    )
    assert cfg.allow_insecure_http is False
    assert cfg.strict_no_tools is False


@pytest.mark.parametrize("raw", ["", "2", "maybe", "y", "n", "enabled", "sk-secret123456"])
def test_boolean_env_parsing_rejects_invalid_and_hides_value(raw: str) -> None:
    with pytest.raises(ConfigurationError) as exc_info:
        ToolkitConfig.from_env({"AGENTOPS_ALLOW_INSECURE_HTTP": raw})
    assert "AGENTOPS_ALLOW_INSECURE_HTTP" in str(exc_info.value)
    assert "sk-secret123456" not in str(exc_info.value)


def test_load_missing_files_falls_back_to_defaults(tmp_path: Path) -> None:
    cfg = ToolkitConfig.load(env={}, cwd=tmp_path)
    assert cfg == ToolkitConfig()


def test_load_from_agentops_toml_and_replaces_pyproject(tmp_path: Path) -> None:
    (tmp_path / ".agentops.toml").write_text(
        'db_path = "dot.db"\n'
        'default_provider = "openai"\n'
        'api_key_env = "CUSTOM_API_KEY"\n'
        'log_level = " warning "\n'
        "max_retries = 4\n"
        "allow_insecure_http = true\n",
        encoding="utf-8",
    )
    (tmp_path / "pyproject.toml").write_text(
        "[tool.agentops]\n"
        'db_path = "pyproject.db"\n'
        "strict_no_tools = true\n"
        "busy_timeout_ms = 9999\n",
        encoding="utf-8",
    )

    cfg = ToolkitConfig.load(env={}, cwd=tmp_path)
    assert cfg.db_path == "dot.db"
    assert cfg.default_provider == "openai"
    assert cfg.api_key_env == "CUSTOM_API_KEY"
    assert cfg.log_level == "WARNING"
    assert cfg.max_retries == 4
    assert cfg.allow_insecure_http is True
    # Replace semantics: pyproject.toml values must NOT merge into .agentops.toml
    assert cfg.strict_no_tools is False
    assert cfg.busy_timeout_ms == 5_000


def test_load_from_pyproject_toml_ignores_unrelated_tool_sections(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        "[tool.other]\n"
        'api_key = "not-in-agentops"\n'
        "[tool.agentops]\n"
        'db_path = "proj.db"\n'
        "max_retries = 1\n",
        encoding="utf-8",
    )
    cfg = ToolkitConfig.load(env={}, cwd=tmp_path)
    assert cfg.db_path == "proj.db"
    assert cfg.max_retries == 1


def test_load_explicit_config_path_and_precedence(tmp_path: Path) -> None:
    explicit = tmp_path / "custom.toml"
    explicit.write_text(
        'db_path = "toml.db"\n'
        'default_provider = "ollama"\n'
        'log_level = "debug"\n'
        "max_retries = 3\n"
        "busy_timeout_ms = 7000\n",
        encoding="utf-8",
    )
    (tmp_path / ".agentops.toml").write_text('db_path = "shadowed.db"\n', encoding="utf-8")

    env = {
        "AGENTOPS_DB_PATH": "env.db",
        "AGENTOPS_LOG_LEVEL": "error",
        "AGENTOPS_MAX_RETRIES": "5",
    }
    cli_overrides: dict[str, Any] = {
        "db_path": "cli.db",
        "log_level": None,  # omitted CLI value must NOT overwrite env
        "default_provider": None,  # omitted CLI value must NOT overwrite TOML
        "max_retries": None,
        "strict_no_tools": True,
    }
    cfg = ToolkitConfig.load(
        cli_overrides=cli_overrides,
        env=env,
        config_path="custom.toml",
        cwd=tmp_path,
    )
    assert cfg.db_path == "cli.db"
    assert cfg.log_level == "ERROR"
    assert cfg.max_retries == 5
    assert cfg.default_provider == "ollama"
    assert cfg.busy_timeout_ms == 7000
    assert cfg.strict_no_tools is True


def test_load_explicit_pyproject_path(tmp_path: Path) -> None:
    explicit = tmp_path / "pyproject.toml"
    explicit.write_text('[tool.agentops]\ndb_path = "explicit-proj.db"\n', encoding="utf-8")
    cfg = ToolkitConfig.load(env={}, config_path=explicit)
    assert cfg.db_path == "explicit-proj.db"


def test_load_missing_explicit_config_path_raises(tmp_path: Path) -> None:
    with pytest.raises(ConfigurationError, match="not found"):
        ToolkitConfig.load(env={}, config_path=tmp_path / "missing.toml")


def test_load_malformed_toml_raises_without_leaking_content(tmp_path: Path) -> None:
    bad = tmp_path / ".agentops.toml"
    bad.write_text('api_key = "sk-supersecretvalue123"\n[broken', encoding="utf-8")
    with pytest.raises(ConfigurationError) as exc_info:
        ToolkitConfig.load(env={}, cwd=tmp_path)
    assert "Malformed TOML" in str(exc_info.value)
    assert "sk-supersecretvalue123" not in str(exc_info.value)


def test_load_invalid_pyproject_tool_sections(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text('tool = "invalid"\n', encoding="utf-8")
    with pytest.raises(ConfigurationError, match=r"\[tool\]"):
        ToolkitConfig.load(env={}, cwd=tmp_path)

    (tmp_path / "pyproject.toml").write_text('[tool]\nagentops = "invalid"\n', encoding="utf-8")
    with pytest.raises(ConfigurationError, match=r"\[tool\.agentops\]"):
        ToolkitConfig.load(env={}, cwd=tmp_path)


@pytest.mark.parametrize(
    "toml_body",
    [
        'api_key = "sk-secret123456"\n',
        'API-Key = "sk-secret123456"\n',
        'token = "tok-secret123456"\n',
        'password = "pw-secret123456"\n',
        'client_secret = "cs-secret123456"\n',
        '[nested]\naccess-token = "nested-secret"\n',
        '[[items]]\ndb_password = "array-secret"\n',
    ],
)
def test_toml_rejects_prohibited_secret_keys_recursively(tmp_path: Path, toml_body: str) -> None:
    (tmp_path / ".agentops.toml").write_text(toml_body, encoding="utf-8")
    with pytest.raises(ConfigurationError) as exc_info:
        ToolkitConfig.load(env={}, cwd=tmp_path)
    message = str(exc_info.value)
    assert "Prohibited secret key" in message
    assert "sk-secret123456" not in message
    assert "tok-secret123456" not in message
    assert "pw-secret123456" not in message
    assert "cs-secret123456" not in message
    assert "nested-secret" not in message
    assert "array-secret" not in message


def test_toml_allows_api_key_env_and_does_not_block_cookie_key_as_secret(tmp_path: Path) -> None:
    (tmp_path / ".agentops.toml").write_text('api_key_env = "MY_API_KEY"\n', encoding="utf-8")
    cfg = ToolkitConfig.load(env={}, cwd=tmp_path)
    assert cfg.api_key_env == "MY_API_KEY"

    # cookie is not in the approved TOML prohibited-key list; extra="forbid" rejects it normally
    (tmp_path / ".agentops.toml").write_text('cookie = "abc"\n', encoding="utf-8")
    with pytest.raises(ConfigurationError) as exc_info:
        ToolkitConfig.load(env={}, cwd=tmp_path)
    message = str(exc_info.value)
    assert "Extra inputs are not permitted" in message
    assert "Prohibited secret key" not in message


def test_toml_rejects_unknown_keys_and_native_type_violations(tmp_path: Path) -> None:
    (tmp_path / ".agentops.toml").write_text("unknown_setting = true\n", encoding="utf-8")
    with pytest.raises(ConfigurationError):
        ToolkitConfig.load(env={}, cwd=tmp_path)

    (tmp_path / ".agentops.toml").write_text('allow_insecure_http = "true"\n', encoding="utf-8")
    with pytest.raises(ConfigurationError):
        ToolkitConfig.load(env={}, cwd=tmp_path)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"db_path": ""},
        {"db_path": "   "},
        {"default_provider": ""},
        {"openai_base_url": "   "},
        {"ollama_base_url": ""},
        {"api_key_env": ""},
        {"api_key_env": "   "},
        {"log_level": "debug"},
        {"log_level": "TRACE"},
        {"request_timeout_seconds": 0},
        {"request_timeout_seconds": -1.0},
        {"request_timeout_seconds": float("nan")},
        {"request_timeout_seconds": float("inf")},
        {"max_retries": -1},
        {"max_retries": 6},
        {"max_retries": True},
        {"busy_timeout_ms": 0},
        {"busy_timeout_ms": -100},
        {"max_response_bytes": 0},
        {"max_output_chars": -1},
        {"allow_insecure_http": "true"},
        {"strict_no_tools": 1},
    ],
)
def test_direct_construction_raises_pydantic_validation_error(kwargs: dict[str, Any]) -> None:
    with pytest.raises(PydanticValidationError):
        ToolkitConfig(**kwargs)


def test_env_error_messages_do_not_leak_secret_values() -> None:
    with pytest.raises(ConfigurationError) as timeout_exc:
        ToolkitConfig.from_env({"AGENTOPS_TIMEOUT_SECONDS": "sk-secret123456"})
    assert "sk-secret123456" not in str(timeout_exc.value)

    with pytest.raises(ConfigurationError) as int_exc:
        ToolkitConfig.from_env({"AGENTOPS_MAX_RETRIES": "sk-secret123456"})
    assert "sk-secret123456" not in str(int_exc.value)

    with pytest.raises(ConfigurationError) as level_exc:
        ToolkitConfig.from_env({"AGENTOPS_LOG_LEVEL": "sk-secret123456"})
    assert "sk-secret123456" not in str(level_exc.value)


def test_windows_posix_and_rtl_paths_and_no_db_created(tmp_path: Path) -> None:
    rtl_db = tmp_path / "داده" / "runs.db"
    cfg = ToolkitConfig.load(
        env={
            "AGENTOPS_DB_PATH": str(rtl_db),
            "OPENAI_BASE_URL": "http://remote.example/v1",
        },
        cwd=tmp_path,
    )
    assert cfg.db_path == str(rtl_db)
    assert not rtl_db.exists()
    # Non-loopback http:// URL must not be eagerly rejected by ToolkitConfig
    assert cfg.openai_base_url == "http://remote.example/v1"

    win_cfg = ToolkitConfig(db_path=r"C:\data\agentops.db")
    assert win_cfg.db_path == r"C:\data\agentops.db"
    posix_cfg = ToolkitConfig(db_path="/var/lib/agentops/runs.db")
    assert posix_cfg.db_path == "/var/lib/agentops/runs.db"


def test_config_does_not_read_agentops_config_env_var(tmp_path: Path) -> None:
    cfg_file = tmp_path / "ignored.toml"
    cfg_file.write_text('db_path = "should-not-load.db"\n', encoding="utf-8")
    cfg = ToolkitConfig.load(
        env={"AGENTOPS_CONFIG": str(cfg_file), "AGENTOPS_CONFIG_PATH": str(cfg_file)},
        cwd=tmp_path,
    )
    assert cfg.db_path == "agentops.db"


def test_load_does_not_eagerly_reject_url_ssrf_targets(tmp_path: Path) -> None:
    cfg = ToolkitConfig.load(
        env={"OPENAI_BASE_URL": "http://169.254.169.254/latest/meta-data/"},
        cwd=tmp_path,
    )
    assert cfg.openai_base_url == "http://169.254.169.254/latest/meta-data/"


def test_load_invalid_utf8_toml_raises_configuration_error(tmp_path: Path) -> None:
    (tmp_path / ".agentops.toml").write_bytes(b"\xff\xfe\x00\x00")
    with pytest.raises(ConfigurationError) as exc_info:
        ToolkitConfig.load(env={}, cwd=tmp_path)
    assert "Malformed TOML" in str(exc_info.value)


def test_cli_false_and_zero_override_env_and_toml(tmp_path: Path) -> None:
    (tmp_path / ".agentops.toml").write_text(
        "allow_insecure_http = true\n"
        "strict_no_tools = true\n"
        "max_retries = 4\n"
        "max_output_chars = 100\n",
        encoding="utf-8",
    )
    env = {
        "AGENTOPS_ALLOW_INSECURE_HTTP": "true",
        "AGENTOPS_MAX_RETRIES": "3",
        "AGENTOPS_MAX_OUTPUT_CHARS": "50",
    }
    cli_overrides: dict[str, Any] = {
        "allow_insecure_http": False,
        "strict_no_tools": False,
        "max_retries": 0,
        "max_output_chars": 0,
    }
    cfg = ToolkitConfig.load(cli_overrides=cli_overrides, env=env, cwd=tmp_path)
    assert cfg.allow_insecure_http is False
    assert cfg.strict_no_tools is False
    assert cfg.max_retries == 0
    assert cfg.max_output_chars == 0


@pytest.mark.parametrize(
    ("toml_body", "secret_fragment"),
    [
        ('"sk-mykey1234567890_token" = "x"\n', "sk-mykey1234567890"),
        ('"custom_opaque_secret_value" = "y"\n', "custom_opaque_secret_value"),
    ],
)
def test_toml_prohibited_key_name_does_not_leak_in_error(
    tmp_path: Path, toml_body: str, secret_fragment: str
) -> None:
    (tmp_path / ".agentops.toml").write_text(toml_body, encoding="utf-8")
    with pytest.raises(ConfigurationError) as exc_info:
        ToolkitConfig.load(env={}, cwd=tmp_path)
    message = str(exc_info.value)
    assert "Prohibited secret key" in message
    assert secret_fragment not in message


@pytest.mark.parametrize(
    "toml_body",
    [
        '[nested]\napi_key_env = "FOO"\n',
        '[[items]]\napi_key_env = "FOO"\n',
        'api-key-env = "FOO"\n',
        'API_KEY_ENV = "FOO"\n',
    ],
)
def test_toml_rejects_nested_and_variant_api_key_env(tmp_path: Path, toml_body: str) -> None:
    (tmp_path / ".agentops.toml").write_text(toml_body, encoding="utf-8")
    with pytest.raises(ConfigurationError) as exc_info:
        ToolkitConfig.load(env={}, cwd=tmp_path)
    message = str(exc_info.value)
    assert "Prohibited secret key" in message
    assert "FOO" not in message


def test_toml_allows_root_api_key_env_in_pyproject_agentops_section(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        '[tool.agentops]\napi_key_env = "PROJECT_API_KEY"\n',
        encoding="utf-8",
    )
    cfg = ToolkitConfig.load(env={}, cwd=tmp_path)
    assert cfg.api_key_env == "PROJECT_API_KEY"


def test_toml_rejects_deeply_nested_list_table_secret_key(tmp_path: Path) -> None:
    (tmp_path / ".agentops.toml").write_text(
        'a = [[{b = {password = "pw-deep"}}]]\n',
        encoding="utf-8",
    )
    with pytest.raises(ConfigurationError) as exc_info:
        ToolkitConfig.load(env={}, cwd=tmp_path)
    message = str(exc_info.value)
    assert "Prohibited secret key" in message
    assert "pw-deep" not in message


@pytest.mark.parametrize("config_path", ["", "   "])
def test_load_empty_or_whitespace_config_path_raises(tmp_path: Path, config_path: str) -> None:
    with pytest.raises(ConfigurationError, match="not found"):
        ToolkitConfig.load(env={}, config_path=config_path, cwd=tmp_path)


def test_load_directory_as_config_path_raises(tmp_path: Path) -> None:
    with pytest.raises(ConfigurationError, match="not found"):
        ToolkitConfig.load(env={}, config_path=tmp_path, cwd=tmp_path)


@pytest.mark.parametrize(
    "pyproject_body",
    [
        '[project]\nname = "demo"\n',
        "[tool.other]\nvalue = 1\n",
    ],
)
def test_load_explicit_pyproject_without_agentops_section_uses_defaults(
    tmp_path: Path, pyproject_body: str
) -> None:
    (tmp_path / ".agentops.toml").write_text('db_path = "shadowed.db"\n', encoding="utf-8")
    explicit = tmp_path / "pyproject.toml"
    explicit.write_text(pyproject_body, encoding="utf-8")
    cfg = ToolkitConfig.load(env={}, config_path=explicit, cwd=tmp_path)
    assert cfg == ToolkitConfig()


@pytest.mark.parametrize("raw", ["nan", "inf", "-inf"])
def test_env_timeout_rejects_non_finite_values(raw: str) -> None:
    with pytest.raises(ConfigurationError) as exc_info:
        ToolkitConfig.from_env({"AGENTOPS_TIMEOUT_SECONDS": raw})
    assert "request_timeout_seconds" in str(exc_info.value)


def test_env_max_retries_rejects_float_string() -> None:
    with pytest.raises(ConfigurationError) as exc_info:
        ToolkitConfig.from_env({"AGENTOPS_MAX_RETRIES": "2.0"})
    assert "AGENTOPS_MAX_RETRIES" in str(exc_info.value)


def test_toml_max_retries_rejects_boolean(tmp_path: Path) -> None:
    (tmp_path / ".agentops.toml").write_text("max_retries = true\n", encoding="utf-8")
    with pytest.raises(ConfigurationError) as exc_info:
        ToolkitConfig.load(env={}, cwd=tmp_path)
    assert "max_retries" in str(exc_info.value)


@pytest.mark.parametrize("raw", ["nan", "inf", "-inf"])
def test_toml_timeout_rejects_non_finite_values(tmp_path: Path, raw: str) -> None:
    (tmp_path / ".agentops.toml").write_text(f"request_timeout_seconds = {raw}\n", encoding="utf-8")
    with pytest.raises(ConfigurationError) as exc_info:
        ToolkitConfig.load(env={}, cwd=tmp_path)
    assert "request_timeout_seconds" in str(exc_info.value)


def test_cli_unknown_override_key_rejected(tmp_path: Path) -> None:
    with pytest.raises(ConfigurationError) as exc_info:
        ToolkitConfig.load(cli_overrides={"unknown_cli_flag": 1}, env={}, cwd=tmp_path)
    assert "Extra inputs are not permitted" in str(exc_info.value)


def test_cli_non_string_log_level_rejected(tmp_path: Path) -> None:
    with pytest.raises(ConfigurationError) as exc_info:
        ToolkitConfig.load(cli_overrides={"log_level": 123}, env={}, cwd=tmp_path)
    assert "log_level" in str(exc_info.value)


def test_load_toml_os_error_translated_safely(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg_file = tmp_path / ".agentops.toml"
    cfg_file.write_text('db_path = "ok.db"\n', encoding="utf-8")
    orig_open = Path.open

    def _failing_open(self: Path, *args: Any, **kwargs: Any) -> Any:
        if self == cfg_file:
            raise PermissionError("secret-os-detail")
        return orig_open(self, *args, **kwargs)

    monkeypatch.setattr(Path, "open", _failing_open)
    with pytest.raises(ConfigurationError) as exc_info:
        ToolkitConfig.load(env={}, cwd=tmp_path)
    message = str(exc_info.value)
    assert "Failed to read configuration file" in message
    assert "PermissionError" in message
    assert "secret-os-detail" not in message


_UNTRUSTED_UNKNOWN_KEYS = [
    "sk-proj-1234567890abcdef",
    "Bearer abcdefghijklmnop1234",
    "ghp_99999999999999999999",
    "opaque_credential_z9x8c7v6b5",
    "bad\nkey",
    "123",
]


@pytest.mark.parametrize("bad_key", _UNTRUSTED_UNKNOWN_KEYS)
def test_toml_unknown_key_does_not_leak_in_error_location(tmp_path: Path, bad_key: str) -> None:
    escaped = bad_key.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
    (tmp_path / ".agentops.toml").write_text(
        f'"{escaped}" = "sk-val-1234567890"\n', encoding="utf-8"
    )
    with pytest.raises(ConfigurationError) as exc_info:
        ToolkitConfig.load(env={}, cwd=tmp_path)
    message = str(exc_info.value)
    assert message == "unknown configuration key: Extra inputs are not permitted"
    assert bad_key not in message
    assert "sk-val-1234567890" not in message


@pytest.mark.parametrize("bad_key", _UNTRUSTED_UNKNOWN_KEYS)
def test_cli_unknown_key_does_not_leak_in_error_location(tmp_path: Path, bad_key: str) -> None:
    with pytest.raises(ConfigurationError) as exc_info:
        ToolkitConfig.load(
            cli_overrides={bad_key: "sk-val-1234567890"},
            env={},
            cwd=tmp_path,
        )
    message = str(exc_info.value)
    assert message == "unknown configuration key: Extra inputs are not permitted"
    assert bad_key not in message
    assert "sk-val-1234567890" not in message


def test_cli_non_string_key_does_not_leak_in_error_location(tmp_path: Path) -> None:
    with pytest.raises(ConfigurationError) as exc_info:
        ToolkitConfig.load(
            cli_overrides={123: "sk-val-1234567890"},  # type: ignore[dict-item]
            env={},
            cwd=tmp_path,
        )
    message = str(exc_info.value)
    assert message == "invalid configuration key: Keys should be strings"
    assert "123" not in message
    assert "sk-val-1234567890" not in message


def test_format_validation_error_replaces_unknown_location_segments() -> None:
    line_errors: list[InitErrorDetails] = [
        {
            "type": "string_type",
            "loc": ("db_path", "opaque_nested_secret_key"),
            "input": "sk-val-1234567890",
        },
        {
            "type": "int_type",
            "loc": ("unknown_top_secret_key",),
            "input": "sk-val-1234567890",
        },
    ]
    exc = PydanticValidationError.from_exception_data("ToolkitConfig", line_errors)
    message = _format_validation_error(exc, allowed_fields=ToolkitConfig.model_fields)
    assert "db_path.<unknown>: Input should be a valid string" in message
    assert "<unknown>: Input should be a valid integer" in message
    assert "opaque_nested_secret_key" not in message
    assert "unknown_top_secret_key" not in message
    assert "sk-val-1234567890" not in message


def test_known_invalid_fields_preserve_clear_messages_without_values(tmp_path: Path) -> None:
    with pytest.raises(ConfigurationError) as cli_exc:
        ToolkitConfig.load(
            cli_overrides={"log_level": "sk-secretvalue123456", "db_path": "   "},
            env={},
            cwd=tmp_path,
        )
    cli_message = str(cli_exc.value)
    assert "log_level: Input should be 'DEBUG', 'INFO', 'WARNING' or 'ERROR'" in cli_message
    assert "db_path: Value error, must not be empty or whitespace-only" in cli_message
    assert "sk-secretvalue123456" not in cli_message

    with pytest.raises(ConfigurationError) as env_exc:
        ToolkitConfig.from_env({"AGENTOPS_LOG_LEVEL": "sk-secretvalue123456"})
    env_message = str(env_exc.value)
    assert env_message == "log_level: Input should be 'DEBUG', 'INFO', 'WARNING' or 'ERROR'"
    assert "sk-secretvalue123456" not in env_message


def test_toml_pyproject_unknown_secret_key_does_not_leak(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        '[tool.agentops]\n"sk-proj-1234567890abcdef" = "val"\n',
        encoding="utf-8",
    )
    with pytest.raises(ConfigurationError) as exc_info:
        ToolkitConfig.load(env={}, cwd=tmp_path)
    message = str(exc_info.value)
    assert message == "unknown configuration key: Extra inputs are not permitted"
    assert "sk-proj-1234567890abcdef" not in message
