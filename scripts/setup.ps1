param([switch]$SkipLanguageModel)
$ErrorActionPreference = 'Stop'
Push-Location (Split-Path $PSScriptRoot)
try {
    foreach ($tool in @('uv', 'node', 'npm.cmd', 'docker')) { Get-Command $tool | Out-Null }
    $major = & node -p 'process.versions.node.split(".")[0]'
    if ($major -ne '24') { throw 'Install Node.js 24 before setup.' }
    $ocr = $env:TESSERACT_CMD
    if (!$ocr) { $ocr = (Get-Command tesseract -ErrorAction SilentlyContinue).Source }
    if (!$ocr) { $ocr = Join-Path $env:ProgramFiles 'Tesseract-OCR/tesseract.exe' }
    if (!(Test-Path -LiteralPath $ocr)) { throw 'Install Tesseract with English data or set TESSERACT_CMD.' }
    if ('eng' -notin (& $ocr --list-langs)) { throw 'Install the Tesseract English language data.' }
    if (!(Test-Path .venv/Scripts/python.exe)) {
        uv venv --python 3.13 .venv
        if ($LASTEXITCODE) { throw 'Python environment creation failed.' }
    }
    & .venv/Scripts/python.exe -c "import sys; assert sys.version_info[:2] == (3, 13), 'InFrame needs Python 3.13'"
    if ($LASTEXITCODE) { throw 'Check the project Python environment.' }
    uv pip sync requirements-windows.txt --python .venv/Scripts/python.exe
    if ($LASTEXITCODE) { throw 'Python dependency setup failed.' }
    & .venv/Scripts/python.exe -m backend.download
    if ($LASTEXITCODE) { throw 'Model download failed. Rerun setup to resume.' }
    docker compose pull db
    if ($LASTEXITCODE) { throw 'Database image download failed.' }
    if (!$SkipLanguageModel) {
        $env:OLLAMA_HOST = '127.0.0.1:11434'
        ollama pull qwen2.5:3b
        if ($LASTEXITCODE) { throw 'Start local Ollama and rerun setup, or use -SkipLanguageModel.' }
    }
    Push-Location frontend
    try {
        npm.cmd ci --no-audit --no-fund
        if ($LASTEXITCODE) { throw 'Frontend dependency setup failed.' }
        $env:NEXT_TELEMETRY_DISABLED = '1'
        $env:NEXT_PUBLIC_API_URL = 'http://127.0.0.1:8000'
        npm.cmd run build
        if ($LASTEXITCODE) { throw 'Frontend build failed.' }
    } finally { Pop-Location }
} finally { Pop-Location }
