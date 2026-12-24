# BRRoot V1.6 — Cloudflare Key Verification

এই branch-এ মূল BRRoot V1.6 APK থেকে API-only user-key verification build করার source রাখা হয়েছে।

## Verification flow

- Login worker i.smali থেকে legacy native user-key decision সরিয়ে ApiKeyVerifier.verify([C) ডাকা হয়।
- ApiKeyVerifier.smali HTTPS POST পাঠায়:
  - URL: https://purple-frost-f998.mromar528237.workers.dev/verify
  - JSON body: {"key":"..."}
- HTTP 200 এবং JSON {"valid":true} হলে login success status 14; অন্য সব response/exception-এ reject।
- Existing app environment/authenticity checks অপরিবর্তিত।
- Android network security config system CA trust anchors ব্যবহার করে; HTTPS allowed, cleartext HTTP blocked.

## Termux build (যখন build করার সময় হবে)

একবার প্রয়োজনীয় package ইনস্টল:

```bash
pkg update -y
pkg install -y openjdk-21 apktool aapt apksigner python python-cryptography curl
```

Storage access আগে না দিয়ে থাকলে:

```bash
termux-setup-storage
```

তারপর build script চালাও:

```bash
curl -fL "https://raw.githubusercontent.com/mromar528237-wq/brroot-api/original-apk-build/scripts/build_termux.sh" -o ~/build_termux.sh
bash ~/build_termux.sh
```

Script original APK hash যাচাই করবে, API patch ও integrity regeneration করবে, persistent signing key তৈরি/পুনর্ব্যবহার করবে, তারপর signed APK Download folder-এ কপি করবে।

**Signing key ও password file হারাবে না।** একই key ছাড়া ভবিষ্যতের update install হবে না। Script এগুলো ~/brroot-api-build/signing/ এ রাখে।

**গুরুত্বপূর্ণ:** original APK-এর signing private key পাওয়া যায়নি। তাই নতুন APK নতুন certificate দিয়ে sign হবে। Android সাধারণত পুরোনো app-এর ওপর এই APK update হিসেবে install করতে দেবে না; পুরোনো app uninstall করতে হতে পারে, এতে app data মুছে যেতে পারে। আগে প্রয়োজনীয় data backup করো।

## বর্তমান পরীক্ষার অবস্থা

- Original APK SHA-256 যাচাই: PASS.
- Smali patch এবং APK rebuild: PASS.
- APK alignment/signature verification: PASS (temporary validation certificate).
- BRMETA2 AES-GCM, BRSEAL1 RSA signature, certificate pin এবং 23 packaged-file hashes: PASS.
- Live Worker unknown-key rejection: PASS (HTTP 401).
- Active/expired/inactive key logic: local D1 mock tests PASS.
- Live D1 positive/expired fixtures: SKIPPED; current Cloudflare Actions token lacks D1 write permission (API code 7403).
- Physical Android installation/login test: not yet performed.

GitHub Actions validation APK temporary signing certificate ব্যবহার করে; সেটি release APK নয় এবং install করার জন্য দেওয়া হচ্ছে না।
