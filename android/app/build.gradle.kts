import java.io.File
import java.util.Properties

plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.android)
    alias(libs.plugins.kotlin.compose)
    alias(libs.plugins.kotlin.serialization)
    alias(libs.plugins.roborazzi)
}

android {
    namespace = "com.processorfreedom.pffireworks"
    compileSdk = 36

    defaultConfig {
        applicationId = "com.processorfreedom.pffireworks"
        minSdk = 26 // Android 8: every Google TV / Android TV box sold today
        targetSdk = 36 // Google Play requires the latest Android for new apps
        versionCode = 3
        versionName = "1.2.0"

        // Phone pairing relay (Supabase Realtime broadcast) and the phone web app's address.
        // The publishable key is meant to ship in client apps; it grants no table access by itself.
        buildConfigField("String", "RELAY_URL", "\"${providers.gradleProperty("pf.relayUrl").get()}\"")
        buildConfigField("String", "RELAY_KEY", "\"${providers.gradleProperty("pf.relayKey").get()}\"")
        buildConfigField("String", "PHONE_APP_URL", "\"${providers.gradleProperty("pf.phoneAppUrl").get()}\"")
        // Merchant activation (pf-activate) and the 5-minute check-in (pf_device_ping) run on the same Supabase project as the relay.
        // The shared product catalogue the TV downloads itself, so scans work with no drive.
        buildConfigField("String", "CATALOG_URL", "\"${providers.gradleProperty("pf.relayUrl").get().trimEnd('/')}/storage/v1/object/public/pf-catalog/catalog.json\"")
    }

    // Upload key for Google Play, kept OUTSIDE the repository: pass -Ppf.signing=/path/to/pf-upload.properties
    // (storeFile, storePassword, keyAlias, keyPassword). Without it the release build is unsigned.
    val signing = providers.gradleProperty("pf.signing").orNull?.let { path ->
        Properties().apply { File(path).inputStream().use(::load) }
    }
    signingConfigs {
        if (signing != null) create("upload") {
            storeFile = file(signing.getProperty("storeFile"))
            storePassword = signing.getProperty("storePassword")
            keyAlias = signing.getProperty("keyAlias")
            keyPassword = signing.getProperty("keyPassword")
        }
    }

    buildTypes {
        release {
            if (signing != null) signingConfig = signingConfigs.getByName("upload")
            isMinifyEnabled = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
    buildFeatures { compose = true; buildConfig = true }
    testOptions {
        unitTests {
            isIncludeAndroidResources = true
            all {
                // Shared barcode vectors live at the repo root so the drive builder and the app test the same rules.
                it.systemProperty("pf.specDir", rootProject.file("../spec").absolutePath)
                System.getProperty("pf.liveRelay")?.let { v -> it.systemProperty("pf.liveRelay", v) }
                // Optional Maven mirror for Robolectric's Android jars (-ProbolectricRepo=https://...).
                (project.findProperty("robolectricRepo") as String?)?.let { url ->
                    it.systemProperty("robolectric.dependency.repo.url", url)
                }
            }
        }
    }
}

dependencies {
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.activity.compose)
    implementation(libs.androidx.lifecycle.viewmodel.compose)
    implementation(libs.androidx.lifecycle.runtime.compose)
    implementation(libs.androidx.documentfile)
    implementation(platform(libs.compose.bom))
    implementation(libs.compose.ui)
    implementation(libs.compose.foundation)
    implementation(libs.compose.material3)
    implementation(libs.compose.ui.tooling.preview)
    implementation(libs.media3.exoplayer)
    implementation(libs.media3.ui)
    implementation(libs.kotlinx.serialization.json)
    implementation(libs.zxing.core)
    implementation(libs.okhttp)

    testImplementation(libs.junit)
    testImplementation(libs.robolectric)
    testImplementation(platform(libs.compose.bom))
    testImplementation(libs.compose.ui.test.junit4)
    testImplementation(libs.roborazzi)
    testImplementation(libs.roborazzi.compose)
    testImplementation(libs.roborazzi.junit.rule)
    testImplementation("androidx.test:core:1.6.1")
    debugImplementation(libs.compose.ui.test.manifest)
}
