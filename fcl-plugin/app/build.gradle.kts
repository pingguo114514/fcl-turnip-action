plugins {
    alias(libs.plugins.android.application)
}

android {
    namespace = "com.mio.plugin.renderer"
    compileSdk = 34

    defaultConfig {
        applicationId = "com.mio.plugin.renderer"
        minSdk = 26
        targetSdk = 34
        versionCode = providers.environmentVariable("FCL_VERSION_CODE").orElse("1").get().toInt()
        versionName = providers.environmentVariable("FCL_VERSION_NAME").orElse("1.0").get()
    }

    buildTypes {
        configureEach {
            // FCL can only list an installed package, so the APK has to be signed; the debug key is
            // enough for a plugin and keeps the build free of secrets.
            signingConfig = signingConfigs.getByName("debug")

            // Every value below is injected by .github/scripts/build_fcl_plugin.sh, so one template
            // produces one APK per driver variant without editing the project.
            val displayName = providers.environmentVariable("FCL_DRIVER_NAME").orElse("Banners Turnip")
            val idSuffix = providers.environmentVariable("FCL_APPLICATION_ID_SUFFIX").orElse("banners")

            // Quoted so AAPT keeps the whole string (names contain spaces and parentheses).
            resValue("string", "app_name", "\"${displayName.get()}\"")
            // Unique per driver, so several plugin APKs can be installed side by side.
            applicationIdSuffix = ".${idSuffix.get()}"

            manifestPlaceholders["driver"] = displayName.get()
            manifestPlaceholders["driverLib"] = "libvulkan_freedreno.so"
            manifestPlaceholders["driverGpu"] = "adreno"
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}
