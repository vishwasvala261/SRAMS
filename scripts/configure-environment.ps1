param([switch]$OpenEditor)
$ErrorActionPreference = "Stop"
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$template = Join-Path $repoRoot ".env.example"
$target = Join-Path $repoRoot ".env"
if (-not (Test-Path -LiteralPath $template -PathType Leaf)) { throw "Missing root .env.example." }
if (-not (Test-Path -LiteralPath $target -PathType Leaf)) {
    Copy-Item -LiteralPath $template -Destination $target
    Write-Output "Created local .env from the safe template."
} else {
    Write-Output "Kept the existing local .env unchanged."
}
if ($OpenEditor) { Start-Process notepad.exe -ArgumentList @($target) }
