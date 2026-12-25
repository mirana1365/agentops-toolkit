"""Centralized security helpers for redaction, URL validation, truncation, and escaping."""

from __future__ import annotations

import ipaddress
import re
import urllib.parse
from collections.abc import Collection, Mapping
from typing import Any

from agentops_toolkit.core.errors import ConfigurationError, PolicyError, ValidationError

REDACTED = "[REDACTED]"
DEFAULT_MAX_OUTPUT_CHARS = 1_048_576

_SENSITIVE_KEY_MARKERS = (
    "api_key",
    "apikey",
    "authorization",
    "password",
    "secret",
    "token",
    "cookie",
    "set_cookie",
)
_EXEMPT_KEYS = frozenset({"prompt_tokens", "completion_tokens", "total_tokens"})
_BEARER_PATTERN = re.compile(r"Bearer\s+[A-Za-z0-9._\-+/=]+", re.IGNORECASE)
_SK_KEY_PATTERN = re.compile(r"(?<![A-Za-z0-9])sk-[A-Za-z0-9_\-]{12,}")

_BLOCKED_METADATA_HOSTS = frozenset({"metadata.google.internal"})
_LINK_LOCAL_V4 = ipaddress.IPv4Network("169.254.0.0/16")
_LOOPBACK_IPS = frozenset(
    {
        ipaddress.IPv4Address("127.0.0.1"),
        ipaddress.IPv6Address("::1"),
    }
)
_CSV_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def scrub_text(
    text: str,
    *,
    secrets: Collection[str] | None = None,
) -> str:
    """Replace supplied secret values, Bearer tokens, and sk- keys with [REDACTED]."""
    sanitized = text
    if secrets:
        for secret in sorted({item for item in secrets if item}, key=len, reverse=True):
            sanitized = sanitized.replace(secret, REDACTED)
    sanitized = _BEARER_PATTERN.sub(REDACTED, sanitized)
    return _SK_KEY_PATTERN.sub(REDACTED, sanitized)


def _is_sensitive_key(key: Any) -> bool:
    normalized = str(key).lower().replace("-", "_")
    if normalized in _EXEMPT_KEYS:
        return False
    return any(marker in normalized for marker in _SENSITIVE_KEY_MARKERS)


def _scrub_value(
    value: Any,
    *,
    secrets: Collection[str] | None,
) -> Any:
    if isinstance(value, str):
        return scrub_text(value, secrets=secrets)
    if isinstance(value, Mapping):
        return redact_mapping(value, secrets=secrets)
    if isinstance(value, list):
        return [_scrub_value(item, secrets=secrets) for item in value]
    if isinstance(value, tuple):
        return tuple(_scrub_value(item, secrets=secrets) for item in value)
    return value


def redact_mapping(
    fields: Mapping[str, Any],
    *,
    secrets: Collection[str] | None = None,
) -> dict[str, Any]:
    """Return a copy of fields with sensitive keys redacted and nested values scrubbed."""
    sanitized: dict[str, Any] = {}
    for key, value in fields.items():
        if _is_sensitive_key(key):
            sanitized[key] = REDACTED
        else:
            sanitized[key] = _scrub_value(value, secrets=secrets)
    return sanitized


def _parse_normalized_ip(
    host: str,
) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return None
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped is not None:
        return address.ipv4_mapped
    return address


def safe_endpoint_label(url: str) -> str:
    """Return a credential-, query-, and fragment-free scheme://host[:port]/path label."""
    try:
        parsed = urllib.parse.urlsplit(url)
        port = parsed.port
    except ValueError:
        return "<invalid-url>"

    scheme = parsed.scheme.lower()
    hostname = parsed.hostname
    if not scheme or not hostname:
        return "<invalid-url>"

    host_display = f"[{hostname}]" if ":" in hostname else hostname
    port_part = f":{port}" if port is not None else ""
    return f"{scheme}://{host_display}{port_part}{parsed.path}"


def validate_outbound_url(
    url: str,
    *,
    allow_insecure_http: bool = False,
) -> str:
    """Validate an outbound HTTP/HTTPS URL against syntax and SSRF baseline policy.

    Note: This stdlib-only helper validates the URL string only; it performs no DNS
    resolution and does not guarantee DNS-rebinding protection (enforced in T012).
    """
    if not url or any(ch.isspace() or ord(ch) < 0x20 or ord(ch) == 0x7F for ch in url):
        raise ConfigurationError("Malformed outbound URL")

    try:
        parsed = urllib.parse.urlsplit(url)
        _ = parsed.port
    except ValueError as exc:
        raise ConfigurationError("Malformed outbound URL") from exc

    scheme = parsed.scheme.lower()
    if scheme not in {"http", "https"}:
        raise ConfigurationError(f"Unsupported outbound URL scheme: {scheme!r}")

    hostname = parsed.hostname
    if not hostname or not parsed.netloc:
        raise ConfigurationError("Outbound URL must include a host")

    normalized_host = hostname.lower().rstrip(".")
    label = safe_endpoint_label(url)

    if normalized_host in _BLOCKED_METADATA_HOSTS:
        raise PolicyError(f"Blocked metadata endpoint: {label}")

    ip_address = _parse_normalized_ip(normalized_host)
    if isinstance(ip_address, ipaddress.IPv4Address) and ip_address in _LINK_LOCAL_V4:
        raise PolicyError(f"Blocked link-local destination: {label}")

    is_loopback = normalized_host == "localhost" or (
        ip_address is not None and ip_address in _LOOPBACK_IPS
    )
    if scheme == "http" and not is_loopback and not allow_insecure_http:
        raise PolicyError(f"Disallowed non-loopback plain HTTP endpoint: {label}")

    return url


def truncate_output(
    text: str,
    max_chars: int = DEFAULT_MAX_OUTPUT_CHARS,
) -> tuple[str, bool]:
    """Truncate text to at most max_chars characters, returning (result, truncated).

    Rejects booleans and negative limits with ValidationError.
    """
    if isinstance(max_chars, bool) or max_chars < 0:
        raise ValidationError("max_chars must be a non-negative integer")
    if len(text) <= max_chars:
        return text, False
    return text[:max_chars], True


def escape_markdown_cell(value: Any) -> str:
    """Escape pipe characters and CR/LF line breaks for safe Markdown table cells."""
    text = "" if value is None else str(value)
    text = text.replace("\r\n", "<br>").replace("\r", "<br>").replace("\n", "<br>")
    return text.replace("|", r"\|")


def escape_csv_cell(value: Any) -> str:
    """Neutralize leading spreadsheet formula characters in CSV cells."""
    text = "" if value is None else str(value)
    if text.startswith(_CSV_FORMULA_PREFIXES):
        return f"'{text}"
    return text
