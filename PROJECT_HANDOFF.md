# BRRoot V1.6 API Key Verification — Project Handoff

Updated: 2026-12-24

## Source APK and preservation

- Original source: BRRoot V1.6.apk on branch original-apk-build.
- Exact original SHA-256: 89ad01052da797f155bf25f2f092dffa4fa4034a40678bb14c79fc3d343f53eb.
- Original APK is downloaded and hash-checked by all build workflows. It is not modified in the repository.
- main branch remains unchanged.
- This branch is the active Key Verification work branch.

## API verification implementation

- Cloudflare Worker endpoint: https://purple-frost-f998.mromar528237.workers.dev/verify
- Request: HTTPS POST with JSON body {"key":"<entered key>"}.
- Success contract: HTTP 200 and JSON {"valid":true}.
- Every other HTTP status, invalid response, timeout, or exception fails closed.
- New Smali implementation: smali/com/brmods/runtimecontrol/ApiKeyVerifier.smali.
- Login patch: scripts/patch_api_verifier.py changes the single legacy native user-key invocation in decoded smali/i.smali to ApiKeyVerifier.verify([C).
- Success is mapped to the existing app success code 14; failure maps to 0 so the existing login callback follows its rejection path.
- Existing environment/authenticity checks in i.smali are preserved.
- Legacy native method declaration and native library remain in the APK for JNI compatibility and integrity derivation, but the legacy user-key method is no longer invoked from the login path.
- Android network_security_config uses system CA trust anchors, permits HTTPS, and blocks cleartext HTTP. No custom TLS pin-set blocks the Cloudflare Worker.

## Integrity and signing

- The original APK has BRMETA2 AES-GCM envelope and inner BRSEAL1 JSON/RSA signature.
- scripts/build_integrity.py regenerates the integrity envelope after DEX changes.
- scripts/patch_cert_pin.py updates the embedded signer certificate pin.
- scripts/verify_integrity.py independently verifies the final APK's BRMETA2 decrypt/authentication, BRSEAL1 RSA signature, file hashes, package/version, certificate pin, API call, and endpoint.
- The original signing private key is not available. A new signing identity is required.
- scripts/build_termux.sh creates a persistent PKCS12 signing key the first time and reuses it for future builds. It keeps the keystore and password file under ~/brroot-api-build/signing/.
- Losing that keystore means future APK updates cannot use the same Android signing identity.
- A new signing identity will not update-install over an existing copy signed with the old certificate. The old app may need to be uninstalled, which can erase its app data; back up required data first.

## Tests completed

- Original APK SHA-256 verification: PASS.
- API patch script against decoded original: PASS.
- New Smali class assembly and APK ZIP validation: PASS.
- Full validation APK build, zipalign, and apksigner verification: PASS.
- BRMETA2 AES-GCM validation: PASS.
- BRSEAL1 RSA signature validation: PASS.
- Certificate pin rotation: PASS.
- All 23 packaged-file size/SHA-256 records: PASS.
- Standalone scripts/verify_integrity.py: PASS.
- scripts/build_termux.sh shell syntax: PASS.
- Android network security config inspection: system trust anchors; HTTPS allowed.
- Live Worker unknown-key test: PASS, HTTP 401 with {"valid":false}.
- Local mocked D1 cases for active/unexpired, expired, inactive, unknown, malformed key, wrong method and wrong route: all 7 PASS.

## Remaining limitations

- Live positive/expired/inactive D1 fixtures could not be inserted: the configured GitHub Actions Cloudflare token can deploy the Worker but lacks D1 write permission (Cloudflare API code 7403). The workflow now skips those live fixture tests safely. The failed insert was unauthorized, so no test rows were added.
- A real valid key has not been tested against live D1.
- The APK has not been installed/launched on a physical Android device. Runtime network/login behavior still needs device smoke testing.
- GitHub Actions build uses a temporary validation certificate and does not publish a release APK. Do not install or distribute a validation APK.

## Termux build for the user

Install once in Termux:

    pkg update -y
    pkg install -y openjdk-21 apktool aapt apksigner python python-cryptography curl

If shared storage access has not been granted:

    termux-setup-storage

Then:

    curl -fL "https://raw.githubusercontent.com/mromar528237-wq/brroot-api/original-apk-build/scripts/build_termux.sh" -o ~/build_termux.sh
    bash ~/build_termux.sh

The script downloads the exact original APK and current build sources, patches the login flow, rotates the certificate pin, rebuilds the BRMETA2/BRSEAL1 integrity asset, aligns/signs/verifies the APK, and copies BRRoot-V1.6-API-KEY.apk to shared Download when available.
