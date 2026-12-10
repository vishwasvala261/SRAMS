plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "com.srams.android"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.srams.android"
        minSdk = 24
        targetSdk = 35
        versionCode = 1
        versionName = "0.1.0"

        // Default points Android Emulator to host Flask backend (`10.0.2.2:5000`); override for device LAN testing.
        buildConfigField("String", "SRAMS_API_BASE_URL", "\"http://10.0.2.2:5000\"")
        buildConfigField("String", "SRAMS_TILE_PROVIDER", "\"maptiler\"")
        buildConfigField("String", "SRAMS_MAPTILER_API_KEY", "\"\"")
    }

    buildFeatures {
        buildConfig = true
        viewBinding = true
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    kotlinOptions {
        jvmTarget = "17"
    }

    sourceSets {
        getByName("main") {
            // Reuse the shared cross-platform Kotlin GIS SDK directly without duplicating API/contract code.
            java.srcDir("../../kotlin/src/main/kotlin")
        }
    }
}

dependencies {
    implementation("androidx.core:core-ktx:1.15.0")
    implementation("androidx.appcompat:appcompat:1.7.0")
    implementation("com.google.android.material:material:1.12.0")
    implementation("androidx.activity:activity-ktx:1.9.3")
    implementation("org.maplibre.gl:android-sdk:11.6.1")
    implementation("com.google.android.gms:play-services-location:21.3.0")
}
