$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent $PSScriptRoot
Set-Location $RootDir

if (-not (Test-Path "api\.venv\Scripts\python.exe")) {
    throw "api\.venv not found. Run .\scripts\setup.ps1 first."
}

# 1. Fail loudly if MySQL is unreachable before launching servers.
Write-Host "Checking MySQL database connectivity..."
$DbCheck = & "$RootDir\api\.venv\Scripts\python.exe" -c "import sys; sys.path.insert(0, 'api'); from sqlalchemy import text; from app.core.database import get_engine; c = get_engine().connect(); c.execute(text('SELECT 1')); c.close(); print('DB_OK')"
if ($LASTEXITCODE -ne 0 -or ($DbCheck -notmatch "DB_OK")) {
    throw "MySQL is unreachable. Start the MySQL service and verify .env credentials before running scripts\dev.ps1."
}
Write-Host "MySQL reachable."

# 2. Start API (also serves local media at MEDIA_BASE_URL when MEDIA_STORAGE_DRIVER=local).
Write-Host "Starting API + local media server on http://127.0.0.1:8000 ..."
$ApiProc = Start-Process -FilePath "$RootDir\api\.venv\Scripts\uvicorn.exe" `
    -ArgumentList "app.main:app --reload --host 127.0.0.1 --port 8000" `
    -WorkingDirectory "$RootDir\api" `
    -PassThru -NoNewWindow

# 3. Wait for API healthcheck before starting Web.
$Healthy = $false
for ($i = 0; $i -lt 25; $i++) {
    try {
        $resp = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/health" -TimeoutSec 2
        if ($resp.status -eq "ok") {
            $Healthy = $true
            break
        }
    } catch {
        Start-Sleep -Milliseconds 500
    }
}
if (-not $Healthy) {
    if (-not $ApiProc.HasExited) { Stop-Process -Id $ApiProc.Id -Force -ErrorAction SilentlyContinue }
    throw "API health check failed at http://127.0.0.1:8000/api/v1/health. Check API logs and .env."
}
Write-Host "API healthy (database + local media server ready)."

# 4. Start Web dev server.
Write-Host "Starting Web on http://localhost:3000 ..."
$WebProc = Start-Process -FilePath "npm.cmd" `
    -ArgumentList "run dev" `
    -WorkingDirectory "$RootDir\web" `
    -PassThru -NoNewWindow

try {
    Wait-Process -Id $ApiProc.Id, $WebProc.Id
} finally {
    if (-not $ApiProc.HasExited) { Stop-Process -Id $ApiProc.Id -Force -ErrorAction SilentlyContinue }
    if (-not $WebProc.HasExited) { Stop-Process -Id $WebProc.Id -Force -ErrorAction SilentlyContinue }
}
