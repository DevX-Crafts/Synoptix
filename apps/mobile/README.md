# Synoptix Mobile

This folder contains **real native integration shells** (Android Kotlin/Jetpack Compose, iOS SwiftUI) for the Synoptix workflow.

## Important status (honest)

- The mobile apps provide document selection, engine endpoint configuration, job/result inspection, and export download from a configured Synoptix engine.
- They **do not** claim offline/on-device extraction. Real extraction runs on a reachable Synoptix engine (local network/desktop-hosted engine) because the OCR/PDF/table/chart pipeline is Python-native.
- Store/release signing is handled by CI/release workflows when credentials are provided; local debug builds are possible with Android Studio/Xcode.

## Android

Open `apps/mobile/android` in Android Studio. The debug build uses the application id `com.devxcrafts.synoptix`.

## iOS

Open `apps/mobile/ios/Synoptix` in Xcode. Bundle id: `com.devxcrafts.synoptix`.
