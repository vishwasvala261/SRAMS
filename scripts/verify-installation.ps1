param(
    [switch]$CheckDatabase,
    [switch]$RequireModel
)
$ErrorActionPreference = "Stop"
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$pythonExe = Join-Path $repoRoot ".venv\Scripts\python.exe"
$problems = [System.Collections.Generic.List[string]]::new()

if (-not (Test-Path -LiteralPath $pythonExe -PathType Leaf)) { $problems.Add("Project Python environment is missing; run scripts/setup.ps1.") }
if (-not (Get-Command node -ErrorAction SilentlyContinue)) { $problems.Add("Node.js is missing.") }
if (-not (Get-Command npm -ErrorAction SilentlyContinue)) { $problems.Add("npm is missing.") }
if (-not (Test-Path -LiteralPath (Join-Path $repoRoot "node_modules\vite\bin\vite.js"))) { $problems.Add("Frontend dependencies are missing; run scripts/setup.ps1.") }
if (-not (Test-Path -LiteralPath (Join-Path $repoRoot ".env"))) { $problems.Add("Root .env is missing; run scripts/configure-environment.ps1 and fill required values.") }

$sdk = $env:ANDROID_HOME
if (-not $sdk) { $sdk = $env:ANDROID_SDK_ROOT }
if (-not $sdk) {
    Write-Warning "Android SDK is not configured. Web/backend setup remains available; Android APK build is unavailable."
} elseif (-not (Test-Path -LiteralPath (Join-Path $sdk "platforms\android-35"))) {
    Write-Warning "Android SDK Platform 35 is missing."
}

if (Test-Path -LiteralPath $pythonExe -PathType Leaf) {
    Push-Location (Join-Path $repoRoot "backend")
    try {
        $probe = @'
import json
from pathlib import Path
from app.config import Config
c = Config.from_env()
print(json.dumps({"database_configured": c.database_url is not None,
                  "ai_enabled": c.ai_damage_enabled,
                  "model_present": Path(c.ai_damage_model_path).is_file()}))
'@
        $stateText = & $pythonExe -c $probe
        if ($LASTEXITCODE -ne 0) { $problems.Add("Backend configuration could not be loaded.") }
        else {
            $state = $stateText | ConvertFrom-Json
            if ($RequireModel -and $state.ai_enabled -and -not $state.model_present) { $problems.Add("AI is enabled but no authorized model file is present.") }
            elseif ($state.ai_enabled -and -not $state.model_present) { Write-Warning "No AI model file is present; AI inference will report unavailable." }
            if ($CheckDatabase) {
                if (-not $state.database_configured) { $problems.Add("Database is not configured. Fill DATABASE_URL or DB_* and DB_SSL_CA for MySQL.") }
                else {
                    $dbProbe = @'
import sys
from sqlalchemy import create_engine, text
from app.config import Config
c = Config.from_env()
try:
    engine = create_engine(c.database_url, connect_args=c.database_connect_args, pool_pre_ping=True)
    with engine.connect() as connection:
        connection.execute(text("SELECT 1")).scalar_one()
    print("DATABASE_CONNECTION_OK")
except Exception:
    print("Database connection failed. Check DB settings and TLS certificate; values are not displayed.", file=sys.stderr)
    raise SystemExit(5)
'@
                    $env:SRAMS_AUTO_SCHEMA_BOOTSTRAP = "0"
                    $env:DB_MIGRATION_ENABLED = "false"
                    & $pythonExe -c $dbProbe | Out-Null
                    if ($LASTEXITCODE -ne 0) { $problems.Add("Read-only database SELECT 1 failed.") }
                    else { Write-Output "Read-only database check passed." }
                }
            }
        }
    } finally { Pop-Location }
}

if ($problems.Count -gt 0) {
    $problems | ForEach-Object { Write-Error $_ }
    exit 1
}
Write-Output "Installation checks passed."
