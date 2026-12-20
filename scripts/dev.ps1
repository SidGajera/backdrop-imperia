$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent $PSScriptRoot
Set-Location $RootDir

if (-not (Test-Path "api\.venv\Scripts\uvicorn.exe")) {
    throw "api\.venv not found. Run .\scripts\setup.ps1 first."
}

Write-Host "Starting API on http://127.0.0.1:8000 ..."
$ApiProc = Start-Process -FilePath "$RootDir\api\.venv\Scripts\uvicorn.exe" `
    -ArgumentList "app.main:app --reload --host 127.0.0.1 --port 8000" `
    -WorkingDirectory "$RootDir\api" `
    -PassThru -NoNewWindow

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
