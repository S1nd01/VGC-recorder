plugins { id("com.android.application"); id("org.jetbrains.kotlin.android") }
android {
    namespace = "io.github.vgcbattle"
    compileSdk = 35
    defaultConfig {
        applicationId = "io.github.vgcbattle"
        minSdk = 29
        targetSdk = 35
        versionCode = 20
        versionName = "2.0.0-alpha8.1"
    }
    compileOptions { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }
    kotlinOptions { jvmTarget = "17" }
}

dependencies {
    implementation("com.google.mlkit:text-recognition:16.0.1")
    implementation("androidx.work:work-runtime:2.9.1")
    testImplementation("junit:junit:4.13.2")
}

android.sourceSets.getByName("main").assets.srcDir(rootProject.file("damage-engine/dist"))
val checkDamageBundle by tasks.registering {
    doLast { check(rootProject.file("damage-engine/dist/champions.js").isFile) {
        "Run npm install and npm run build in damage-engine before Android build"
    } }
}
tasks.named("preBuild").configure { dependsOn(checkDamageBundle) }
