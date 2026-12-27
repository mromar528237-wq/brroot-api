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
legacy = "n08fd93d3a6af2231e86283e7(Landroid/content/Context;[C)I"
if text.count(legacy) != 1:
    raise SystemExit("Expected exactly one legacy native user-key call in login flow")
if ":brroot_api_invalid" in text:
    raise SystemExit("API patch label already exists; refusing to patch twice")
# The legacy flow initializes the result to success (14). The API flow must fail closed.
if "const/16 v2, 0xe" not in text:
    raise SystemExit("Expected legacy success default was not found; refusing unsafe patch")

lines = text.splitlines(keepends=True)
call_indexes = [i for i, line in enumerate(lines) if legacy in line]
if len(call_indexes) != 1:
    raise SystemExit("Could not uniquely locate the legacy native key call")
start = call_indexes[0]
indent = lines[start][:len(lines[start]) - len(lines[start].lstrip())]

move_result = next((i for i in range(start + 1, min(start + 12, len(lines)))
                    if "move-result v2" in lines[i]), None)
if move_result is None:
    raise SystemExit("Could not find the legacy key-check result register")
goto = next((i for i in range(move_result + 1, min(move_result + 8, len(lines)))
             if "goto :goto_1" in lines[i]), None)
if goto is None:
    raise SystemExit("Could not find the login continuation after the legacy key check")

replacement = [
    f"{indent}invoke-static {{v1}}, Lcom/brmods/runtimecontrol/ApiKeyVerifier;->verify([C)Z\n",
    f"{indent}move-result v2\n",
    f"{indent}if-eqz v2, :brroot_api_invalid\n",
    f"{indent}const/16 v2, 0xe\n",
    f"{indent}goto :goto_1\n",
    f"{indent}:brroot_api_invalid\n",
    f"{indent}const/4 v2, 0x0\n",
    f"{indent}goto :goto_1\n",
]
lines[start:goto + 1] = replacement
# Do not inherit the legacy optimistic success default when the verifier throws.
# The startup integrity checks put the legacy success default 61 lines above this call.
for i in range(max(0, start - 100), start):
    if "const/16 v2, 0xe" in lines[i]:
        lines[i] = lines[i].replace("const/16 v2, 0xe", "const/4 v2, 0x0")
        break
else:
    raise SystemExit("Could not locate login result default; refusing fail-open APK")
patched = "".join(lines)

manifest_text = manifest.read_text(encoding="utf-8")
if "android.permission.INTERNET" not in manifest_text:
    raise SystemExit("INTERNET permission is missing from AndroidManifest.xml")
if not verifier.is_file():
    raise SystemExit("ApiKeyVerifier.smali is missing")
if legacy in patched:
    raise SystemExit("Legacy native key check remains in login flow")
if "ApiKeyVerifier;->verify([C)Z" not in patched:
    raise SystemExit("New API verifier call was not inserted")
if "const/16 v2, 0xe" in patched[max(0, patched.find("invoke-static {v1}, Lcom/brmods/runtimecontrol/ApiKeyVerifier") - 2000):patched.find("invoke-static {v1}, Lcom/brmods/runtimecontrol/ApiKeyVerifier")]:
    raise SystemExit("Legacy optimistic success default remains before API verification")

login.write_text(patched, encoding="utf-8")
print("Login flow now uses the Cloudflare /verify response; environment checks are unchanged.")
