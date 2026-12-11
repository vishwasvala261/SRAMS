$ErrorActionPreference = "Stop"

$kotlinc = Get-Command kotlinc -ErrorAction SilentlyContinue
$wrapperPath = Join-Path $PSScriptRoot '..\kotlin\gradlew.bat'
$gradleCmd = Get-Command gradle -ErrorAction SilentlyContinue
$gradlePath = if (Test-Path $wrapperPath) { $wrapperPath } elseif ($gradleCmd) { $gradleCmd.Source } else { $null }

if (-not $gradlePath) {
    $cachedGradle = Get-ChildItem "$env:USERPROFILE\.gradle\wrapper\dists" -Recurse -Filter "gradle.bat" -ErrorAction SilentlyContinue |
        Sort-Object FullName -Descending |
        Select-Object -First 1
    if ($cachedGradle) {
        $gradlePath = $cachedGradle.FullName
    }
}

if (-not $env:JAVA_HOME) {
    $javaCmd = Get-Command java -ErrorAction SilentlyContinue
    if ($javaCmd) {
        $javaBin = Split-Path -Parent $javaCmd.Source
        $env:JAVA_HOME = Split-Path -Parent $javaBin
    }
}

$sdk = $env:ANDROID_HOME
if (-not $sdk) { $sdk = $env:ANDROID_SDK_ROOT }

Write-Output "JAVA_HOME: $($env:JAVA_HOME)"
Write-Output "Kotlin Compiler (kotlinc): $(if ($kotlinc) { $kotlinc.Source } else { 'bundled via Gradle Kotlin plugin' })"
Write-Output "Gradle: $(if ($gradlePath) { $gradlePath } else { 'NOT_INSTALLED' })"
Write-Output "Android SDK: $(if ($sdk) { $sdk } else { 'NOT_CONFIGURED (JVM SDK unit tests only)' })"

if ($gradlePath) {
    Push-Location "$PSScriptRoot\..\kotlin"
    try {
        $gradleArgs = @(
            "test",
            "--no-daemon",
            "-Dkotlin.compiler.execution.strategy=in-process"
        )
        & $gradlePath @gradleArgs
        exit $LASTEXITCODE
    } finally {
        Pop-Location
    }
} else {
    Write-Output "BLOCKED_TOOLCHAIN: Gradle is not installed on this workstation; Kotlin compile could not run locally."
    exit 2
}
