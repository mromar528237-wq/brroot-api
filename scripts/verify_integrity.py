#!/usr/bin/env python3
"""Verify BRMETA2/BRSEAL1 and the API-only login patch in a signed APK."""
import argparse
import base64
import hashlib
import json
import struct
import sys
import zipfile
from pathlib import Path

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography import x509

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_integrity import make_files, derive, decrypt

p = argparse.ArgumentParser()
p.add_argument("--apk", required=True, type=Path)
p.add_argument("--decoded", required=True, type=Path)
p.add_argument("--cert-der", required=True, type=Path)
p.add_argument("--startup-diagnostic", action="store_true", help="Skip API-login assertions for the original unmodified login flow")
a = p.parse_args()

with zipfile.ZipFile(a.apk) as z:
    blob = z.read("assets/brmods.integrity")
    native = z.read("lib/arm64-v8a/libruntime_client.so")
    actual_files = make_files(a.apk)
    key = derive(native, a.decoded / "smali")
    inner = decrypt(blob, key)

if inner[:8] != b"BRSEAL1\0":
    raise SystemExit("Invalid BRSEAL1 payload")
body_len = struct.unpack("<I", inner[8:12])[0]
if body_len != len(inner) - 268:
    raise SystemExit("BRSEAL1 body/signature length mismatch")
body = inner[12:12 + body_len]
signature = inner[12 + body_len:]
metadata = json.loads(body.decode("utf-8"))
if metadata.get("files") != actual_files:
    raise SystemExit("APK file hashes do not match integrity manifest")
if metadata.get("package") != "com.brmods.runtimecontrol" or metadata.get("client_version") != "1.6":
    raise SystemExit("Unexpected package/version metadata")

cert_der = a.cert_der.read_bytes()
cert = x509.load_der_x509_certificate(cert_der)
cert.public_key().verify(signature, body, padding.PKCS1v15(), hashes.SHA256())

pin = base64.b64encode(hashlib.sha256(cert_der).digest()).decode("ascii")
e_smali = (a.decoded / "smali/e.smali").read_text(encoding="utf-8")
if e_smali.count(pin) != 1:
    raise SystemExit("Embedded signing-certificate pin does not match certificate")

if not a.startup_diagnostic:
    login = (a.decoded / "smali/i.smali").read_text(encoding="utf-8")
    if "ApiKeyVerifier;->verify([C)Z" not in login:
        raise SystemExit("Login flow does not call API verifier")
    if "n08fd93d3a6af2231e86283e7" in login:
        raise SystemExit("Legacy native user-key check is still invoked from login")
    
    api_smali = (a.decoded / "smali/com/brmods/runtimecontrol/ApiKeyVerifier.smali").read_text(encoding="utf-8")
    if "https://purple-frost-f998.mromar528237.workers.dev/verify" not in api_smali:
        raise SystemExit("Expected Cloudflare /verify endpoint is missing")
    

if a.startup_diagnostic:
    print(f"PASS: BRMETA2 AES-GCM; BRSEAL1 RSA; {len(actual_files)} packaged file hashes; cert pin; startup diagnostic build.")
else:
    print(f"PASS: BRMETA2 AES-GCM; BRSEAL1 RSA; {len(actual_files)} packaged file hashes; cert pin; API-only login call.")
