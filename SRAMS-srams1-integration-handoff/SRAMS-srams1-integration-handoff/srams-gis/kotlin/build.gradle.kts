plugins {
    kotlin("jvm") version "2.0.21"
}

group = "com.srams.gis"
version = "0.1.0"

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

kotlin {
    jvmToolchain(17)
}

repositories {
    mavenCentral()
    google()
}

dependencies {
    // Foundation uses JDK/Android standard library HTTP + org.json when integrated into Android apps.
    // On pure JVM unit tests, org.json provides lightweight JSON parsing; Android SDK bundles org.json natively.
    implementation("org.json:json:20240303")
    testImplementation(kotlin("test"))
}

tasks.test {
    useJUnitPlatform()
}
