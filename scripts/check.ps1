$ErrorActionPreference = "Stop"

ruff check .
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

ruff format --check .
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

mypy
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

pytest
exit $LASTEXITCODE
