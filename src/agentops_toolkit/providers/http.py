"""Minimal stdlib JSON HTTP transport with URL validation and timeouts."""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from typing import Any

from agentops_toolkit.core.errors import ConfigurationError, ProviderError

HttpTransport = Callable[[str, dict[str, Any], dict[str, str], float], dict[str, Any]]


def validate_http_url(url: str) -> str:
    """Validate that a target endpoint uses http or https and has a host."""
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ConfigurationError(f"Unsupported or invalid HTTP URL: {url!r}")
    return url


def post_json(
    url: str,
    payload: dict[str, Any],
    headers: dict[str, str],
    timeout_seconds: float,
) -> dict[str, Any]:
    """Send an HTTP POST request with a JSON body and return the decoded JSON object."""
    validated_url = validate_http_url(url)
    if timeout_seconds <= 0:
        raise ConfigurationError("timeout_seconds must be positive")

    encoded = json.dumps(payload).encode("utf-8")
    merged_headers = {"Content-Type": "application/json", "Accept": "application/json", **headers}
    request = urllib.request.Request(
        validated_url,
        data=encoded,
        headers=merged_headers,
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
            raw_body = response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        raise ProviderError(f"HTTP {exc.code} from {parsed_endpoint_label(validated_url)}") from exc
    except urllib.error.URLError as exc:
        raise ProviderError(
            f"Request failed for {parsed_endpoint_label(validated_url)}: {exc.reason}"
        ) from exc
    except TimeoutError as exc:
        raise ProviderError(
            f"Request timed out for {parsed_endpoint_label(validated_url)}"
        ) from exc

    try:
        decoded: Any = json.loads(raw_body)
    except json.JSONDecodeError as exc:
        raise ProviderError(
            f"Invalid JSON response from {parsed_endpoint_label(validated_url)}"
        ) from exc

    if not isinstance(decoded, dict):
        raise ProviderError(
            f"Expected JSON object response from {parsed_endpoint_label(validated_url)}"
        )
    return decoded


def parsed_endpoint_label(url: str) -> str:
    """Return a safe host+path label for error messages without query strings."""
    parsed = urllib.parse.urlparse(url)
    return f"{parsed.scheme}://{parsed.netloc}{parsed.path}"
