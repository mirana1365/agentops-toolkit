"""Unit tests for centralized security helpers in core.security."""

from __future__ import annotations

import pytest

import agentops_toolkit.core as core_pkg
from agentops_toolkit.core import (
    ConfigurationError,
    PolicyError,
    ValidationError,
    escape_csv_cell,
    escape_markdown_cell,
    redact_mapping,
    safe_endpoint_label,
    scrub_text,
    truncate_output,
    validate_outbound_url,
)
from agentops_toolkit.core import security as core_security

SECURITY_EXPORTS = (
    "escape_csv_cell",
    "escape_markdown_cell",
    "redact_mapping",
    "safe_endpoint_label",
    "scrub_text",
    "truncate_output",
    "validate_outbound_url",
)


@pytest.mark.parametrize("name", SECURITY_EXPORTS)
def test_security_helpers_exported_from_core(name: str) -> None:
    assert name in core_pkg.__all__
    assert getattr(core_pkg, name) is getattr(core_security, name)


@pytest.mark.parametrize(
    "key",
    [
        "api_key",
        "API_KEY",
        "x-api-key",
        "apikey",
        "ApiKey",
        "authorization",
        "Authorization",
        "proxy-authorization",
        "password",
        "db-password",
        "secret",
        "client-secret",
        "token",
        "access-token",
        "cookie",
        "Cookie",
        "set_cookie",
        "Set-Cookie",
    ],
)
def test_redact_mapping_sensitive_key_markers(key: str) -> None:
    result = redact_mapping({key: "sensitive-value"})
    assert result[key] == "[REDACTED]"


@pytest.mark.parametrize(
    "key",
    ["prompt_tokens", "completion_tokens", "total_tokens"],
)
def test_redact_mapping_token_count_exemptions(key: str) -> None:
    result = redact_mapping({key: 42})
    assert result[key] == 42


def test_redact_mapping_does_not_exempt_non_exact_token_keys() -> None:
    result = redact_mapping({"my_prompt_tokens": "secret-val", "total_tokens_key": "abc"})
    assert result["my_prompt_tokens"] == "[REDACTED]"
    assert result["total_tokens_key"] == "[REDACTED]"


def test_redact_mapping_preserves_nested_containers_and_scrubs_strings() -> None:
    payload = {
        "headers": {"Authorization": "Bearer header-secret"},
        "note": "using Bearer inline.token+1= and sk-1234567890ab",
        "items": ["custom-val", {"Set-Cookie": "sid=abc"}, ("ok", "sk-abcdefghijkl")],
        "pair": ("safe", ["custom-val", 7]),
        "total_tokens": 10,
    }
    redacted = redact_mapping(payload, secrets=["custom-val", ""])

    assert redacted["headers"]["Authorization"] == "[REDACTED]"
    assert redacted["note"] == "using [REDACTED] and [REDACTED]"
    assert isinstance(redacted["items"], list)
    assert redacted["items"][0] == "[REDACTED]"
    assert redacted["items"][1] == {"Set-Cookie": "[REDACTED]"}
    assert isinstance(redacted["items"][2], tuple)
    assert redacted["items"][2] == ("ok", "[REDACTED]")
    assert isinstance(redacted["pair"], tuple)
    assert isinstance(redacted["pair"][1], list)
    assert redacted["pair"] == ("safe", ["[REDACTED]", 7])
    assert redacted["total_tokens"] == 10
    assert payload["items"][0] == "custom-val"


def test_scrub_text_patterns_supplied_secrets_and_unicode() -> None:
    sample = (
        "سلام custom-secret و short-secret-12345 و Bearer eyJhbGciOi.123+/= "
        "و sk-A1b2C3d4E5f6_789-0 task-123456789012"
    )
    scrubbed = scrub_text(sample, secrets=["custom-secret", "custom-secret-longer", ""])
    assert scrubbed == (
        "سلام [REDACTED] و short-secret-12345 و [REDACTED] و [REDACTED] task-123456789012"
    )


def test_scrub_text_prefers_longest_secret_and_skips_short_sk_prefix() -> None:
    assert scrub_text("prefix-long", secrets=["prefix", "prefix-long"]) == "[REDACTED]"
    assert scrub_text("sk-12345678901") == "sk-12345678901"
    assert scrub_text("sk-123456789012") == "[REDACTED]"
    assert scrub_text("bearer lowercase.tok") == "[REDACTED]"


@pytest.mark.parametrize(
    "url",
    [
        "https://api.openai.com/v1",
        "https://example.com:8443/v1/chat?foo=bar",
        "https://user:pass@example.com/v1",
        "http://127.0.0.1:11434",
        "http://127.0.0.1:11434/api/chat",
        "http://localhost:11434",
        "http://LOCALHOST.:11434/api/chat",
        "http://[::1]:11434",
        "http://[::ffff:127.0.0.1]:11434",
    ],
)
def test_validate_outbound_url_allows_https_and_loopback_http(url: str) -> None:
    assert validate_outbound_url(url) == url


@pytest.mark.parametrize(
    "url",
    [
        "",
        "not-a-url",
        "https://",
        "http:///only-path",
        "file:///etc/passwd",
        "ftp://example.com/file",
        "javascript:alert(1)",
        "https://example.com:notaport/v1",
        "https://example.com:99999/v1",
        "https://example.com/has space",
        "https://example.com/\nheader",
    ],
)
def test_validate_outbound_url_rejects_malformed_or_unsupported(url: str) -> None:
    with pytest.raises(ConfigurationError) as exc_info:
        validate_outbound_url(url)
    assert exc_info.value.code == "CONFIG_ERROR"


@pytest.mark.parametrize(
    "url",
    [
        "http://remote.example/v1",
        "http://10.0.0.5:11434/api/chat",
        "http://172.16.1.10:8080/v1",
        "http://192.168.1.25:11434/api/chat",
    ],
)
def test_validate_outbound_url_non_loopback_http_and_rfc1918_opt_in(url: str) -> None:
    with pytest.raises(PolicyError) as exc_info:
        validate_outbound_url(url)
    assert exc_info.value.code == "POLICY_ERROR"
    assert validate_outbound_url(url, allow_insecure_http=True) == url


@pytest.mark.parametrize(
    "url",
    [
        "https://10.0.0.5:8443/v1",
        "https://172.16.0.1/v1",
        "https://192.168.1.100/v1",
    ],
)
def test_validate_outbound_url_allows_rfc1918_https(url: str) -> None:
    assert validate_outbound_url(url) == url


@pytest.mark.parametrize(
    "url",
    [
        "http://169.254.0.0/",
        "http://169.254.0.1/",
        "http://169.254.169.254/latest/meta-data/",
        "https://169.254.169.254/latest/meta-data/",
        "http://169.254.255.255/",
        "http://[::ffff:169.254.0.1]/",
        "http://[::ffff:169.254.169.254]/latest/meta-data/",
        "https://[::ffff:169.254.169.254]/",
        "http://[::ffff:a9fe:a9fe]/latest/meta-data/",
        "http://metadata.google.internal/computeMetadata/v1/",
        "https://metadata.google.internal/computeMetadata/v1/",
        "http://METADATA.GOOGLE.INTERNAL/",
        "http://metadata.google.internal./",
        "https://Metadata.Google.Internal.../computeMetadata/v1/",
    ],
)
def test_validate_outbound_url_always_blocks_link_local_and_metadata(url: str) -> None:
    with pytest.raises(PolicyError) as default_exc:
        validate_outbound_url(url)
    assert default_exc.value.code == "POLICY_ERROR"

    with pytest.raises(PolicyError) as opt_in_exc:
        validate_outbound_url(url, allow_insecure_http=True)
    assert opt_in_exc.value.code == "POLICY_ERROR"


def test_validate_outbound_url_error_hides_credentials_and_query() -> None:
    secret_url = "http://admin:supersecret@remote.example:8080/v1?api_key=sk-secretval"
    with pytest.raises(PolicyError) as exc_info:
        validate_outbound_url(secret_url)
    message = str(exc_info.value)
    assert "admin" not in message
    assert "supersecret" not in message
    assert "sk-secretval" not in message
    assert "http://remote.example:8080/v1" in message


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        (
            "https://user:pass@api.example.com:8443/v1/chat?api_key=secret#frag",
            "https://api.example.com:8443/v1/chat",
        ),
        ("http://admin:pw@127.0.0.1:11434/api/chat?x=1", "http://127.0.0.1:11434/api/chat"),
        ("http://[::1]:11434/api/chat?debug=true#top", "http://[::1]:11434/api/chat"),
        ("https://api.openai.com", "https://api.openai.com"),
        ("http://user:secret@bad:notaport/path", "<invalid-url>"),
        ("not-a-url", "<invalid-url>"),
    ],
)
def test_safe_endpoint_label(url: str, expected: str) -> None:
    label = safe_endpoint_label(url)
    assert label == expected
    assert "secret" not in label
    assert "pass" not in label
    assert "pw" not in label


def test_truncate_output_boundaries_and_invalid_limits() -> None:
    assert truncate_output("hello", 10) == ("hello", False)
    assert truncate_output("hello", 5) == ("hello", False)
    assert truncate_output("hello", 4) == ("hell", True)
    assert truncate_output("سلام دنیا", 4) == ("سلام", True)
    assert truncate_output("", 0) == ("", False)
    assert truncate_output("x", 0) == ("", True)

    full = "a" * 1_048_576
    assert truncate_output(full) == (full, False)
    assert truncate_output(full + "b") == (full, True)

    with pytest.raises(ValidationError):
        truncate_output("hello", -1)
    with pytest.raises(ValidationError):
        truncate_output("hello", True)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("a|b", r"a\|b"),
        ("line1\nline2", "line1<br>line2"),
        ("line1\r\nline2\rline3", "line1<br>line2<br>line3"),
        ("سلام | دنیا\nخط دوم", r"سلام \| دنیا<br>خط دوم"),
        (None, ""),
        (123, "123"),
    ],
)
def test_escape_markdown_cell(value: object, expected: str) -> None:
    assert escape_markdown_cell(value) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("=SUM(A1:A2)", "'=SUM(A1:A2)"),
        ("+1+2", "'+1+2"),
        ("-cmd", "'-cmd"),
        ("@calc", "'@calc"),
        ("\tleading", "'\tleading"),
        ("\rleading", "'\rleading"),
        ("normal text", "normal text"),
        ("متن فارسی", "متن فارسی"),
        ("", ""),
        (None, ""),
        (-42, "'-42"),
    ],
)
def test_escape_csv_cell(value: object, expected: str) -> None:
    assert escape_csv_cell(value) == expected
