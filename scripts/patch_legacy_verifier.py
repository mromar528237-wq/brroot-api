#!/usr/bin/env python3
"""Make the external /verify API the only user-key decision point."""
import argparse, re
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument("--decoded",required=True,type=Path)
a=p.parse_args()
path=a.decoded/"smali/i.smali"
text=path.read_text(encoding="utf-8")
pattern=r"    if-eqz v3, :cond_1\n[\s\S]*?    :cond_1\n"
replacement=("    if-eqz v3, :cond_1\n\n"
             "    const/4 v2, 0x0\n\n"
             "    goto :goto_1\n\n"
             "    :cond_1\n")
text,count=re.subn(pattern,replacement,text,count=1)
if count!=1: raise SystemExit("Expected single API-success branch was not found")
if "->n08fd93d3a6af2231e86283e7(Landroid/content/Context;[C)I" in text:
    raise SystemExit("Legacy native key-verification call remains in login flow")
path.write_text(text,encoding="utf-8")
print("Legacy native key check bypassed; API response is the sole user-key decision.")
