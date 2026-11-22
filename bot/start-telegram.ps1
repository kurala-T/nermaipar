$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
if (-not (Test-Path "$root\.env")) {
    Write-Host "Copy .env.example to .env and add your tokens first."
    exit 1
}
Set-Location $root
& "D:\NermaiPar\venv\Scripts\python.exe" -u bot/run.py telegram