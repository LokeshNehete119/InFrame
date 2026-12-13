param([switch]$KeepDatabase)
$ErrorActionPreference = 'Stop'
Push-Location (Split-Path $PSScriptRoot)
try {
    & .venv/Scripts/python.exe scripts/serve.py --stop
    if ($LASTEXITCODE) { throw 'Workspace shutdown is still pending. Database left running.' }
    if (!$KeepDatabase) {
        docker compose stop db
        if ($LASTEXITCODE) { throw 'Could not stop the database container.' }
    }
} finally { Pop-Location }
