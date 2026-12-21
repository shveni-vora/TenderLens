$ErrorActionPreference = 'Stop'
$repository = Split-Path -Parent $PSScriptRoot

Push-Location -LiteralPath $repository
try {
    & .\backend\.venv\Scripts\python.exe -m pytest
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    npm.cmd --prefix frontend test
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    npm.cmd --prefix frontend run build
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
finally {
    Pop-Location
}
