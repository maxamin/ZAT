plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}
android {
    namespace = "research.ziionport.workbench"
    compileSdk = 36
    defaultConfig {
        applicationId = "research.ziionport.workbench"
        minSdk = 26
        targetSdk = 36
        versionCode = 1
        versionName = "0.1.0"
        ndk { abiFilters += listOf("arm64-v8a", "x86_64") }
    }
    buildTypes {
        release {
            isMinifyEnabled = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
            // Research builds are signed with the local debug key; see docs/BUILD-AND-TEST.md.
            signingConfig = signingConfigs.getByName("debug")
        }
    }
    packaging { jniLibs { useLegacyPackaging = false } }
    compileOptions { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }
}
kotlin { compilerOptions { jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17) } }
dependencies { implementation(project(":zcore")) }

// Solidity module assets: runner + AST rules from engines/solidity, soljson from scripts/fetch-soljson.sh (sha256-pinned).
val solcAssets = layout.buildDirectory.dir("generated/solc-assets")
val copySolc by tasks.registering(Copy::class) {
    val soljson = rootDir.resolve("../.tools/soljson/soljson-v0.8.28+commit.7893614a.js")
    doFirst { require(soljson.exists()) { "missing $soljson — run scripts/fetch-soljson.sh" } }
    from(rootDir.resolve("../engines/solidity/webview/runner.html"))
    from(rootDir.resolve("../engines/solidity/webview/worker.js"))
    from(rootDir.resolve("../engines/solidity/ast-rules/ast_rules.js"))
    from(soljson) { rename { "soljson.js" } }
    into(solcAssets.map { it.dir("solc") })
}
android.sourceSets["main"].assets.srcDir(solcAssets)
tasks.named("preBuild") { dependsOn(copySolc) }
