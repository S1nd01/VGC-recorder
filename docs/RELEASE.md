# 1.0 release candidate
Version: 1.0.0-rc2. Internal debug APK, not a signed stable distribution.

## Scope of the first stable release
Stable recorder scope: user-consented capture, widget/tile, local archive, playback, export and manually reviewed post-match reports. Damage scenarios are conditional on user-supplied sets. OCR and ML/vision features remain experimental; no actual trained tournament model included. No live coaching. The broader competitive AI is not a stable release target until real evaluation exists.

## Release gate
1. Keep the known working 0.9.1 APK and export video/JSON before changing versions. Same signing key is needed for an in-place update. CI debug signing can differ from the PC debug key.
2. Build the candidate using the existing JDK 17/Gradle 8.9/SDK 35 and the damage engine bundle. Verify both GitHub workflows pass for the exact commit. CI exports a debug APK and SHA-256 checksum, not a production-signed package.
3. Install on actual Android device without uninstalling. Test the cases in docs/acceptance.md; use docs/release_acceptance.example.json as a checklist. Record exact commit, APK hash, device, Android version and actual test date. Do not mark untested items true.
4. Save the filled checklist locally (not to Git), for example dataset/annotations/local/release-acceptance.json. From the repository root in PowerShell:
    python scripts/check_release.py --acceptance dataset/annotations/local/release-acceptance.json --commit (git rev-parse HEAD) --apk app/build/outputs/apk/debug/app-debug.apk
   This validates declared acceptance, not independent proof of device testing.
5. For stable 1.0.0, bump version from rc2 to 1.0.0, select a release signing process with the owner, build, re-run acceptance on the final APK, and publish only after approval. No stable tag or public package before then.

## Remaining AI gates
Actual authorized annotated games, OCR/vision metrics on real gold data, same-patch training and independent tournament evaluation, Android model/pack acceptance. Never infer training labels from execution alone. No synthetic results reported as competitive accuracy.


# 2.0.0-rc1
Internal debug candidate, versionCode 24. Scope: recorder and local data manager. The OCR, automatic turn recognition, battle inference and ML accuracy remain experimental; not a stable competitive AI.
1. Verify both CI workflows for exact commit. Back up/export before upgrade; use same debug signing key, never uninstall merely to resolve signature mismatch.
2. Run device/PC acceptance in docs/acceptance.md and copy docs/release_2_acceptance.example.json to data_manager/local/release-2.json. Fill exact commit, APK hash, environment, actual date and per-check evidence. No untested pass flags.
3. Validate declared evidence:
    python scripts/check_release_2.py --acceptance data_manager/local/release-2.json --commit (git rev-parse HEAD) --apk app/build/outputs/apk/debug/app-debug.apk
4. Separately verify real held-out OCR/phase/turn metrics and real training dataset before claiming AI quality. No automatic stable tag or production signing.

# 3.0.0-alpha1
Experimental debug candidate, versionCode 25. This supersedes the development branch only, not a validated stable release. Preserve the 2.0 RC APK and data. Android neural scoring is post-match only and imports a separate checked package. The offline practice agent is not a game simulator or connected bot. Real annotated data, device acceptance and independent evaluation remain mandatory.
