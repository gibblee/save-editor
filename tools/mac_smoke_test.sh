#!/bin/bash
# 16/12 : verifie une app Mac fabriquee par tools/build_mac.py, sans PS5 ni save (lance par .github/workflows/mac-app.yml).
#   1. signature et Info.plist
#   2. le Python embarque : modules du moteur, chiffrement, HTTPS
#   3. le service Save Garage demarre avec ses donnees dans <data>/sg, pas dans ~/Library/Application Support/MoonSlot
#   4. l'app elle-meme : la fenetre demarre le moteur, sa page le contacte, confirm() y marche ; « Quitter » l'arrete ;
#      rien n'a change dans l'app
# Usage : bash tools/mac_smoke_test.sh "native/dist/arm64/GTA6 Save Editor.app" [dossier des captures]
set -euo pipefail
APP="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"
SHOTS="${2:-native/dist}"
RES="$APP/Contents/Resources"
PY="$RES/python/bin/python3"
SUPPORT="$HOME/Library/Application Support/GTA6SaveEditor"
PORT=46606
step() { echo; echo "== $*"; }
# comme l'app (native/src/main.rs) : le Python embarque ecrit son bytecode hors de l'app, sinon la signature ne tient plus
T="$(mktemp -d)"
export PYTHONPYCACHEPREFIX="$T/pycache"

step "signature"
codesign --verify --deep --strict --verbose=1 "$APP"
find "$APP" -name __pycache__ | grep -q . && { echo "__pycache__ inside the app before the test"; exit 1; }
plutil -lint "$APP/Contents/Info.plist"
file "$APP/Contents/MacOS/gta6-save-editor" "$PY"

step "Python embarque"
"$PY" - <<'EOF'
import sys, ssl, sqlite3, zlib, lzma, bz2, ctypes, hashlib, json, socket, select, uuid, zipfile, http.server, urllib.request
import cffi, cryptography
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives import hashes, hmac
c = Cipher(algorithms.AES(b'k' * 32), modes.CBC(b'i' * 16)).encryptor()
assert len(c.update(b'x' * 32) + c.finalize()) == 32
h = hmac.HMAC(b'k', hashes.SHA256()); h.update(b'x'); h.finalize()
print(sys.version.split()[0], sys.platform, ssl.OPENSSL_VERSION, 'cryptography', cryptography.__version__, 'cffi', cffi.__version__)
EOF
https() {   # 0 si la connexion TLS aboutit (une reponse HTTP d'erreur compte)
  if [ -n "$1" ]; then export SSL_CERT_FILE="$1"; else unset SSL_CERT_FILE; fi
  "$PY" -c "
import sys, urllib.request, urllib.error
try: urllib.request.urlopen('https://raw.githubusercontent.com/', timeout=20)
except urllib.error.HTTPError: pass
except Exception as e: sys.exit(str(e)[:200])"
}
if https ""; then echo "HTTPS ok without SSL_CERT_FILE"; else echo "HTTPS fails without SSL_CERT_FILE"; fi
https /etc/ssl/cert.pem && echo "HTTPS ok with SSL_CERT_FILE=/etc/ssl/cert.pem (what the app sets)"
unset SSL_CERT_FILE

step "Save Garage (service a part)"
MOON_BEFORE="$(ls -d "$HOME/Library/Application Support/MoonSlot" 2>/dev/null || true)"
"$PY" - "$RES/app" "$T/data" <<'EOF'
import os, sys, types
from pathlib import Path
sys.path.insert(0, os.path.join(sys.argv[1], 'repo', 'engine'))
import sgbridge
class Fail(Exception):
    def __init__(self, code, detail=''):
        super().__init__(code); self.code, self.detail = code, detail
b = sgbridge.Bridge(types.SimpleNamespace(DATA=Path(sys.argv[2]), Fail=Fail))
try:
    b.start()
    print('Save Garage answers on port', b.port)
except Fail as e:
    print('Save Garage failed:', e.code, e.detail)
    print((Path(sys.argv[2]) / 'sg' / 'service.log').read_text('utf-8', 'replace')[-3000:])
    raise SystemExit(1)
finally:
    b.stop()
moon = Path(sys.argv[2]) / 'sg' / 'Library' / 'Application Support' / 'MoonSlot'
assert (moon / 'config.json').is_file(), 'Save Garage config not in <data>/sg'
print('Save Garage data in', moon)
EOF
MOON_AFTER="$(ls -d "$HOME/Library/Application Support/MoonSlot" 2>/dev/null || true)"
[ "$MOON_BEFORE" = "$MOON_AFTER" ] || { echo "Save Garage wrote to the user's own MoonSlot folder"; exit 1; }

step "l'app"
rm -rf "$SUPPORT"
if curl -sf "http://127.0.0.1:$PORT/api/state" >/dev/null; then echo "port $PORT already in use"; exit 1; fi
FAIL=""
open -n --env GSE_TEST_DIALOGS=1 "$APP"      # confirm()/alert() repondent OK sans fenetre (native/src/main.rs, mac::test_dialogs)
up=""
for _ in $(seq 120); do
  if curl -sf "http://127.0.0.1:$PORT/api/state" | grep -q '"titles"'; then up=1; break; fi
  sleep 1
done
if [ -z "$up" ]; then
  echo "the engine did not start"; cat "$SUPPORT/engine.log" 2>/dev/null || true; exit 1
fi
echo "engine up"
curl -sf -o /dev/null -w "page %{http_code}, %{size_download} bytes\n" "http://127.0.0.1:$PORT/"
curl -s "http://127.0.0.1:$PORT/api/editor/data?slot=preview" | head -c 200; echo
# la fenetre ecrit « confirm=<reponse> <adresse de la page> » (mac::test_dialogs) : d'abord la page d'attente, puis l'editeur
res=""
for _ in $(seq 60); do
  res="$(cat "$SUPPORT/dialog-test.txt" 2>/dev/null || true)"
  case "$res" in *"127.0.0.1:$PORT"*) break ;; esac
  sleep 0.5
done
echo "window page: ${res:-nothing reported}"
case "$res" in *"127.0.0.1:$PORT"*) echo "the window shows the editor: ok" ;; *) echo "ERROR: the window did not load the editor page"; FAIL=1 ;; esac
case "$res" in "confirm=true "*) echo "native confirm() dialog: ok" ;; *) echo "ERROR: native confirm() dialogs are not working"; FAIL=1 ;; esac
sleep 3
mkdir -p "$SHOTS"
screencapture -x "$SHOTS/screenshot-$(uname -m).png" 2>/dev/null && echo "screenshot saved" || echo "no screenshot"
ls "$SUPPORT" "$SUPPORT/data" 2>/dev/null || true
[ -d "$SUPPORT/pycache" ] && echo "bytecode in the user folder: ok"

step "Quitter"
osascript -e 'tell application "GTA6 Save Editor" to quit' 2>&1 || echo "(quit by Apple event refused, stopping by signal)"
gone=""
for _ in $(seq 20); do
  curl -sf "http://127.0.0.1:$PORT/api/state" >/dev/null || { gone=1; break; }
  sleep 1
done
pkill -f "gta6-save-editor" 2>/dev/null || true
pkill -f "Resources/app/repo/engine/main.py" 2>/dev/null || true
[ -n "$gone" ] && echo "engine stopped with the app" || echo "WARNING: engine still running after Quit"
echo "--- engine.log"; tail -n 30 "$SUPPORT/engine.log" 2>/dev/null || true

step "l'app n'a pas change"
codesign --verify --deep --strict --verbose=4 "$APP" 2>&1 || { find "$APP" -newer "$APP/Contents/_CodeSignature/CodeResources" | head -20; exit 1; }
find "$APP" -name __pycache__ | head -3 | grep . && { echo "bytecode written inside the app"; exit 1; } || echo "nothing written inside the app"
[ -n "$gone" ] || exit 1
[ -z "$FAIL" ] || exit 1
echo; echo "SMOKE TEST PASSED"
