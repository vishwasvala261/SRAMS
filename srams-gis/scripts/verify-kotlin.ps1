$ErrorActionPreference = "Stop"

$kotlinc = Get-Command kotlinc -ErrorAction SilentlyContinue
$gradleCmd = Get-Command gradle -ErrorAction SilentlyContinue
$gradlePath = if ($gradleCmd) { $gradleCmd.Source } else { $null }

if (-not $gradlePath) {
    $cachedGradle = Get-ChildItem "$env:USERPROFILE\.gradle\wrapper\dists" -Recurse -Filter "gradle.bat" -ErrorAction SilentlyContinue |
        Sort-Object FullName -Descending |
        Select-Object -First 1
    if ($cachedGradle) {
        $gradlePath = $cachedGradle.FullName
    }
}

$jdk17 = "C:\Program Files\Microsoft\jdk-17.0.20.101-hotspot"
if (Test-Path "$jdk17\bin\java.exe") {
    $env:JAVA_HOME = $jdk17
    $env:PATH = "$jdk17\bin;$env:PATH"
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
        if ($env:JAVA_HOME) {
            $gradleArgs += "-Dorg.gradle.java.home=$($env:JAVA_HOME)"
            $gradleArgs += "-Porg.gradle.java.installations.auto-detect=false"
            $gradleArgs += "-Porg.gradle.java.installations.paths=$($env:JAVA_HOME)"
        }
        & $gradlePath @gradleArgs
        exit $LASTEXITCODE
    } finally {
        Pop-Location
    }
} else {
    Write-Output "BLOCKED_TOOLCHAIN: Gradle is not installed on this workstation; Kotlin compile could not run locally."
    exit 2
}
