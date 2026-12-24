# BRRoot APK project handoff

## IMPORTANT: how to resume this project in any new ChatGPT chat
The user may simply say: "GitHub-এর কাজের ফাইল দেখো" (also: "গিটহাবের কাজের ফাইল দেখো" or "GitHub-এর ফাইল দেখে কাজ চালাও").
When the user says any of these phrases, immediately open/read this exact file PROJECT_HANDOFF.md from repository mromar528237-wq/brroot-api, branch debug/key-verification-fix.
Use it as the canonical checkpoint. Do not ask the user to explain the project again or restart analysis already completed. First inspect latest repository state, then continue from "Next steps". Update this file after meaningful progress.

Last updated: 2026-12-24

Repository: https://github.com/mromar528237-wq/brroot-api
Working branch: debug/key-verification-fix
Base branch: main (keep unchanged until review)

## User's required outcome
- Keep all app features and appearance.
- Make the newly added remote Key Verification work reliably.
- Keep one user-facing key input/login path; retire only the duplicate legacy key-validation step after its role is confirmed.
- Preserve certificate/signature verification, APK integrity verification, installation checks, and all unrelated features.
- Never disable/bypass certificate, signature, or integrity protection.
- Do not claim a fixed APK exists until rebuilt, signed, and tested on-device.

## Existing APK analysis artifact
GitHub Actions run 51513564782 produced brroot-apk-analysis.zip (artifact ID 17738003982). It was downloaded and unpacked at /mnt/data/brroot-analysis in the prior working session. If local files are unavailable in a future session, retrieve the artifact again through GitHub Actions.

Relevant decoded files:
- decoded/smali/BrRootVerify.smali
- decoded/smali/i.smali
- decoded/smali/j.smali
- decoded/smali/n.smali
- decoded/smali/x.smali
- decoded/smali/com/brmods/runtimecontrol/MainActivity.smali
- decoded/smali/com/brmods/runtimecontrol/Cfe56ba6ec6432535a1d76a99.smali
- decoded/res/layout/activity_main.xml
- decoded/assets/brmods.integrity
- decoded/lib/arm64-v8a/libruntime_client.so

## Confirmed findings
1. The visible layout activity_main.xml has one license-key EditText (resource ID license_key) and one Login action. There is no evidence yet of two separate visible key-entry options. The actual issue is two sequential key-validation steps inside one login path.
2. i.smali runs authentication on a worker Runnable/thread, not directly on the UI thread.
3. Current authentication order in i.smali:
   a. Le.b(applicationContext, true)
   b. Ly.a(applicationContext)
   c. BrRootVerify.verify(char[]) remote Worker validation
   d. if remote validation succeeds, call Cfe56ba6ec6432535a1d76a99.n08fd93d3a6af2231e86283e7(applicationContext, char[]) native validation.
4. BrRootVerify sends POST JSON {"key":"..."} to https://purple-frost-f998.mromar528237.workers.dev/verify; connect/read timeouts are 10 seconds; reads success/error stream; returns true only for HTTP 200 with response text containing '"valid":true'.
5. The native n08... method receives Context plus the same char[] key and returns an int status. It is a likely legacy/local key validator, but the native implementation is obfuscated in libruntime_client.so; do not assume it has no additional side effects until investigated.
6. j.smali maps status -1 to "API key verification failed"; other statuses use native n8ad419... error-message lookup. Status 0 appears to be the success path (sets MainActivity.p true). This supports that n08... is a key-validation step.
7. The APK has a separate integrity manifest assets/brmods.integrity with magic BRMETA2. x.smali validates its 256-byte RSA signature using SHA256withRSA and checks SHA-256 hashes/sizes of APK entries listed in the manifest. The embedded manifest signature covers files in the APK, so changing smali/DEX invalidates the manifest and requires the original integrity-signing private key to regenerate a valid manifest.
8. x.smali contains the separate certificate/signature and integrity verification path. Preserve it. Le.b and Ly.a are separate pre-validation checks and must also remain unless proven otherwise.
9. APK native library is decoded/lib/arm64-v8a/libruntime_client.so. It is stripped/obfuscated; n08... is not exposed as a dynamic symbol. strings output has no obvious method-specific strings.
10. API src/index.js hashes key with SHA-256, queries D1 api_keys by key_hash, checks active and expires_at, and returns JSON valid true/false. Local mocked-D1 unit tests passed valid/inactive/expired/unknown cases, but this does not prove deployed Worker or APK integration works.
11. APK file is stored in repository root as BRRoot-V1.6-API.apk (2,394,319 bytes, blob SHA 6d09f914bb20d3e85068bd908330c57a2c45e0c17719958a293f6f29b657ae55).
12. No original Android APK signing keystore or RSA integrity-manifest signing private key has been located in the repository or Actions artifacts. These are separate signing needs: APK package signing key for install/update identity; integrity manifest's RSA private key for x.smali's BRMETA2 verification.

## Critical implementation constraint
Do NOT patch i.smali to skip n08... or rebuild a modified APK until the correct integrity-manifest signing private key is available and the native method's responsibility is confirmed. Editing DEX will change its SHA-256 entry in assets/brmods.integrity; a modified APK with stale manifest will fail x.smali integrity verification. Re-signing the APK with a different Android keystore will also change package signing identity and may prevent update/install over the existing app. Do not fake or bypass these checks.

## Next steps
1. Determine from authorized project source/build records whether n08... is the original local key verifier and whether its success side effects are required. If native source is unavailable, inspect JNI registration/disassembly and status-code behavior without weakening checks.
2. Locate the original integrity-manifest RSA private key/build script and Android APK signing keystore. Check authorized GitHub Actions configuration/build documentation; do not print or expose secret values.
3. If the remote API is intended to replace the old local key check, remove only the duplicate native key-validation step after confirming side effects, regenerate the BRMETA2 manifest with the original RSA private key, and sign the APK with the original Android signing key. Keep Le.b, Ly.a, certificate/signature, integrity checks.
4. Improve BrRootVerify response handling only after creating a reproducible rebuild path; preserve timeouts and add robust JSON validation/error handling as appropriate.
5. Test valid, invalid, inactive, expired, offline, timeout, malformed response, signature/integrity tampering, and core app features on-device.
6. Prepare a reviewable PR and release APK only after all checks pass. Keep main unchanged.

## Current status
- Canonical checkpoint committed on debug/key-verification-fix.
- No APK code or security verification logic has been modified or deleted.
- No fixed/rebuilt APK has been produced.
- main remains unchanged.
- Last handoff update should explicitly record whether original signing keys/build scripts have been found.
