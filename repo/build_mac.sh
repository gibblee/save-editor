#!/bin/bash
# 16/12 : l'app Mac complete (fenetre native, Python embarque, editeur, Save Garage) se fabrique avec tools/build_mac.py.
# L'ancien paquet PyInstaller ne contenait ni tools/ ni hashdb/, dont l'editeur a besoin.
# Usage : ./build_mac.sh [--arch arm64|x86_64] [--sign "Developer ID Application: ..."] [--notary-profile NOM]
set -euo pipefail
cd "$(dirname "$0")/.."
exec "${PYTHON:-python3}" tools/build_mac.py "$@"
