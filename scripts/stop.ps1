$ErrorActionPreference = "Stop"
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$pidFile = Join-Path $repoRoot ".runtime\processes.json"
if (-not (Test-Path -LiteralPath $pidFile)) { Write-Output "No SRAMS launcher state found."; exit 0 }
$entries = Get-Content -Raw -LiteralPath $pidFile | ConvertFrom-Json
foreach ($entry in @($entries)) {
    $proc = Get-CimInstance Win32_Process -Filter "ProcessId = $($entry.Id)" -ErrorAction SilentlyContinue
    if (-not $proc) { continue }
    if (-not $proc.CommandLine -or $proc.CommandLine.IndexOf($repoRoot,[StringComparison]::OrdinalIgnoreCase) -lt 0) {
        Write-Warning "Skipped PID $($entry.Id) because it no longer matches this SRAMS project."
        continue
    }
    try {
        $actual = Get-Process -Id $entry.Id -ErrorAction Stop
        $started = $actual.StartTime.ToUniversalTime().ToString("o")
        if ($started -ne $entry.StartTimeUtc) {
            Write-Warning "Skipped PID $($entry.Id) because its start time changed."
            continue
        }
        Stop-Process -Id $entry.Id -ErrorAction Stop
        Write-Output "Stopped SRAMS $($entry.Kind) PID $($entry.Id)."
    } catch { Write-Warning "Could not stop recorded SRAMS PID $($entry.Id)." }
}
@() | ConvertTo-Json | Set-Content -LiteralPath $pidFile -Encoding UTF8
