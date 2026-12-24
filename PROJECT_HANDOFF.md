

## BRMETA2 envelope validation correction (2026-12-24)
- Rechecked `decoded/assets/brmods.integrity` directly from the inspection archive: 4,052 bytes; first 8 bytes are `BRMETA2\0`; little-endian value at offset 8 is 4,012 (`0xFAC`). The archive passes `unzip -t`.
- The 4,012 value is correct for the OUTER encrypted envelope: `d.smali` validates it as `total_length - 0x28` (4,052 - 40 = 4,012), not `total_length - 0x10c`. The earlier apparent 228-byte mismatch came from applying the inner/decrypted BRMETA2 rule to the outer encrypted container. The encrypted envelope has a 12-byte nonce and AES-GCM authentication tag; the code uses `AES/GCM/NoPadding`, 128-bit tag, and 24 bytes of AAD.
- **Correction:** after decryption, `x.smali` validates an inner `BRSEAL1\0` payload (not another `BRMETA2` payload). Its JSON body length equals `decrypted_length - 0x10c`; the final 256 bytes are a `SHA256withRSA` signature over that JSON body, verified with the public key extracted from the pinned APK signing certificate.
- The AES key is derived in `d.smali` from a SHA-256 digest of the APK's `lib/arm64-v8a/libruntime_client.so` plus obfuscated static derivation material; this is why the exact native library must be preserved or the envelope regenerated for any changed native library. Do not replace this with an assumed generic AES key.
- This resolves the suspected file-corruption/length mismatch. It does NOT provide the RSA private signing key or prove that a complete modified APK can currently be rebuilt. A legitimate trust-root rotation still requires generating a new certificate/keypair, updating the pinned cert fingerprint, regenerating and encrypting the integrity payload using the exact derivation, and rebuilding/signing the APK. The APK's native integrity checks and app install/update behavior still need full tests.
- No APK code or security check was modified. No APK was rebuilt. `main` remains unchanged.


## APK rebuild and API-only key verification work (2026-12-24)
- Created isolated branch `apk/rebuild-validation`; `main` was not changed.
- GitHub Actions toolchain validation succeeded: Apktool decoded the original APK, rebuilt it, zipaligned it, signed it with a temporary validation certificate, and `apksigner verify --verbose --print-certs` passed. This artifact was **validation-only**, not a release APK.
- Recovered and tested the integrity key derivation: SHA-256 of the exact `libruntime_client.so` is used with the three 32-byte arrays in `e.smali`, HMAC-SHA256 and the ASCII context `BRMODS/integrity/BRMETA2/AES-256-GCM\x01`. AES-GCM decryption of the original 4,052-byte asset succeeds and yields a 4,012-byte `BRSEAL1\0` envelope with a 3,744-byte JSON body and 256-byte RSA signature.
- Added `scripts/patch_cert_pin.py` and `scripts/build_integrity.py` to rotate the embedded signing certificate pin and regenerate the BRMETA2/BRSEAL1 integrity asset using the new release key and unchanged native library.
- Mapped the login path: `i.smali` calls Java `BrRootVerify.verify([C)` and then called native `n08fd93d3a6af2231e86283e7(Context,[C)` for a second user-key decision. Added `scripts/patch_legacy_verifier.py` to remove that legacy native key-verification call from the login path; an API-valid response now sets success status directly. The native method declaration remains for JNI registration compatibility. App authenticity/environment checks `Le.b` and `Ly.a` are intentionally retained; they are not user-key verification.
- Added `.github/workflows/apk-api-key-release.yml` to build, re-sign and verify a release candidate, including a new persistent PKCS12 key. The workflow supports later reuse through Actions secrets `BRROOT_RELEASE_KEYSTORE_BASE64` and `BRROOT_RELEASE_KEYSTORE_PASSWORD`. If no keystore secret is configured, the generated keystore and its password are included in the release bundle and must be kept securely for future updates.
- **Not yet verified:** release workflow completion, runtime installation/launch, a positive API-key check against an active D1 record, and full feature operation. Do not distribute the temporary validation APK as a release.


## Release-candidate build result (2026-12-24)
- GitHub Actions run `51554477641` completed successfully on `apk/rebuild-validation`. The release artifact is `brroot-api-key-release-bundle` (artifact ID `17754173572`, 30-day retention).
- Built `BRRoot-V1.6-API-KEY.apk` (2.3 MB), signed with the newly generated RSA-2048 PKCS12 certificate. `apksigner verify --verbose --print-certs` passed.
- Independently rechecked the final APK: outer BRMETA2 AES-256-GCM decrypt/authentication passed; inner BRSEAL1 RSA-2048/SHA-256 signature passed; all 23 packaged file size/SHA-256 records matched the APK; the embedded signing-certificate pin matched the generated certificate.
- The login path now uses the external Worker `POST /verify` response as the sole user-key decision. The former native `n08fd93d3a6af2231e86283e7` key-verification call is no longer invoked. App package/integrity and environment checks remain enabled.
- APK SHA-256: `97ddfdef0e2998bda9d92dc316783b3bc323100ad1ead8482ac1da8e2bb09622`.
- The release bundle contains the APK, `brroot-release.p12`, certificate DER, and keystore password. Keep the signing backup private and offline. For later workflow runs, save the keystore as base64 in GitHub Actions secret `BRROOT_RELEASE_KEYSTORE_BASE64` and its password in `BRROOT_RELEASE_KEYSTORE_PASSWORD`; otherwise the workflow will generate a new signing identity.
- `main` remains unchanged. The APK has not yet been installed/launched on a physical Android device, and a positive active-key API test using one of the user's phone-held keys remains unverified. Do not describe those two tests as passed.
