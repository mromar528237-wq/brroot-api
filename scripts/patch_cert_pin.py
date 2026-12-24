#!/usr/bin/env python3
import argparse
import base64
import hashlib
from pathlib import Path

OLD = "3QnHQ/P3t2nLM0XzLJx5jkk+IHghJ9PyWMToB+H5ie0="
p = argparse.ArgumentParser()
p.add_argument("--decoded", required=True, type=Path)
p.add_argument("--cert-der", required=True, type=Path)
a = p.parse_args()
path = a.decoded / "smali/e.smali"
text = path.read_text(encoding="utf-8")
if text.count(OLD) != 1:
    raise SystemExit("Expected original signing certificate pin exactly once")
pin = base64.b64encode(hashlib.sha256(a.cert_der.read_bytes()).digest()).decode("ascii")
path.write_text(text.replace(OLD, pin), encoding="utf-8")
print("Updated embedded signing certificate pin.")
