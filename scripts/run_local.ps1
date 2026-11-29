# PaperTrail: run the whole demo on a Windows laptop with one command.
#
#   powershell -ExecutionPolicy Bypass -File scripts\run_local.ps1          # start (first run sets up)
#   powershell -ExecutionPolicy Bypass -File scripts\run_local.ps1 -Reset   # fresh data, then start
#
# Needs: Python 3.11 or 3.12 (the "py" launcher), Node 20+. No Docker: uses SQLite.
# Opens three windows (witness :8100, API :8000, UI :5173) and the browser.
param([switch]$Reset)
$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
$venv = Join-Path $root ".venv"
$py = Join-Path $venv "Scripts\python.exe"

Write-Host "PaperTrail: setting up in $root"
if (-not (Test-Path $py)) {
  $installed = (py -0p | Out-String)
  if ($installed -match "3\.11") { $ver = "-3.11" }
  elseif ($installed -match "3\.12") { $ver = "-3.12" }
  else { throw "Install Python 3.11 or 3.12 from python.org (tick 'py launcher'), then run this again." }
  py $ver -m venv $venv
}
& $py -m pip install -q --upgrade pip
& $py -m pip install -q -e "$root\backend[dev]"
# LeakRadar reads photos with Tesseract OCR (text and PDF leaks work without it)
if (-not (Get-Command tesseract -ErrorAction SilentlyContinue) -and -not (Test-Path "C:\Program Files\Tesseract-OCR\tesseract.exe")) {
  Write-Host "Note: Tesseract OCR not found. Photo leaks need it: winget install UB-Mannheim.TesseractOCR (tick Hindi under additional languages for Hindi photos)" -ForegroundColor Yellow
} elseif (Test-Path "C:\Program Files\Tesseract-OCR") { $env:PATH = "C:\Program Files\Tesseract-OCR;$env:PATH" }

if (-not (Test-Path "$root\.env")) { Copy-Item "$root\.env.example" "$root\.env" }
$db = (Join-Path $root "backend\dev.db") -replace '\\', '/'
$env:DATABASE_URL = "sqlite:///$db"
# write it into .env too, so commands run from another terminal (scripts\scan.py,
# python -m app.cli ...) use the same database as the running API
$envText = Get-Content "$root\.env" -Raw
if ($envText -match "(?m)^DATABASE_URL=.*$") { $envText = $envText -replace "(?m)^DATABASE_URL=.*$", "DATABASE_URL=sqlite:///$db" }
else { $envText = "DATABASE_URL=sqlite:///$db`r`n" + $envText }
# the demo's exposure cap moved from 20% to 35% (four translators share every block)
$envText = $envText -replace "(?m)^EXPOSURE_CAP_PCT=20[ \t]*(?=\r?$)", "EXPOSURE_CAP_PCT=35"
Set-Content "$root\.env" $envText -NoNewline
$env:WITNESS_DB = Join-Path $root "witness\data\witness.db"
$env:WITNESS_URL = "http://localhost:8100"

# stop servers left from an earlier run: they hold dev.db open and block a reset
foreach ($port in 8000, 8100, 5173) {
  Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue |
    ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }
}
Start-Sleep -Seconds 1

Push-Location "$root\backend"
& $py -m app.cli keys --write
if ($Reset -or -not (Test-Path $db)) {
  Write-Host "Fresh data: database, witness and demo clock"
  if (Test-Path $db) { Remove-Item $db }
  if (Test-Path $env:WITNESS_DB) { Remove-Item $env:WITNESS_DB }
  & (Join-Path $venv "Scripts\alembic.exe") upgrade head
  & $py -m app.cli seed
} else {
  & (Join-Path $venv "Scripts\alembic.exe") upgrade head  # keep an existing database up to date after a pull
}
Write-Host ""
& $py -m app.cli models --check   # which matching and OCR engines are in use
Write-Host "(Better matching: pip install -e `"backend[forensics]`" then python -m app.cli models --download)"
Pop-Location

Push-Location "$root\frontend"
npm install --no-audit --no-fund  # quick when nothing changed; picks up new packages after a pull
Pop-Location

$uv = Join-Path $venv "Scripts\uvicorn.exe"
Start-Process -FilePath $uv -ArgumentList "app:app --port 8100" -WorkingDirectory "$root\witness" -WindowStyle Minimized
Start-Sleep -Seconds 2
Start-Process -FilePath $uv -ArgumentList "app.main:app --port 8000" -WorkingDirectory "$root\backend"
Start-Process -FilePath "cmd.exe" -ArgumentList "/c npm run dev" -WorkingDirectory "$root\frontend"
Start-Sleep -Seconds 6
Start-Process "http://localhost:5173"
Write-Host ""
$lan = (Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue | Where-Object { $_.IPAddress -match '^(192\.168|10\.|172\.(1[6-9]|2\d|3[01]))' -and $_.PrefixOrigin -ne 'WellKnown' } | Select-Object -First 1).IPAddress
Write-Host "UI   http://localhost:5173"
if ($lan) { Write-Host "Phone (same Wi-Fi): http://${lan}:5173   (the scanner camera needs the HTTPS tunnel: scripts\tunnel.ps1)" }
Write-Host "API  http://localhost:8000/docs"
Write-Host "Live scan from the command line:  .venv\Scripts\python scripts\scan.py E-4471 --as O-02 --at C212"
