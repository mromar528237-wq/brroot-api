# BRRoot APK project handoff

Last updated: 2026-12-24

Repository: https://github.com/mromar528237-wq/brroot-api
Working branch: debug/key-verification-fix
Base branch: main (keep unchanged until review)

## User's required outcome
- Keep the app's existing features and appearance.
- Make the newly added Key Verification work reliably.
- There should be only one user-facing Key Verification option if the old and new options are confirmed to be duplicates.
- Preserve legitimate certificate/signature verification, APK integrity verification, and the app's other security checks.
- Do not remove or bypass certificate/signature/integrity checks.
- Do not claim a fixed APK exists until a rebuild and install/runtime tests have passed.

## Existing analysis artifact
A prior GitHub Actions run (run ID 51513564782) produced an APK analysis artifact named brroot-apk-analysis.zip. It was downloaded and unpacked in the working session under /mnt/data/brroot-analysis.

The artifact's decoded APK files include:
- decoded/smali/BrRootVerify.smali
- decoded/smali/i.smali
- decoded/smali/j.smali
- decoded/smali/n.smali
- decoded/smali/x.smali
- decoded/smali/com/brmods/runtimecontrol/MainActivity.smali
- decoded/res/layout/activity_main.xml
- decoded/assets/brmods.integrity
- decoded/res/xml/network_security_config.xml

## Findings already observed
- MainActivity contains a login/key input flow and a Login action.
- BrRootVerify is called from the login/authentication flow.
- n.smali contains an authentication worker/thread path.
- The APK contains brmods.integrity and code related to installation/signature verification.
- The API endpoint in the APK was observed as the Worker /verify endpoint.
- The API source in src/index.js hashes the supplied key with SHA-256, queries D1 api_keys by key_hash, checks active and expires_at, and returns JSON valid true/false.
- The API implementation was locally unit-tested with mocked D1 results for valid, inactive, expired, and unknown keys. This does not prove the deployed Worker or APK integration works.
- Do not assume the old Key Verification UI has been uniquely identified yet. Compare layout/menu resources, call sites, and control flow before removing anything.

## Next steps
1. Inspect the complete MainActivity, BrRootVerify, i, j, n, and x smali paths and identify each UI entry point and caller.
2. Distinguish the old verification UI/logic from the newly added BrRootVerify flow using concrete resource IDs, labels, call sites, and commit history.
3. Trace the new flow end-to-end: input -> request body -> Worker response -> response parsing -> success/failure UI -> next app state.
4. Check network timeouts, response/error stream handling, thread lifecycle, and UI-thread updates. Fix only confirmed defects.
5. Verify certificate/signature and brmods.integrity validation separately. Preserve them; do not disable or bypass checks.
6. Rebuild in a reproducible workflow, sign using the authorized project signing setup, and verify package identity/signature/integrity.
7. Test valid, invalid, inactive, expired, offline, timeout, and malformed-response cases, plus core app features.
8. Only then prepare a reviewable change/PR. Keep main unchanged until tests pass.

## Important status
No production APK has been fixed or released. No old verification option has been deleted. The main branch must remain untouched while diagnosis and tests continue.
