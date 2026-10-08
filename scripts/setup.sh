#!/usr/bin/env bash
# Guided installation of Cronobit (Linux/macOS). Safe to run again: it keeps an existing .env.
# Compatible with bash 3.2 (macOS default).
set -euo pipefail

cd "$(dirname "$0")/.."

bold() { printf '\033[1m%s\033[0m\n' "$*"; }
info() { printf '  %s\n' "$*"; }
ok() { printf '\033[32m✔\033[0m %s\n' "$*"; }
warn() { printf '\033[33m!\033[0m %s\n' "$*"; }
fail() {
  printf '\033[31m✖\033[0m %s\n' "$*" >&2
  exit 1
}

ask() {
  # ask "Pregunta" "valor por defecto" -> prints the answer
  local answer
  read -r -p "  $1 [$2]: " answer
  printf '%s' "${answer:-$2}"
}

rand_hex() {
  if command -v openssl >/dev/null 2>&1; then
    openssl rand -hex "$1"
  else
    od -An -tx1 -N "$1" /dev/urandom | tr -d ' \n'
  fi
}

fernet_key() {
  # 32 random bytes, URL-safe base64 (the format Fernet expects).
  if command -v openssl >/dev/null 2>&1; then
    openssl rand -base64 32 | tr '+/' '-_'
  else
    head -c 32 /dev/urandom | base64 | tr '+/' '-_'
  fi
}

set_env() {
  # set_env KEY VALUE: replaces the KEY= line in .env, uncommenting "# KEY=" if needed.
  local tmp
  tmp="$(mktemp)"
  awk -v key="$1" -v value="$2" -F= \
    '$1 == key || $1 == "# " key { print key "=" value; next } { print }' .env >"$tmp"
  mv "$tmp" .env
}

detect_lan_ip() {
  local ip=""
  if command -v ipconfig >/dev/null 2>&1; then
    ip="$(ipconfig getifaddr en0 2>/dev/null || ipconfig getifaddr en1 2>/dev/null || true)"
  fi
  if [ -z "$ip" ] && command -v ip >/dev/null 2>&1; then
    ip="$(ip route get 1.1.1.1 2>/dev/null | awk '{for (i = 1; i < NF; i++) if ($i == "src") print $(i + 1)}' | head -n 1)"
  fi
  if [ -z "$ip" ] && command -v hostname >/dev/null 2>&1; then
    ip="$(hostname -I 2>/dev/null | awk '{print $1}' || true)"
  fi
  printf '%s' "$ip"
}

port_in_use() {
  # A successful connection means something already listens there (works for any owner).
  (echo >"/dev/tcp/127.0.0.1/$1") >/dev/null 2>&1
}

bold "Cronobit · instalación guiada"
echo

# 1. Docker -------------------------------------------------------------------------------
command -v docker >/dev/null 2>&1 ||
  fail "No encontramos Docker. Instálalo desde https://docs.docker.com/get-docker/ y vuelve a ejecutar este script."
docker compose version >/dev/null 2>&1 ||
  fail "Falta Docker Compose v2 ('docker compose'). Actualiza Docker: https://docs.docker.com/compose/install/"
docker info >/dev/null 2>&1 ||
  fail "Docker está instalado pero no está corriendo. Ábrelo (Docker Desktop) o inicia el servicio y reintenta."
ok "Docker y Docker Compose disponibles"

# 2-3. Configuration (.env) -----------------------------------------------------------------
if [ -f .env ]; then
  ok "Ya existe un archivo .env; se conserva tal cual (bórralo si quieres reconfigurar)."
else
  echo
  bold "¿Cómo se va a usar este servidor?"
  info "1) local      — solo en esta computadora"
  info "2) lan        — compañeros en la misma red de la oficina"
  info "3) tailscale  — compañeros en otras casas, vía Tailscale"
  info "4) vps        — servidor en internet con dominio y HTTPS"
  choice="$(ask "Elige una opción" "1")"
  case "$choice" in
    1 | local) mode="local" ;;
    2 | lan) mode="lan" ;;
    3 | tailscale) mode="tailscale" ;;
    4 | vps) mode="vps" ;;
    *) fail "Opción no válida: $choice" ;;
  esac

  http_port="80"
  if [ "$mode" != "vps" ] && port_in_use 80; then
    warn "El puerto 80 ya está en uso en esta computadora."
    http_port="$(ask "Puerto HTTP para Cronobit" "8080")"
  fi
  port_suffix=""
  [ "$http_port" = "80" ] || port_suffix=":$http_port"

  site_address=":80"
  case "$mode" in
    local) host="localhost" ;;
    lan) host="$(ask "IP de esta computadora en la red" "$(detect_lan_ip)")" ;;
    tailscale)
      ts_ip=""
      command -v tailscale >/dev/null 2>&1 && ts_ip="$(tailscale ip -4 2>/dev/null | head -n 1 || true)"
      host="$(ask "IP o nombre MagicDNS de Tailscale" "$ts_ip")"
      ;;
    vps)
      host="$(ask "Dominio (debe apuntar a este servidor)" "cronobit.midominio.com")"
      site_address="$host"
      ;;
  esac
  [ -n "$host" ] || fail "No pudimos determinar la dirección del servidor."

  if [ "$mode" = "vps" ]; then
    public_url="https://$host"
  else
    public_url="http://$host$port_suffix"
  fi

  cp .env.example .env
  set_env APP_MODE "$mode"
  set_env PUBLIC_URL "$public_url"
  set_env CADDY_SITE_ADDRESS "$site_address"
  set_env HTTP_PORT "$http_port"
  # local: only this computer can reach the server; other modes listen on the network.
  if [ "$mode" = "local" ]; then set_env HTTP_BIND "127.0.0.1"; else set_env HTTP_BIND "0.0.0.0"; fi
  set_env POSTGRES_PASSWORD "$(rand_hex 24)"
  set_env JWT_SECRET "$(rand_hex 32)"
  set_env ENCRYPTION_KEY "$(fernet_key)"
  set_env CORS_ORIGINS "$public_url"
  [ "$mode" = "vps" ] && set_env COMPOSE_FILE "docker-compose.yml:docker-compose.vps.yml"
  chmod 600 .env
  ok "Archivo .env creado con secretos aleatorios (modo $mode, $public_url)"
fi

public_url="$(awk -F= '$1 == "PUBLIC_URL" {print $2}' .env)"

# 4. Services -------------------------------------------------------------------------------
echo
bold "Levantando los servicios (la primera vez tarda unos minutos)…"
docker compose up -d --build

printf '  Esperando a que la API responda'
api_id="$(docker compose ps -q api)"
for _ in $(seq 1 60); do
  status="$(docker inspect --format '{{.State.Health.Status}}' "$api_id" 2>/dev/null || echo starting)"
  [ "$status" = "healthy" ] && break
  printf '.'
  sleep 2
done
echo
[ "$status" = "healthy" ] ||
  fail "La API no arrancó. Revisa los logs con: docker compose logs api"
ok "Servicios en marcha"

# 5. Extension ------------------------------------------------------------------------------
echo
if docker compose --profile tools config --services 2>/dev/null | grep -qx extension-build; then
  bold "Compilando la extensión de Chrome…"
  mkdir -p dist-extension
  HOST_UID="$(id -u)" HOST_GID="$(id -g)" \
    docker compose --profile tools run --rm --build extension-build </dev/null
  ok "Extensión lista en ./dist-extension"
else
  # docker-compose.prod.yml (published images) does not build: the zip comes with each release.
  warn "Usas las imágenes publicadas: descarga cronobit-extension-vX.Y.Z.zip de"
  info "https://github.com/kewingJ/cronobit/releases y descomprímelo en ./dist-extension"
fi

# 6. First administrator --------------------------------------------------------------------
echo
bold "Administrador inicial"
docker compose exec api python -m scripts.create_admin

# 7. Summary --------------------------------------------------------------------------------
echo
bold "¡Listo! Cronobit está funcionando."
echo
info "URL del servidor:  $public_url"
info "Web:               $public_url"
echo
bold "Cargar la extensión en Chrome (una sola vez por computadora):"
info "1. Abre chrome://extensions"
info "2. Activa el «Modo de desarrollador» (arriba a la derecha)"
info "3. Pulsa «Cargar descomprimida» y elige la carpeta:"
info "   $(pwd)/dist-extension"
info "4. En la bienvenida de la extensión escribe la URL del servidor: $public_url"
echo
warn "Docker no puede instalar la extensión en Chrome: este paso es manual y solo se hace una vez."
info "Tus compañeros cargan la misma carpeta (o el zip de la release) y usan la URL de arriba."
