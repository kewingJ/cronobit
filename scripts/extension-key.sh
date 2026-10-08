#!/usr/bin/env bash
# Generates the extension's RSA key ONCE so its ID is the same for every build and teammate.
#   - Public key (base64 DER) -> extension/extension-key.pub  (committed; WXT puts it in the manifest)
#   - Private key             -> ~/.cronobit/extension-key.pem (outside the repo; keep a backup:
#                                 only needed to package or publish on the Chrome Web Store)
# Prints the resulting extension ID (use it as EXTENSION_ID in .env).
set -euo pipefail

cd "$(dirname "$0")/.."
PUB=extension/extension-key.pub
PEM="${CRONOBIT_KEY_PEM:-$HOME/.cronobit/extension-key.pem}"

command -v openssl >/dev/null 2>&1 || { echo "Se necesita openssl." >&2; exit 1; }

if [ -f "$PUB" ]; then
  echo "La clave pública ya existe ($PUB); no se genera otra para no cambiar el ID."
else
  if [ ! -f "$PEM" ]; then
    mkdir -p "$(dirname "$PEM")"
    openssl genrsa 2048 2>/dev/null | openssl pkcs8 -topk8 -nocrypt -out "$PEM"
    chmod 600 "$PEM"
    echo "Clave privada creada en $PEM (guárdala en un lugar seguro, fuera del repo)."
  fi
  openssl rsa -in "$PEM" -pubout -outform DER 2>/dev/null | openssl base64 -A > "$PUB"
  echo "Clave pública escrita en $PUB"
fi

# Chrome's extension ID: first 32 hex chars of SHA-256(DER public key), mapped 0-f -> a-p.
ID=$(openssl base64 -d -A < "$PUB" | openssl dgst -sha256 -binary | xxd -p -c 256 | cut -c1-32 | tr '0-9a-f' 'a-p')
echo "EXTENSION_ID=$ID"
