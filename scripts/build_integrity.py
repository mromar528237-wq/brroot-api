#!/usr/bin/env python3
import argparse, base64, hashlib, hmac, json, os, re, struct, zipfile
from pathlib import Path
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.serialization import pkcs12

OUTER_MAGIC=b"BRMETA2\x00"
INNER_MAGIC=b"BRSEAL1\x00"
DOMAIN=b"BRMODS/integrity/BRMETA2/AES-256-GCM"
SIG_RE=re.compile(r"META-INF/(?:MANIFEST\.MF|[A-Z0-9_-]{1,8}\.(?:SF|RSA|DSA|EC))")

def arr(text,label):
    m=re.search(rf":{label}\s+\.array-data 1(.*?)\.end array-data",text,re.S)
    if not m: raise RuntimeError("Missing derivation array "+label)
    vals=[]
    for token in re.findall(r"(-?0x[0-9a-fA-F]+)t",m.group(1)):
        x=int(token,16); x=x-256 if x>127 else x; vals.append(x&255)
    out=bytes(vals)
    if len(out)!=32: raise RuntimeError("Invalid derivation array "+label)
    return out

def derive(native, smali):
    t=(smali/"e.smali").read_text(encoding="utf-8")
    a,b,c=(arr(t,"array_"+str(i)) for i in range(3))
    seed=bytes(a[c[i]]^b[i] for i in range(32))
    prk=hmac.new(hashlib.sha256(native).digest(),seed,hashlib.sha256).digest()
    return hmac.new(prk,DOMAIN+b"\x01",hashlib.sha256).digest()

def decrypt(blob,key):
    if len(blob)<=40 or blob[:8]!=OUTER_MAGIC: raise RuntimeError("Invalid original BRMETA2 asset")
    n=struct.unpack("<I",blob[8:12])[0]
    if n!=len(blob)-40: raise RuntimeError("Original BRMETA2 length mismatch")
    return AESGCM(key).decrypt(blob[12:24],blob[24:],blob[:24])

def make_files(apk):
    files=[]
    with zipfile.ZipFile(apk) as z:
        seen=set()
        for i in z.infolist():
            name=i.filename
            if name in seen: raise RuntimeError("Duplicate APK entry "+name)
            seen.add(name)
            if i.is_dir() or name=="assets/brmods.integrity" or SIG_RE.fullmatch(name): continue
            if "\\" in name or "\x00" in name or any(p in ("",".","..") for p in name.split("/")):
                raise RuntimeError("Unsafe APK entry "+repr(name))
            data=z.read(i)
            files.append({"path":name,"size":len(data),"sha256":hashlib.sha256(data).hexdigest()})
    required={x["path"] for x in files}
    for n in ("AndroidManifest.xml","classes.dex","lib/arm64-v8a/libruntime_client.so"):
        if n not in required: raise RuntimeError("Missing required APK entry "+n)
    if not files or len(files)>512: raise RuntimeError("Invalid integrity entry count")
    return files


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--decoded",required=True,type=Path)
    p.add_argument("--unsigned-apk",required=True,type=Path)
    p.add_argument("--keystore",required=True,type=Path)
    p.add_argument("--keystore-password",required=True)
    p.add_argument("--cert-der",required=True,type=Path)
    a=p.parse_args()
    asset=a.decoded/"assets/brmods.integrity"
    smali=a.decoded/"smali"
    native=zipfile.ZipFile(a.unsigned_apk).read("lib/arm64-v8a/libruntime_client.so")
    key=derive(native,smali)
    orig=decrypt(asset.read_bytes(),key)
    if orig[:8]!=INNER_MAGIC: raise RuntimeError("Invalid BRSEAL1 payload")
    n=struct.unpack("<I",orig[8:12])[0]
    if n!=len(orig)-268: raise RuntimeError("BRSEAL1 length mismatch")
    obj=json.loads(orig[12:12+n].decode("utf-8"))
    if obj.get("package")!="com.brmods.runtimecontrol" or obj.get("client_version")!="1.6":
        raise RuntimeError("Unexpected package/version metadata")
    cert_der=a.cert_der.read_bytes()
    pin=base64.b64encode(hashlib.sha256(cert_der).digest()).decode("ascii")
    e=(smali/"e.smali").read_text(encoding="utf-8")
    if e.count(pin)!=1: raise RuntimeError("Embedded certificate pin mismatch")
    private,cert,_=pkcs12.load_key_and_certificates(a.keystore.read_bytes(),a.keystore_password.encode())
    if private is None or cert is None or cert.public_bytes(serialization.Encoding.DER)!=cert_der:
        raise RuntimeError("Keystore certificate mismatch")
    obj["files"]=make_files(a.unsigned_apk)
    body=json.dumps(obj,ensure_ascii=True,separators=(",",":")).encode()
    if not body or len(body)>0x20000: raise RuntimeError("Integrity JSON outside supported size")
    sig=private.sign(body,padding.PKCS1v15(),hashes.SHA256())
    if len(sig)!=256: raise RuntimeError("Unexpected RSA signature length")
    inner=INNER_MAGIC+struct.pack("<I",len(body))+body+sig
    nonce=os.urandom(12)
    header=OUTER_MAGIC+struct.pack("<I",len(inner))+nonce
    blob=header+AESGCM(key).encrypt(nonce,inner,header)
    if len(blob)-40!=len(inner) or decrypt(blob,key)!=inner: raise RuntimeError("BRMETA2 self-check failed")
    cert.public_key().verify(sig,body,padding.PKCS1v15(),hashes.SHA256())
    asset.write_bytes(blob)
    print(f"Integrity regenerated: {len(blob)} bytes, {len(obj['files'])} files; cert pin updated.")
    

if __name__ == "__main__":
    main()
