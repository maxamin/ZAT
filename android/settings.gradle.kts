pluginManagement {
    repositories { google(); mavenCentral(); gradlePluginPortal() }
}
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories { google(); mavenCentral() }
}
rootProject.name = "ziion-android-toolkit"
include(":zcore", ":evm-toolkit", ":workbench")
project(":evm-toolkit").projectDir = file("standalone/evm-toolkit")
