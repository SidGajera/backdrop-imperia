$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent $PSScriptRoot
Set-Location $RootDir

if (-not (Test-Path ".env")) {
    Write-Host "Creating .env from .env.example..."
    Copy-Item ".env.example" ".env"
    Write-Host "Please review .env and confirm MYSQL_PASSWORD matches your local MySQL user."
}

$MediaLine = Select-String -Path ".env" -Pattern "^MEDIA_LOCAL_ROOT=(.*)$" | Select-Object -First 1
$MediaRoot = if ($MediaLine) { $MediaLine.Matches.Groups[1].Value.Trim() } else { "..\media-storage" }
if (-not (Test-Path $MediaRoot)) {
    New-Item -ItemType Directory -Path $MediaRoot -Force | Out-Null
}

Write-Host "Setting up Python virtual environment in api\.venv..."
if (Get-Command uv -ErrorAction SilentlyContinue) {
    uv venv api\.venv
    uv pip install --python api\.venv\Scripts\python.exe -e "api[dev]"
} else {
    python -m venv api\.venv
    api\.venv\Scripts\python.exe -m pip install --upgrade pip
    api\.venv\Scripts\pip.exe install -r api\requirements-dev.txt
    api\.venv\Scripts\pip.exe install --no-deps -e api
}

Write-Host "Installing frontend dependencies in web\..."
Push-Location web
try {
    npm install
} finally {
    Pop-Location
}

Write-Host "Applying Alembic migrations..."
Push-Location api
try {
    .venv\Scripts\alembic.exe upgrade head
    Write-Host "Running idempotent seed script..."
    .venv\Scripts\python.exe scripts\seed.py
} finally {
    Pop-Location
}

Write-Host "Setup complete. Start both servers with .\scripts\dev.ps1"
