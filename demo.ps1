# The competition demonstration on this computer alone: prepared AI replies (not live AI), a fresh
# synthetic database, no keys. Follow docs/demo.md.
#
# Usage, from this folder:
#   .\demo.ps1              build the web app, then start (needs a network the first time)
#   .\demo.ps1 -SkipBuild   start from the last build made by this script (works with no network)
#   -NoBrowser               do not open the browser
param([switch]$SkipBuild, [switch]$NoBrowser)

$ErrorActionPreference = "Stop"
$api = Join-Path $PSScriptRoot "apps\api"
$web = Join-Path $PSScriptRoot "apps\web"
$built = Join-Path $web ".next\shetu-demo"

foreach ($port in 8000, 3000) {
    if (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue) {
        throw "Port $port is already in use. Close the other Shetu windows (or dev.ps1) and run this again."
    }
}

# These are set for this run only and win over apps\api\.env.
$env:SHETU_AI_PROVIDER = "replay"
$env:SHETU_AI_RECORD = "false"
$env:SHETU_REPLAY_STRICT = "true"
$env:SHETU_EMBEDDING_PROVIDER = "none"
$env:SHETU_CONTEXTUAL_RETRIEVAL = "false"
$env:SHETU_DEMO_MODE = "true"
$env:SHETU_DATABASE_URL = "sqlite:///./demo.db"
$env:SHETU_CORS_ORIGINS = '["http://localhost:3000"]'
$env:NEXT_PUBLIC_API_URL = "http://localhost:8000"
$env:NEXT_TELEMETRY_DISABLED = "1"

if ($SkipBuild) {
    if (-not (Test-Path $built)) { throw "No demonstration build yet. Run .\demo.ps1 once with a network." }
} else {
    Push-Location $api
    uv sync
    if ($LASTEXITCODE -ne 0) { Pop-Location; throw "uv sync failed." }
    Pop-Location
    Push-Location $web
    pnpm install
    if ($LASTEXITCODE -ne 0) { Pop-Location; throw "pnpm install failed." }
    pnpm build
    if ($LASTEXITCODE -ne 0) { Pop-Location; throw "The web build failed." }
    Set-Content -Path $built -Value "built for the offline demonstration"
    Pop-Location
}

# A clean start every time: the synthetic data is rebuilt as the API starts.
$db = Join-Path $api "demo.db"
if (Test-Path $db) { Remove-Item $db -Confirm:$false }

$apiWindow = Start-Process powershell -PassThru -ArgumentList "-NoExit", "-Command", "Set-Location '$api'; uv run --no-sync uvicorn shetu_api.main:app --port 8000"
$ready = $false
foreach ($try in 1..60) {
    Start-Sleep -Seconds 1
    try { Invoke-RestMethod "http://127.0.0.1:8000/healthz" -TimeoutSec 2 | Out-Null; $ready = $true; break } catch {}
}
if (-not $ready) { throw "The API did not start. Read the message in its window." }

$webWindow = Start-Process powershell -PassThru -ArgumentList "-NoExit", "-Command", "Set-Location '$web'; pnpm exec next start -p 3000"
Start-Sleep -Seconds 4
if (-not $NoBrowser) { Start-Process "http://localhost:3000" }
Write-Host "Shetu is at http://localhost:3000 with prepared replies. To stop, close the two new windows."
Write-Host "Window process ids: API $($apiWindow.Id), web $($webWindow.Id)."
