# KARMA Field — Mobile / Android Packaging (Capacitor)

`apps/mobile/capacitor.config.ts` configures the Android wrapper for **KARMA Field** (`ai.karma.field`).

## Required Android Permissions (`AndroidManifest.xml`)
- `android.permission.CAMERA` (nameplate & document capture)
- `android.permission.RECORD_AUDIO` (Indian-language speech capture)
- `android.permission.INTERNET` & `android.permission.ACCESS_NETWORK_STATE` (offline queue sync detection)

> **Verification Note:** Android APK compilation requires Android SDK / Gradle tooling and physical/emulator verification; do not claim native-device verification until executed on a target device.
