$ErrorActionPreference = 'Stop'
Push-Location (Split-Path $PSScriptRoot)
try {
    if (!(Test-Path frontend/.next/BUILD_ID) -or !(Test-Path .venv/Scripts/python.exe)) { throw 'Run scripts/setup.ps1 first.' }
    docker compose up -d --wait --pull never db
    if ($LASTEXITCODE) { throw 'Start Docker Desktop and complete setup first.' }
    $env:HF_HUB_OFFLINE = '1'
    $env:NEXT_TELEMETRY_DISABLED = '1'
    & .venv/Scripts/python.exe scripts/serve.py
    if ($LASTEXITCODE) { throw 'The local workspace stopped with an error.' }
} finally { Pop-Location }
