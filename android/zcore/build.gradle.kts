// Shared core for all ZPort APKs: JNI bindings to the native engines, the common
// zport-report/v1 schema, SARIF export, and the fixture self-test runner.
plugins {
    id("com.android.library")
    id("org.jetbrains.kotlin.android")
}

val engineDir = rootDir.resolve("../engines/evm/libzevm")

android {
    namespace = "research.ziionport.zcore"
    compileSdk = 36
    defaultConfig {
        minSdk = 26
        ndk { abiFilters += listOf("arm64-v8a", "x86_64") }
    }
    sourceSets["main"].jniLibs.srcDir(engineDir.resolve("build/jni"))
    sourceSets["main"].assets.srcDir(rootDir.resolve("../fixtures/evm/selftest"))
    compileOptions { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }
}
kotlin { compilerOptions { jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17) } }

// Native engine is built by its own Makefile with the pinned NDK (no CMake needed).
val buildNative by tasks.registering(Exec::class) {
    workingDir = engineDir
    commandLine("make", "jni", "NDK=${android.sdkDirectory}/ndk/27.3.13750724")
}
tasks.named("preBuild") { dependsOn(buildNative) }
