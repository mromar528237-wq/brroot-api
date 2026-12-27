#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail

# One-time Termux setup:
# pkg update -y
# pkg install -y openjdk-21 apktool aapt apksigner zipalign python python-cryptography curl

BASE="https://raw.githubusercontent.com/mromar528237-wq/brroot-api/ce2ad33a9a18945f262d0e8575e6006a1c9773c4b89f829d5499ac99305e35dd"
WORK_DIR="${BRROOT_BUILD_DIR:-$HOME/brroot-api-build}"
SOURCE_APK="$WORK_DIR/BRRoot V1.6.apk"
DECODED="$WORK_DIR/decoded"
SIGN_DIR="$WORK_DIR/signing"
KEYSTORE="$SIGN_DIR/brroot-release.p12"
PASS_FILE="$SIGN_DIR/keystore.pass"
ALIAS="brroot-release"
FINAL_APK="$WORK_DIR/BRRoot-V1.6-API-KEY.apk"

need() {
  command -v "$1" >/dev/null 2>&1 || {
    echo "Missing command: $1" >&2
    echo "Install Termux build packages first; see the setup command in the instructions." >&2
    exit 1
  }
}
for cmd in curl sha256sum apktool aapt zipalign apksigner keytool python; do need "$cmd"; done
python -c 'import cryptography' >/dev/null 2>&1 || {
  echo "Python cryptography is missing. Install it with: pkg install python-cryptography" >&2
  exit 1
}

mkdir -p "$WORK_DIR/scripts" "$WORK_DIR/smali/com/brmods/runtimecontrol" "$SIGN_DIR"

echo "[1/8] Downloading the exact original APK and build sources..."
curl -fL --retry 3 "$BASE/BRRoot%20V1.6.apk" -o "$SOURCE_APK"
curl -fL --retry 3 "$BASE/scripts/patch_api_verifier.py" -o "$WORK_DIR/scripts/patch_api_verifier.py"
curl -fL --retry 3 "$BASE/scripts/patch_cert_pin.py" -o "$WORK_DIR/scripts/patch_cert_pin.py"
curl -fL --retry 3 "$BASE/scripts/build_integrity.py" -o "$WORK_DIR/scripts/build_integrity.py"
curl -fL --retry 3 "$BASE/scripts/verify_integrity.py" -o "$WORK_DIR/scripts/verify_integrity.py"
curl -fL --retry 3 "$BASE/smali/com/brmods/runtimecontrol/ApiKeyVerifier.smali" -o "$WORK_DIR/smali/com/brmods/runtimecontrol/ApiKeyVerifier.smali"

echo "89ad01052da797f155bf25f2f092dffa4fa4034a40678bb14c79fc3d343f53eb  $SOURCE_APK" | sha256sum -c -

echo "[2/8] Checking signing key..."
if [ -f "$KEYSTORE" ]; then
  if [ -f "$PASS_FILE" ]; then
    KEYSTORE_PASSWORD="$(cat "$PASS_FILE")"
  else
    read -r -s -p "Enter the existing BRRoot release keystore password: " KEYSTORE_PASSWORD
    echo
  fi
  keytool -list -keystore "$KEYSTORE" -storepass "$KEYSTORE_PASSWORD" -alias "$ALIAS" >/dev/null
else
  echo "A new signing key is needed. Keep this key for all future BRRoot updates."
  read -r -s -p "Choose a keystore password (minimum 6 characters): " KEYSTORE_PASSWORD
  echo
  read -r -s -p "Confirm password: " PASSWORD_CONFIRM
  echo
  [ "$KEYSTORE_PASSWORD" = "$PASSWORD_CONFIRM" ] || { echo "Passwords do not match." >&2; exit 1; }
  [ "${#KEYSTORE_PASSWORD}" -ge 6 ] || { echo "Password must be at least 6 characters." >&2; exit 1; }
  umask 077
  printf '%s' "$KEYSTORE_PASSWORD" > "$PASS_FILE"
  keytool -genkeypair -noprompt -storetype PKCS12 \
    -keystore "$KEYSTORE" -storepass "$KEYSTORE_PASSWORD" \
    -keypass "$KEYSTORE_PASSWORD" -alias "$ALIAS" \
    -keyalg RSA -keysize 2048 -validity 10000 \
    -dname "CN=BRRoot Release,O=BRRoot,C=BD"
fi
chmod 600 "$KEYSTORE" "$PASS_FILE" 2>/dev/null || true

echo "[3/8] Decoding original APK..."
rm -rf "$DECODED"
apktool d -f "$SOURCE_APK" -o "$DECODED"
install -D "$WORK_DIR/smali/com/brmods/runtimecontrol/ApiKeyVerifier.smali" \
  "$DECODED/smali/com/brmods/runtimecontrol/ApiKeyVerifier.smali"

echo "[4/8] Connecting login to Cloudflare /verify..."
python "$WORK_DIR/scripts/patch_api_verifier.py" --decoded "$DECODED"

echo "[5/8] Updating signing certificate pin..."
keytool -exportcert -keystore "$KEYSTORE" -storepass "$KEYSTORE_PASSWORD" \
  -alias "$ALIAS" -file "$WORK_DIR/brroot-release-cert.der"
python "$WORK_DIR/scripts/patch_cert_pin.py" --decoded "$DECODED" \
  --cert-der "$WORK_DIR/brroot-release-cert.der"

build_apk() {
  local output="$1"
  if apktool b --help 2>&1 | grep -q -- '--use-aapt2'; then
    apktool b "$DECODED" --use-aapt2 -o "$output"
  else
    apktool b "$DECODED" -o "$output"
  fi
}

echo "[6/8] Building and regenerating APK integrity..."
build_apk "$WORK_DIR/unsigned-pre.apk"
python "$WORK_DIR/scripts/build_integrity.py" \
  --decoded "$DECODED" --unsigned-apk "$WORK_DIR/unsigned-pre.apk" \
  --keystore "$KEYSTORE" --keystore-password "$KEYSTORE_PASSWORD" \
  --cert-der "$WORK_DIR/brroot-release-cert.der"
build_apk "$WORK_DIR/unsigned-final.apk"

echo "[7/8] Aligning and signing APK..."
if zipalign -h 2>&1 | grep -q -- '-P'; then
  zipalign -P 16 -f 4 "$WORK_DIR/unsigned-final.apk" "$WORK_DIR/aligned.apk"
  zipalign -c -P 16 -v 4 "$WORK_DIR/aligned.apk"
else
  echo "Warning: this zipalign does not support 16 KB page alignment; using standard 4-byte alignment."
  zipalign -f 4 "$WORK_DIR/unsigned-final.apk" "$WORK_DIR/aligned.apk"
  zipalign -c -v 4 "$WORK_DIR/aligned.apk"
fi

apksigner sign --ks "$KEYSTORE" --ks-key-alias "$ALIAS" \
  --ks-pass "pass:$KEYSTORE_PASSWORD" --key-pass "pass:$KEYSTORE_PASSWORD" \
  --out "$FINAL_APK" "$WORK_DIR/aligned.apk"
apksigner verify --verbose --print-certs "$FINAL_APK" > "$WORK_DIR/apksigner-verify.txt"
cat "$WORK_DIR/apksigner-verify.txt"
EXPECTED_CERT_SHA256="$(sha256sum "$WORK_DIR/brroot-release-cert.der" | cut -d' ' -f1)"
grep -iF "$EXPECTED_CERT_SHA256" "$WORK_DIR/apksigner-verify.txt" >/dev/null || {
  echo "APK signer certificate does not match the embedded certificate pin." >&2
  exit 1
}
aapt dump badging "$FINAL_APK" | grep -F "package: name='com.brmods.runtimecontrol'" | grep -F "versionName='1.6'" >/dev/null

echo "[8/8] Verifying final APK integrity..."
python "$WORK_DIR/scripts/verify_integrity.py" \
  --apk "$FINAL_APK" --decoded "$DECODED" \
  --cert-der "$WORK_DIR/brroot-release-cert.der"
sha256sum "$FINAL_APK"

if [ -d "$HOME/storage/shared/Download" ]; then
  cp "$FINAL_APK" "$HOME/storage/shared/Download/BRRoot-V1.6-API-KEY.apk"
  echo "Copied to: $HOME/storage/shared/Download/BRRoot-V1.6-API-KEY.apk"
else
  echo "Shared Download folder not available. APK remains at: $FINAL_APK"
  echo "If needed, run termux-setup-storage once and rerun the build."
fi

echo
echo "BUILD COMPLETE."
echo "Keep this signing key and password file safe:"
echo "  $KEYSTORE"
echo "  $PASS_FILE"
echo "The same signing key is required for future APK updates."
