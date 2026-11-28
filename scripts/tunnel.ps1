# Open the running demo to a phone over HTTPS (camera and GPS need HTTPS).
#
#   powershell -ExecutionPolicy Bypass -File scripts\tunnel.ps1
#
# Start the demo first (scripts\run_local.ps1). This prints an https://....trycloudflare.com
# address: open it on the phone, log in as an Official (O-01) or Controller, go to /scan.
# Free quick tunnel, no account needed. Stop it with Ctrl+C.
$ErrorActionPreference = "Stop"
$cf = Get-Command cloudflared -ErrorAction SilentlyContinue
if (-not $cf) {
  Write-Host "cloudflared not found; installing with winget..."
  winget install --id Cloudflare.cloudflared -e --accept-source-agreements --accept-package-agreements
  $env:Path = [System.Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [System.Environment]::GetEnvironmentVariable("Path", "User")
}
Write-Host ""
Write-Host "Watch for the line with https://....trycloudflare.com, then open <that address>/scan on the phone."
Write-Host ""
cloudflared tunnel --no-autoupdate --url http://localhost:5173
