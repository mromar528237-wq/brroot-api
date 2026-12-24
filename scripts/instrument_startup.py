#!/usr/bin/env python3
"""Add non-bypass diagnostic Logcat markers to the startup integrity gate."""
from pathlib import Path
import re, sys

root = Path(sys.argv[1])
e = root / "smali/e.smali"
h = root / "smali/h.smali"
s = e.read_text(encoding="utf-8")

# Add a tiny logger to the existing integrity class.
if ".method public static c(Ljava/lang/String;)V" not in s:
    s += """
.method public static c(Ljava/lang/String;)V
    .locals 1
    const-string v0, "BRROOT_DIAG"
    invoke-static {v0, p0}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I
    move-result v0
    return-void
.end method
"""
# Instrument only Le.b; never alter any decision or return value.
start = s.index(".method public static b(Landroid/content/Context;Z)Z")
end = s.index(".end method", start) + len(".end method")
m = s[start:end]
m = m.replace(".locals 7", ".locals 9", 1)
m = m.replace(".locals 9", '.locals 9\n\n    const-string v7, "START integrity-check"\n    invoke-static {v7}, Le;->c(Ljava/lang/String;)V', 1)
idx = 0
def mark_false(match):
    global idx
    idx += 1
    return f'const-string v7, "FAIL integrity-check branch-{idx}"\n    invoke-static {{v7}}, Le;->c(Ljava/lang/String;)V\n    return v2'
m = re.sub(r'\breturn v2\b', mark_false, m)
m = m.replace("return v4", 'const-string v7, "PASS integrity-check"\n    invoke-static {v7}, Le;->c(Ljava/lang/String;)V\n    return v4')
s = s[:start] + m + s[end:]
e.write_text(s, encoding="utf-8")

# Mark entry/exit of the background worker around the integrity call.
hs = h.read_text(encoding="utf-8")
needle = "    invoke-static {v0, v2}, Le;->b(Landroid/content/Context;Z)Z"
if needle not in hs:
    raise SystemExit("Could not find startup integrity call in h.smali")
hs = hs.replace(".locals 3", ".locals 5", 1)
hs = hs.replace(needle, '    const-string v3, "WORKER calling integrity-check"\n    invoke-static {v3}, Le;->c(Ljava/lang/String;)V\n' + needle + '\n    const-string v3, "WORKER integrity-check returned"\n    invoke-static {v3}, Le;->c(Ljava/lang/String;)V', 1)
h.write_text(hs, encoding="utf-8")
print(f"Instrumented startup integrity gate: {idx} false-return sites and one success site.")
