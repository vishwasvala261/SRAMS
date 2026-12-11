param(
    [switch]$SkipPythonInstall,
    [switch]$SkipFrontendInstall,
    [switch]$InstallPlaywrightBrowser
)
$ErrorActionPreference = "Stop"
if ($env:OS -ne "Windows_NT") { throw "This setup script supports Windows PowerShell." }
if ($PSVersionTable.PSVersion -lt [version]"5.1") { throw "PowerShell 5.1 or newer is required." }
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path

$pythonCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $pythonCmd) { throw "Install Python 3.11 or newer and add python.exe to PATH." }
$pythonVersion = & $pythonCmd.Source -c "import sys; print('%d.%d' % sys.version_info[:2])"
$versionParts = $pythonVersion.Split(".")
if ([int]$versionParts[0] -lt 3 -or ([int]$versionParts[0] -eq 3 -and [int]$versionParts[1] -lt 11)) {
    throw "Python 3.11 or newer is required."
}
$nodeCmd = Get-Command node -ErrorAction SilentlyContinue
$npmCmd = Get-Command npm -ErrorAction SilentlyContinue
if (-not $nodeCmd -or -not $npmCmd) { throw "Install Node.js 20 or newer (npm is included)." }
$nodeMajor = [int]((& $nodeCmd.Source --version).TrimStart("v").Split(".")[0])
if ($nodeMajor -lt 20) { throw "Node.js 20 or newer is required." }

$driveName = (Get-Item $repoRoot).PSDrive.Name
$drive = Get-PSDrive -Name $driveName
$freeGb = [math]::Round($drive.Free / 1GB, 1)
if ($drive.Free -lt 8GB) { throw "At least 8 GB free space is required; this drive has $freeGb GB." }
Write-Output "Toolchain: Python $pythonVersion, Node $(& $nodeCmd.Source --version), npm $(& $npmCmd.Source --version), free space $freeGb GB."

$javaCmd = Get-Command java -ErrorAction SilentlyContinue
if ($javaCmd) { Write-Output "Java detected; Android builds require JDK 17." }
else { Write-Warning "Java/JDK is not installed. Android and Kotlin builds will be unavailable." }
$sdk = $env:ANDROID_HOME
if (-not $sdk) { $sdk = $env:ANDROID_SDK_ROOT }
if (-not $sdk) { Write-Warning "Android SDK not detected. Install SDK Platform 35 and Build Tools 35.0.0 for APK builds." }

& (Join-Path $PSScriptRoot "configure-environment.ps1")
foreach ($relative in @("backend\storage\gis","backend\storage\osm","backend\storage\privacy","backend\storage\inspections","backend\ai_models")) {
    New-Item -ItemType Directory -Force -Path (Join-Path $repoRoot $relative) | Out-Null
}
$venvPython = Join-Path $repoRoot ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $venvPython)) { & $pythonCmd.Source -m venv (Join-Path $repoRoot ".venv") }
if (-not $SkipPythonInstall) {
    & $venvPython -m pip install --upgrade pip
    if ($LASTEXITCODE -ne 0) { throw "pip upgrade failed." }
    & $venvPython -m pip install -r (Join-Path $repoRoot "backend\requirements.txt")
    if ($LASTEXITCODE -ne 0) { throw "Backend dependency installation failed." }
}

if (-not $SkipFrontendInstall) {
    Push-Location $repoRoot
    try {
        $npmList = & $npmCmd.Source ls --depth=0 2>&1
        if ($LASTEXITCODE -ne 0) {
            & $npmCmd.Source ci
            if ($LASTEXITCODE -ne 0) { throw "npm ci failed." }
        }
        & $npmCmd.Source run build
        if ($LASTEXITCODE -ne 0) { throw "Frontend production build failed." }
        if ($InstallPlaywrightBrowser) {
            & $npmCmd.Source exec playwright install chromium
            if ($LASTEXITCODE -ne 0) { throw "Playwright Chromium installation failed." }
        }
    } finally { Pop-Location }
}

& (Join-Path $PSScriptRoot "verify-installation.ps1")
if ($LASTEXITCODE -ne 0) { throw "Safe installation verification failed." }
Write-Output "Setup completed. Edit the root .env, then run scripts/start.ps1. Setup does not run migrations or import road data."
