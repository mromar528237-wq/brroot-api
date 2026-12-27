#!/usr/bin/env python3
"""Connect only BRRoot's legacy user-key decision to the API verifier.

The original startup integrity and root/environment checks remain in the
same Runnable. Its optimistic result default is changed to failure so an
exception or failed startup check cannot accidentally authorize a key.
"""
import argparse
import re
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument("--decoded", required=True, type=Path)
a = p.parse_args()

login = a.decoded / "smali/i.smali"
verifier = a.decoded / "smali/com/brmods/runtimecontrol/ApiKeyVerifier.smali"
manifest = a.decoded / "AndroidManifest.xml"

source = login.read_text(encoding="utf-8")
legacy = "n08fd93d3a6af2231e86283e7(Landroid/content/Context;[C)I"
api_call = "ApiKeyVerifier;->verify([C)Z"

if source.count(legacy) != 1:
    raise SystemExit("Expected exactly one legacy native user-key call in login flow")
if api_call in source or ":brroot_api_invalid" in source:
    raise SystemExit("API patch already exists; refusing to patch twice")

# Scope every edit to the Runnable.run() method and its login switch branch.
method_start = source.find(".method public final run()V")
if method_start < 0:
    raise SystemExit("Expected Runnable.run() method was not found")
method_end = source.find(".end method", method_start)
if method_end < 0:
    raise SystemExit("Runnable.run() method boundary is missing")
method = source[method_start:method_end]

branch_start = method.find(":pswitch_0")
if branch_start < 0:
    raise SystemExit("Expected login branch :pswitch_0 was not found")
branch = method[branch_start:]
call_pos = branch.find(legacy)
if call_pos < 0:
    raise SystemExit("Legacy key call is not inside the expected login branch")

# Confirm both original protections execute before user-key verification.
before_call = branch[:call_pos]
integrity_call = "Le;->b(Landroid/content/Context;Z)Z"
root_call = "Ly;->a(Landroid/content/Context;)Z"
if integrity_call not in before_call or root_call not in before_call:
    raise SystemExit("Startup integrity/root-environment checks are not in the expected login path")

# The original login branch starts with result=14. Make that exact prologue
# default fail-closed; do not search an arbitrary number of lines or touch
# any other method/check.
try_start = branch.find(":try_start_1")
if try_start < 0:
    raise SystemExit("Expected protected login-check region is missing")
prologue = branch[:try_start]
default = "const/16 v2, 0xe"
if prologue.count(default) != 1:
    raise SystemExit("Expected one login-result default before :try_start_1")
prologue = prologue.replace(default, "const/4 v2, 0x0", 1)
branch = prologue + branch[try_start:]

# Re-find the legacy call after the prologue replacement and replace only
# the native key-verification operation, preserving surrounding checks.
call_pos = branch.find(legacy)
lines = branch.splitlines(keepends=True)
call_indexes = [i for i, line in enumerate(lines) if legacy in line]
if len(call_indexes) != 1:
    raise SystemExit("Could not uniquely locate the legacy native key call")
start = call_indexes[0]
indent = lines[start][:len(lines[start]) - len(lines[start].lstrip())]

move_result = next((i for i in range(start + 1, min(start + 12, len(lines)))
                    if re.search(r"\\bmove-result v2\\b", lines[i])), None)
if move_result is None:
    raise SystemExit("Could not find the legacy key-check result register")
goto = next((i for i in range(move_result + 1, min(move_result + 8, len(lines)))
             if "goto :goto_1" in lines[i]), None)
if goto is None:
    raise SystemExit("Could not find the login continuation after the legacy key check")

replacement = [
    f"{indent}invoke-static {{v1}}, Lcom/brmods/runtimecontrol/ApiKeyVerifier;->verify([C)Z\\n",
    f"{indent}move-result v4\\n",
    f"{indent}if-eqz v4, :brroot_api_invalid\\n",
    f"{indent}const/16 v2, 0xe\\n",
    f"{indent}goto :goto_1\\n",
    f"{indent}:brroot_api_invalid\\n",
    f"{indent}const/4 v2, 0x0\\n",
    f"{indent}goto :goto_1\\n",
]
lines[start:goto + 1] = replacement
patched_branch = "".join(lines)

# Postconditions: protections, key clearing, and fallback remain; success 14
# may occur only after the API returns true.
if legacy in patched_branch or api_call not in patched_branch:
    raise SystemExit("Legacy call replacement did not complete")
if integrity_call not in patched_branch or root_call not in patched_branch:
    raise SystemExit("A startup protection call was unexpectedly changed")
if "Arrays;->fill([CC)V" not in patched_branch:
    raise SystemExit("Original entered-key clearing operation is missing")
if patched_branch.count(default) != 1:
    raise SystemExit("Expected exactly one success code, in the API-success branch")
api_pos = patched_branch.find(api_call)
if patched_branch.find(default) < api_pos:
    raise SystemExit("Optimistic success default remains before API verification")
if "const/4 v2, 0x0" not in patched_branch[:api_pos]:
    raise SystemExit("Fail-closed login default was not installed")

patched = source[:method_start] + method[:branch_start] + patched_branch + source[method_end:]

manifest_text = manifest.read_text(encoding="utf-8")
if "android.permission.INTERNET" not in manifest_text:
    raise SystemExit("INTERNET permission is missing from AndroidManifest.xml")
if not verifier.is_file():
    raise SystemExit("ApiKeyVerifier.smali is missing")

login.write_text(patched, encoding="utf-8")
print("PASS: only the legacy user-key call was replaced; startup integrity/root checks and key clearing remain.")
