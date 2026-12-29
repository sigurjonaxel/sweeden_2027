#!/usr/bin/env python3
"""
Dulkóðar alla Svíþjóðarsíðuna (page_source.html) með fjölskyldu-PIN
og skrifar læsta index.html fyrir GitHub Pages.

- page_source.html er ókóðaða frumgerðin. Hún á ALDREI að fara á GitHub
  (hún er í .gitignore).
- PIN er lesið úr FAMILY_PIN umhverfisbreytu eða .env skrá, aldrei úr kóða.
- Dulkóðun: AES-256-GCM, lykill með PBKDF2-HMAC-SHA256 (600.000 ítranir).
- index.html sem verður til inniheldur aðeins PIN-innskráningu og
  dulkóðað efni; vafrinn afkóðar með WebCrypto þegar rétt PIN er slegið inn.

Keyrsla:  FAMILY_PIN=xxxx python3 encrypt_page.py
"""
import os
import base64
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives import hashes

SOURCE = "page_source.html"
OUTPUT = "index.html"
ITERATIONS = 600_000

SHELL = """<!DOCTYPE html>
<html lang="is">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<meta name="robots" content="noindex, nofollow" />
<title>Svíþjóðarferð 2027</title>
<style>
  body { font-family: system-ui, sans-serif; background: #0f172a; color: #f8fafc;
         display: flex; align-items: center; justify-content: center;
         min-height: 100vh; margin: 0; padding: 20px; box-sizing: border-box; }
  .box { background: #fff; color: #0f172a; border-radius: 20px; max-width: 420px;
         width: 100%; padding: 36px 28px; text-align: center;
         box-shadow: 0 10px 15px -3px rgb(0 0 0 / 0.1); }
  .icon { font-size: 3rem; margin-bottom: 12px; }
  h1 { font-size: 1.5rem; margin: 0 0 8px; }
  p { color: #475569; margin: 0 0 20px; }
  input { width: 100%; box-sizing: border-box; font-size: 1.4rem; text-align: center;
          letter-spacing: 0.4em; padding: 14px; border: 2px solid #cbd5e1;
          border-radius: 12px; margin-bottom: 14px; }
  input:focus { outline: none; border-color: #0284c7; }
  button { width: 100%; font-size: 1rem; font-weight: 700; padding: 14px;
           border: 0; border-radius: 12px; background: #0284c7; color: #fff; cursor: pointer; }
  button:disabled { opacity: 0.6; }
  .err { color: #dc2626; font-weight: 600; margin-top: 12px; display: none; }
</style>
</head>
<body>
<div class="box">
  <div class="icon">🔒</div>
  <h1>Svíþjóðarferð 2027</h1>
  <p>Þessi síða er dulkóðuð með AES-256. Sláðu inn fjölskyldu-PIN til að opna hana:</p>
  <input type="password" id="pin" inputmode="numeric" autocomplete="off"
         placeholder="••••" maxlength="32" autofocus
         onkeydown="if(event.key==='Enter') unlock()">
  <button id="btn" onclick="unlock()">Opna &amp; afkóða síðu 🔓</button>
  <div class="err" id="err">Rangt PIN-númer. Reyndu aftur.</div>
</div>
<script>
const SALT = "__SALT__";
const IV = "__IV__";
const DATA = "__DATA__";
const ITERATIONS = __ITERATIONS__;
function b64(s) {
  const bin = atob(s);
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  return bytes;
}
async function unlock() {
  const pin = document.getElementById("pin").value.trim();
  if (!pin) return;
  const btn = document.getElementById("btn");
  btn.disabled = true;
  try {
    const enc = new TextEncoder();
    const keyMaterial = await crypto.subtle.importKey(
      "raw", enc.encode(pin), "PBKDF2", false, ["deriveKey"]);
    const key = await crypto.subtle.deriveKey(
      { name: "PBKDF2", salt: b64(SALT), iterations: ITERATIONS, hash: "SHA-256" },
      keyMaterial, { name: "AES-GCM", length: 256 }, false, ["decrypt"]);
    const plain = await crypto.subtle.decrypt(
      { name: "AES-GCM", iv: b64(IV) }, key, b64(DATA));
    const html = new TextDecoder().decode(plain);
    sessionStorage.setItem("family_pin", pin);
    document.open();
    document.write(html);
    document.close();
  } catch (e) {
    document.getElementById("err").style.display = "block";
    btn.disabled = false;
  }
}
</script>
</body>
</html>
"""


def get_pin() -> str:
    pin = os.environ.get("FAMILY_PIN")
    if pin:
        return pin.strip()
    if os.path.exists(".env"):
        with open(".env", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line.startswith("FAMILY_PIN="):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise SystemExit("FAMILY_PIN vantar: settu FAMILY_PIN umhverfisbreytu eða .env skrá.")


def main() -> None:
    pin = get_pin()
    with open(SOURCE, "rb") as f:
        plaintext = f.read()

    salt = os.urandom(16)
    iv = os.urandom(12)
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(), length=32, salt=salt, iterations=ITERATIONS
    )
    key = kdf.derive(pin.encode("utf-8"))
    ciphertext = AESGCM(key).encrypt(iv, plaintext, None)

    html = (
        SHELL.replace("__SALT__", base64.b64encode(salt).decode())
        .replace("__IV__", base64.b64encode(iv).decode())
        .replace("__DATA__", base64.b64encode(ciphertext).decode())
        .replace("__ITERATIONS__", str(ITERATIONS))
    )
    with open(OUTPUT, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"✅ {OUTPUT} dulkóðuð ({len(plaintext)} bæti -> {len(html)} bæti).")
    print("⚠️  Gakktu úr skugga um að page_source.html fari ALDREI á GitHub.")


if __name__ == "__main__":
    main()
