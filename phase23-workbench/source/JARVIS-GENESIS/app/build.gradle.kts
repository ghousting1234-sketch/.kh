plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

val jarvisCoreUrl = (project.findProperty("jarvisCoreUrl") as String?) ?: "https://core-not-deployed.invalid"

android {
    namespace = "com.jarvis.genesis"
    compileSdk = 34

    buildFeatures { buildConfig = true }
    defaultConfig {
        applicationId = "com.jarvis.genesis"
        buildConfigField("String", "JARVIS_CORE_URL", "\"$jarvisCoreUrl\"")
        minSdk = 23
        targetSdk = 34
        versionCode = 38
        versionName = "3.6.1"
        testInstrumentationRunner = "android.test.InstrumentationTestRunner"
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }
    buildTypes {
        release {
            isMinifyEnabled = false
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
        }
    }
}
