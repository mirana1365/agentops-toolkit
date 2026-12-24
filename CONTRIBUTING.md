# Contributing to AgentOps Toolkit

Thank you for contributing!

## Development Setup

```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .\.venv\Scripts\Activate.ps1

pip install -e ".[api,dev]"
```

With `uv`:

```bash
uv venv
uv pip install -e ".[api,dev]"
```

## Quality Checks

Run these before opening a pull request:

```bash
ruff check .
ruff format --check .
mypy
pytest
```

On Windows PowerShell you can run `./scripts/check.ps1`; on POSIX shells run `./scripts/check.sh`.

## Pull Request Guidelines

- Keep changes focused and small.
- Add or update unit/integration tests for any behavior change.
- Follow the repository's strict typing and Ruff conventions.
- Do not commit API keys, tokens, `.env` files, or local SQLite databases.
- Update `CHANGELOG.md` and `docs/` when changing public interfaces or workflows.
