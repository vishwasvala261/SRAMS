$ErrorActionPreference = "Stop"
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$verifyScript = Join-Path $PSScriptRoot "verify-installation.ps1"
& $verifyScript -CheckDatabase
if ($LASTEXITCODE -ne 0) { throw "Startup preflight failed; see messages above." }

$pythonExe = Join-Path $repoRoot ".venv\Scripts\python.exe"
$nodeCmd = Get-Command node -ErrorAction Stop
$viteScript = Join-Path $repoRoot "node_modules\vite\bin\vite.js"
$runtimeDir = Join-Path $repoRoot ".runtime"
$logDir = Join-Path $runtimeDir "logs"
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$pidFile = Join-Path $runtimeDir "processes.json"
if (Test-Path -LiteralPath $pidFile) {
    $existing = Get-Content -Raw $pidFile | ConvertFrom-Json
    if ($existing.Count -gt 0) { throw "SRAMS launcher state already exists. Run scripts/stop.ps1 before starting again." }
}

foreach ($port in @(5000,5173)) {
    $client = [System.Net.Sockets.TcpClient]::new()
    try { $client.Connect("127.0.0.1",$port); throw "Port $port is already in use." }
    catch [System.Net.Sockets.SocketException] { }
    finally { $client.Dispose() }
}

$env:SRAMS_AUTO_SCHEMA_BOOTSTRAP = "0"
$env:DB_MIGRATION_ENABLED = "false"
$backend = Start-Process -FilePath $pythonExe -ArgumentList @("run.py") -WorkingDirectory (Join-Path $repoRoot "backend") -PassThru -WindowStyle Hidden -RedirectStandardOutput (Join-Path $logDir "backend.log") -RedirectStandardError (Join-Path $logDir "backend-error.log")
$frontend = Start-Process -FilePath $nodeCmd.Source -ArgumentList @($viteScript,"--host","127.0.0.1") -WorkingDirectory $repoRoot -PassThru -WindowStyle Hidden -RedirectStandardOutput (Join-Path $logDir "frontend.log") -RedirectStandardError (Join-Path $logDir "frontend-error.log")
$state = @(
    [pscustomobject]@{Kind="backend";Id=$backend.Id;StartTimeUtc=$backend.StartTime.ToUniversalTime().ToString("o");Root=$repoRoot}
    [pscustomobject]@{Kind="frontend";Id=$frontend.Id;StartTimeUtc=$frontend.StartTime.ToUniversalTime().ToString("o");Root=$repoRoot}
)
$state | ConvertTo-Json | Set-Content -LiteralPath $pidFile -Encoding UTF8

$healthy = $false
for ($i=0; $i -lt 30; $i++) {
    try {
        $api = Invoke-WebRequest -Uri "http://127.0.0.1:5000/api/locations/health" -UseBasicParsing -TimeoutSec 2
        $web = Invoke-WebRequest -Uri "http://127.0.0.1:5173/" -UseBasicParsing -TimeoutSec 2
        if ($api.StatusCode -eq 200 -and $web.StatusCode -eq 200) { $healthy = $true; break }
    } catch { Start-Sleep -Seconds 1 }
}
if (-not $healthy) {
    & (Join-Path $PSScriptRoot "stop.ps1")
    throw "SRAMS health checks failed. Review .runtime/logs without sharing credential-bearing configuration."
}
Write-Output "SRAMS is ready: http://127.0.0.1:5173/"
Write-Output "Flask API: http://127.0.0.1:5000/"
Write-Output "Stop only these SRAMS processes with scripts/stop.ps1."
