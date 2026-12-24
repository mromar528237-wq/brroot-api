#!/usr/bin/env python3
"""Connect the BRRoot login decision to the Cloudflare /verify endpoint."""
import argparse
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument("--decoded", required=True, type=Path)
a = p.parse_args()

login = a.decoded / "smali/i.smali"
verifier = a.decoded / "smali/com/brmods/runtimecontrol/ApiKeyVerifier.smali"
manifest = a.decoded / "AndroidManifest.xml"

text = login.read_text(encoding="utf-8")
if text.count("->n08fd93d3a6af2231e86283e7(Landroid/content/Context;[C)I") != 1:
    raise SystemExit("Expected exactly one legacy native user-key call in login flow")
if ":brroot_api_invalid" in text:
    raise SystemExit("API patch label already exists; refusing to patch twice")

old = """    invoke-static {v4, v1}, Lcom/brmods/runtimecontrol/Cfe56ba6ec6432535a1d76a99;->n08fd93d3a6af2231e86283e7(Landroid/content/Context;[C)I

    .line 82
    .line 83
    .line 84
    move-result v2

    .line 85
    goto :goto_1
"""
new = """    invoke-static {v1}, Lcom/brmods/runtimecontrol/ApiKeyVerifier;->verify([C)Z

    move-result v4

    if-eqz v4, :brroot_api_invalid

    const/16 v2, 0xe

    goto :goto_1

    :brroot_api_invalid
    const/4 v2, 0x0

    goto :goto_1
"""
if text.count(old) != 1:
    raise SystemExit("Expected exact login call block was not found; no changes made")

manifest_text = manifest.read_text(encoding="utf-8")
if 'android.permission.INTERNET' not in manifest_text:
    raise SystemExit("INTERNET permission is missing from AndroidManifest.xml")
if not verifier.is_file():
    raise SystemExit("ApiKeyVerifier.smali is missing")

login.write_text(text.replace(old, new), encoding="utf-8")
patched = login.read_text(encoding="utf-8")
if "->n08fd93d3a6af2231e86283e7(Landroid/content/Context;[C)I" in patched:
    raise SystemExit("Legacy native key check remains in login flow")
if "ApiKeyVerifier;->verify([C)Z" not in patched:
    raise SystemExit("New API verifier call was not inserted")
print("Login flow now uses the Cloudflare /verify response; environment checks are unchanged.")
