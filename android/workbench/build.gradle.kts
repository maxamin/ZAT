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

// Rust audit module (ZPORT-009): zaudit JNI libs (Rust staticlib + C shim, built by its Makefile with -j1)
// and the pinned RustSec advisory-db snapshot (crates/ only, no .git) zipped into assets/rustsec/.
val zauditDir = rootDir.resolve("../engines/rust/zaudit")
val buildZaudit by tasks.registering(Exec::class) {
    workingDir = zauditDir
    commandLine("make", "jni", "NDK=${android.sdkDirectory}/ndk/27.3.13750724")
}
val advisoryDb = rootDir.resolve("../third_party/advisory-db")
val rustsecAssets = layout.buildDirectory.dir("generated/rustsec-assets")
val zipAdvisoryDb by tasks.registering(Zip::class) {
    doFirst { require(advisoryDb.resolve("crates").isDirectory) { "missing $advisoryDb — run scripts/fetch-third-party.sh" } }
    from(advisoryDb) { include("crates/**", "rust/**", "LICENSE.txt", "README.md") }
    archiveFileName.set("advisory-db.zip")
    destinationDirectory.set(rustsecAssets.map { it.dir("rustsec") })
    isPreserveFileTimestamps = false; isReproducibleFileOrder = true
}
val writeSnapshot by tasks.registering {
    val out = rustsecAssets.map { it.file("rustsec/SNAPSHOT") }
    outputs.file(out)
    doLast {
        val head = providers.exec { commandLine("git", "-C", advisoryDb.absolutePath, "rev-parse", "HEAD") }.standardOutput.asText.get().trim()
        out.get().asFile.apply { parentFile.mkdirs(); writeText(head + "\n") }
    }
}
android.sourceSets["main"].assets.srcDir(rustsecAssets)
android.sourceSets["main"].jniLibs.srcDir(zauditDir.resolve("build/jni"))
tasks.named("preBuild") { dependsOn(buildZaudit, zipAdvisoryDb, writeSnapshot) }
