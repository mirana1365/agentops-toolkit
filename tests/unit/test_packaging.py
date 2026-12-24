"""Packaging, dependency, and pytest configuration tests for T001."""

from __future__ import annotations

import importlib
import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).parents[2]


def _dep_name(spec: str) -> str:
    return re.split(r"[<>=!~\[\s;]", spec.strip(), maxsplit=1)[0].lower()


def test_core_dependencies_and_urls_declared() -> None:
    data = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    project = data["project"]
    core_deps = {_dep_name(item) for item in project["dependencies"]}
    dev_deps = {_dep_name(item) for item in project["optional-dependencies"]["dev"]}

    assert {"pydantic", "httpx", "typer"}.issubset(core_deps)
    assert "httpx" not in dev_deps
    assert project["urls"]["Repository"] == "https://github.com/mirana1365/agentops-toolkit"


def test_core_runtime_packages_importable() -> None:
    for module_name in ("pydantic", "httpx", "typer"):
        assert importlib.import_module(module_name) is not None


def test_pytest_registers_and_excludes_live_marker() -> None:
    data = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    pytest_cfg = data["tool"]["pytest"]["ini_options"]
    assert "not live" in pytest_cfg["addopts"]
    assert any(marker.startswith("live:") for marker in pytest_cfg["markers"])
    assert (ROOT / "uv.lock").is_file()
