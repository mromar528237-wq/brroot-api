# BRRoot APK project handoff

## IMPORTANT: how to resume this project in any new ChatGPT chat
The user may simply say: **"GitHub-এর কাজের ফাইল দেখো"** (also: **"গিটহাবের কাজের ফাইল দেখো"** or **"GitHub-এর ফাইল দেখে কাজ চালাও"**).
When the user says any of these phrases, immediately open/read this exact file:
`PROJECT_HANDOFF.md`
from repository `mromar528237-wq/brroot-api`, branch `debug/key-verification-fix`.
Use the contents as the project handoff and continue from the recorded "Next steps" and "Status". Do not ask the user to explain the project again or restart analysis already completed. First inspect the latest repository state and update this handoff whenever meaningful progress is made. This file is the canonical checkpoint for this APK task.

Last updated: 2026-12-24

Repository: https://github.com/mromar528237-wq/brroot-api
Working branch: debug/key-verification-fix
Base branch: main (keep unchanged until review)

## User's required outcome
- Keep the app's existing features and appearance.
- Make the newly added Key Verification work reliably.
- Keep one user-facing Key Verification path; retire only the duplicate legacy key check after its role is confirmed.
- Preserve certificate/signature verification, APK integrity verification, installation checks, and all unrelated features.
- Never remove or bypass security checks just to make the app launch.
- Do not claim a fixed APK exists until a rebuild and install/runtime tests have passed.

## Existing analysis artifact
GitHub Actions run 51513564782 produced brroot-apk-analysis.zip (artifact ID 17738003982). It was downloaded and unpacked at /mnt/data/brroot-analysis in the previous working session. If local files are unavailable in a future session, retrieve the artifact again through GitHub Actions.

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
- decoded/res/xml/network_security_config.xml

## Confirmed code-flow findings
- MainActivity has a single visible license-key EditText (resource ID license_key) and a Login action in activity_main.xml. The layout alone does not prove there are multiple visible key-entry screens.
- i.smali implements the authentication Runnable on a worker thread.
- The Runnable performs these steps in order:
  1. Le.b(applicationContext, true) check.
  2. Ly.a(applicationContext) check.
  3. BrRootVerify.verify(char[]) remote API validation.
  4. Only if remote validation returns true, call Cfe56ba6ec6432535a1d76a99.n08fd93d3a6af2231e86283e7(applicationContext, char[]) native validation.
- The native n08... method receives the same key characters and is a separate second validation step. It is a strong candidate for the original/local key validation, but its exact internal purpose is opaque in the native library and must be confirmed before changing/removing it.
- Thus, the current login flow has two sequential key-related validations: new remote BrRootVerify followed by native n08... validation. The preceding Le.b and Ly.a checks appear separate and must be preserved unless their source proves otherwise.
- BrRootVerify sends POST JSON {"key":"..."} to Worker /verify, sets connect/read timeouts to 10 seconds, reads success or error stream, and returns true only when HTTP 200 response text contains '"valid":true'.
- APK contains brmods.integrity and separate installation/signature-related code. Preserve these.
- API source src/index.js hashes the supplied key with SHA-256, queries D1 api_keys by key_hash, checks active and expires_at, and returns JSON valid true/false.
- API code was locally unit-tested against mocked D1 records for valid, inactive, expired, and unknown keys. This does not prove deployed Worker or APK integration works.

## Next steps
1. Inspect native library strings/symbols and source/commit history to determine exactly what n08... validates; do not remove it based only on its name/signature.
2. Confirm whether the original/local key check is meant to be replaced by the remote API, or whether both checks are intentionally required (e.g., local activation/integrity plus server entitlement).
3. If the new server check is intended as the sole key verifier, adjust only the duplicate legacy key-validation call while preserving Le.b, Ly.a, certificate/signature, and integrity checks.
4. Trace response parsing and lifecycle; consider strict JSON parsing rather than substring matching, bounded response size, reliable stream closing, and clear offline/timeout UI feedback.
5. Rebuild reproducibly, sign using the authorized project signing setup, and verify package identity/signature/integrity.
6. Test valid, invalid, inactive, expired, offline, timeout, malformed-response cases, plus core app features.
7. Prepare a reviewable PR only after tests pass. Keep main unchanged until review.

## Status
- This canonical checkpoint was updated on branch debug/key-verification-fix.
- No production APK has been fixed or released.
- No verification logic has been deleted or modified.
- main remains unchanged.
