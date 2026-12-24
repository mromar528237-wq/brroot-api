# BRRoot APK project handoff

## Resume instruction
When the user says "GitHub-এর কাজের ফাইল দেখো" or "গিটহাবের কাজের ফাইল দেখো", read this file from repository mromar528237-wq/brroot-api, branch debug/key-verification-fix, then continue from the latest status without asking them to repeat the history.

Repository: https://github.com/mromar528237-wq/brroot-api
Working branch: debug/key-verification-fix
Base branch: main (do not change until review).

## User goal
Keep all original app features. Make the newly added remote Key Verification work reliably. Have one user-facing key login path and remove only a confirmed duplicate legacy key-validation step. Preserve certificate/signature verification, APK integrity verification, installation checks, and all unrelated protections. Never bypass security checks.

## Confirmed APK findings
- activity_main.xml has one visible license-key EditText (license_key) and one Login action. The problem is two sequential key-validation steps in one login flow, not necessarily two visible key entry screens.
- i.smali auth Runnable performs: Le.b(context,true), Ly.a(context), BrRootVerify.verify(char[]) remote API, then Cfe56ba6ec6432535a1d76a99.n08fd93d3a6af2231e86283e7(context,char[]) native validation.
- BrRootVerify POSTs {"key":"..."} to Worker /verify, with 10-second connect/read timeouts, and currently treats HTTP 200 containing '"valid":true' as success.
- Native n08... is a likely old/local key validator, but its internal native implementation is obfuscated. Confirm its purpose and side effects before changing it.
- j.smali maps -1 to "API key verification failed"; status 0 appears to be success (sets MainActivity.p true).
- assets/brmods.integrity uses BRMETA2 and a 256-byte RSA signature; x.smali verifies SHA256withRSA and hashes/sizes of listed APK entries. Any DEX edit invalidates the manifest and requires regenerating it with the matching integrity private key.
- APK is BRRoot-V1.6-API.apk, 2,394,319 bytes, blob SHA 6d09f914bb20d3e85068bd908330c57a2c45e0c17719958a293f6f29b657ae55.
- API src/index.js SHA-256 hashes key, checks D1 api_keys active/expires_at. Local mocked-DB tests passed, but live Worker + APK integration is not yet proven.
- APK analysis artifact: Actions run 51513564782, artifact ID 17738003982; previous local extraction path /mnt/data/brroot-analysis (not guaranteed available in future sessions).

## Signing key constraint and latest user answer (2026-12-24)
The user explicitly says they do NOT have the original Android APK signing keystore or the Integrity RSA private key.
Repository tree currently exposes only .github/workflows/deploy.yml, .github/workflows/verify-api.yml, README.md, BRRoot-V1.6-API.apk, and no visible keystore/signing/integrity private-key files or build scripts. This does NOT prove GitHub Actions Secrets are absent; do not attempt to read or print secret values.
The Android APK signing keystore and BRMETA2 integrity RSA private key are separate keys. Without the originals:
- A modified APK cannot retain the original package signing identity, so it may not install as an update over the current app.
- A modified DEX cannot pass the existing BRMETA2 integrity check unless the matching integrity private key or an authorized source/build mechanism is available.
- Do not patch out n08..., alter x.smali, fake the integrity manifest, or bypass signature checks.
Safe next step: inspect README/workflow/build configuration and ask the repository owner/developer to recover the original keys from their secure backup/CI secret store. If permanently lost, plan an authorized new signing/integrity trust-root release from source with a migration path; it may require uninstall/reinstall and users may lose update continuity. Do not promise a seamless update.

## Next steps
1. Inspect deploy.yml and README for build/release process and references to signing secret names (never reveal secret values).
2. Ask repository owner to check their GitHub Actions Secrets and secure backups for original APK signing keystore and BRMETA2 RSA private key; the user currently reports they do not have them.
3. If keys cannot be recovered, explain the consequences and design a legitimate new signing/trust-root migration using original source/build system; do not alter the distributed APK security checks.
4. Confirm n08... semantics from native source/JNI registration or authoritative build docs before deciding whether it is duplicate key validation.
5. Only after an authorized signing/integrity path exists, modify code, regenerate manifest, sign, and test valid/invalid/inactive/expired/offline/timeouts/integrity/signature tampering plus core app features.

## Status
- PROJECT_HANDOFF.md is canonical checkpoint on debug/key-verification-fix.
- No APK code/security logic has been changed or deleted.
- No fixed APK has been produced.
- main unchanged.
- User says original signing keystore and Integrity RSA private key are not in their possession.


## Cloudflare credential/config review (2026-12-24)
- User shared screenshots showing two Cloudflare-looking credential entries, labels "New" and "Token 2". Their actual values are intentionally NOT recorded in this file or used in code.
- Both credential values were visibly exposed in the chat screenshots. Treat them as compromised and recommend revoking/rotating them in Cloudflare. Do not copy, echo, store, commit, or attempt to use the exposed values.
- `.github/workflows/deploy.yml` deploys only on push to `main` and references GitHub Actions Secret `CLOUDFLARE_API_TOKEN`; it also supplies account ID and deploy command via wrangler-action.
- `wrangler.jsonc` configures Worker `purple-frost-f998`, entrypoint `src/index.js`, and D1 binding `DB` for database `brroot-keys`. No API token value is required in Worker source or wrangler config.
- `src/index.js` validates the user's license key against D1 by SHA-256 hash. This is separate from the Cloudflare deployment credential.
- Do not assume which screenshot credential has the least-privilege permissions required for deployment. Confirm token scopes in Cloudflare dashboard; create a fresh least-privilege deployment token and store it only as GitHub Actions Secret `CLOUDFLARE_API_TOKEN`.
- No credential values were added to repository. No APK code was modified. Original APK signing and BRMETA2 private keys remain unavailable.


## Work resumed directly by assistant (2026-12-24)
- Retrieved the APK inspection artifact from Actions run 51513564782 (artifact 17738003982; 1,440,172 bytes), extracted it in the working container, and confirmed the decoded APK inspection files are available for further analysis.
- Confirmed the APK inspection workflow run is SUCCESS, on branch `brroot-apk-rebuild`, commit `ada788e737fd4c6459c33d27c29eb531112f5d88cc7f6ca1b09cad9f2f300586`. This is an inspection artifact, not a rebuilt APK.
- Confirmed live API contract workflow run 51538186514 is SUCCESS on `debug/key-verification-fix`, commit `667b9e70941120768f96bb17aaebefa3d90874f224c60412a5654703920e07bd`. Its steps passed: POST invalid key response/D1 query (401 + valid false) and GET method handling (405). This verifies invalid-key rejection and method handling only; it does NOT verify a valid-key success case or in-app APK integration.
- Rechecked repository tree on `debug/key-verification-fix`: it contains only the APK, Worker source/config, workflows, README, and this handoff. There is no Android Gradle project, Java/Kotlin source tree, or APK build script in that branch. The `brroot-apk-rebuild` branch also contains the APK and inspection workflow, not an Android source project.
- Decompiled Smali confirms the login Runnable calls `BrRootVerify.verify([C)` and, only when that returns true, calls native `Cfe56ba6ec6432535a1d76a99.n08fd93d3a6af2231e86283e7(Context,[C)`. The native method is declared in Smali and implemented/registered in `libruntime_client.so`; its semantics remain unproven. Do not remove it based on its name or guesswork.
- No APK source or security logic was changed. No rebuilt/signed APK was produced. Main remains unchanged. The missing original APK signing keystore and BRMETA2 Integrity RSA private key remain release blockers unless recovered from authorized backups/CI secrets.


## Corrected trust-root finding (2026-12-24, deeper APK source review)
- In `e.smali`, the app obtains the installed APK signing certificate, SHA-256 hashes its DER bytes, and compares against a hard-coded Base64 fingerprint: `3QnHQ/P3t2nLM0XzLJx5jkk+IHghJ9PyWMToB+H5ie0=`. It then parses that same signing certificate and passes its PublicKey into `x.smali` integrity verification.
- `x.smali` verifies `assets/brmods.integrity` using `SHA256withRSA` and the PublicKey extracted from the APK signing certificate. Therefore the BRMETA2 integrity signing keypair is cryptographically coupled to the APK signing certificate keypair in this implementation; earlier notes treating them as definitely separate keypairs were incorrect.
- This reveals a possible authorized trust-root rotation path: generate a new APK signing keypair, update the pinned signing-certificate fingerprint to the new certificate, regenerate BRMETA2 with the matching private key, then sign the rebuilt APK with that same key. This preserves active certificate and integrity checks but changes the app signing identity; the new APK will not update-install over the old signer and may require uninstall/reinstall. This path is only a design possibility until fully tested against the complete APK and all other certificate/native checks.
- The old native `n08...` method remains unclassified; do not remove it without disassembly/behavior evidence. The user-facing duplicate flow is still remote API then native call.
- The available inspection artifact includes selected decoded files only, not a complete apktool project; full rebuild must decode the original APK in a controlled build job. Current environment lacks apktool/baksmali/Android build tools. No rebuild or APK code edit has been made.
- Branches confirmed: `main`, `debug/key-verification-fix`, `brroot-apk-rebuild`. The latter has only an inspection workflow, not a rebuild workflow.
- Main branch remains unchanged; no fixed APK produced.
