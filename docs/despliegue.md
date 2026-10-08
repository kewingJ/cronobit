# Despliegue de Cronobit

Cronobit funciona en un solo servidor con Docker. El mismo código sirve para cuatro modos; solo cambia el `.env`.

| Modo | Para quién | URL típica |
|---|---|---|
| `local` | Probar en tu computadora | `http://localhost` |
| `lan` | Equipo en la misma oficina | `http://192.168.1.50` |
| `tailscale` | Equipo en casas distintas | `http://100.x.y.z` o `http://servidor.tu-tailnet.ts.net` |
| `vps` | Servidor en internet | `https://cronobit.midominio.com` |

## Requisitos
- Docker y Docker Compose v2 ([instalar](https://docs.docker.com/get-docker/)). En Windows y macOS, Docker Desktop.
- ~1 GB de RAM libre y ~2 GB de disco.
- No hace falta Node ni Python: Docker compila la web, la API y la extensión.

## Instalación en 3 pasos
1. **Servidor:** en la carpeta del proyecto ejecuta
   - Linux/macOS: `./scripts/setup.sh`
   - Windows: `powershell -ExecutionPolicy Bypass -File scripts\setup.ps1`

   El script verifica Docker, pregunta el modo, crea `.env` con secretos aleatorios, levanta los servicios, compila la extensión y crea el administrador inicial.
2. **Extensión** (una vez por computadora): `chrome://extensions` → activa **Modo de desarrollador** → **Cargar descomprimida** → elige la carpeta `dist-extension`.
3. **Conectar:** en la bienvenida de la extensión escribe la URL del servidor que mostró el script e inicia sesión.

> **Docker no puede instalar la extensión en Chrome.** Ese paso siempre es manual y solo se hace una vez. Más adelante se podrá instalar desde la Chrome Web Store.

Si el puerto 80 ya está ocupado, el script propone otro (p. ej. `8080`) y lo incluye en la URL.

## Servicios
| Servicio | Qué hace |
|---|---|
| `db` | PostgreSQL 16 (volumen `pgdata`) |
| `api` | API FastAPI; aplica migraciones al arrancar |
| `worker` | Tareas en segundo plano (envío a Jira, limpieza) |
| `web` | Archivos de la web app |
| `caddy` | Puerta de entrada: `/api/*` → api, resto → web; HTTPS en modo vps |
| `extension-build` | Compila la extensión en `./dist-extension` (solo bajo demanda) |

## Modo por modo

### local
No requiere nada más. URL: `http://localhost` (o `http://localhost:PUERTO`). Solo responde en esta computadora (`HTTP_BIND=127.0.0.1`): para que otros se conecten, usa el modo lan o tailscale.

### lan (oficina)
1. Ejecuta el script en la computadora que hará de servidor y elige `lan`. El script detecta la IP; confírmala.
2. **Fija la IP** de esa computadora (reserva DHCP en el router o IP estática). Si cambia, hay que actualizar `PUBLIC_URL` y `CORS_ORIGINS` en `.env` y reiniciar (`docker compose up -d`).
3. Abre el puerto HTTP (80 o el elegido) en el firewall:
   - Windows: *Firewall de Windows Defender → Reglas de entrada → Nueva regla → Puerto TCP 80*.
   - macOS: *Configuración → Red → Firewall*: permite las conexiones entrantes de Docker.
   - Linux (ufw): `sudo ufw allow 80/tcp`.
4. Los compañeros cargan la extensión y usan `http://IP-DEL-SERVIDOR`.
5. La computadora servidor debe estar encendida mientras el equipo trabaja. Si está apagada, la extensión guarda el tiempo y lo sincroniza cuando el servidor vuelve.

### tailscale (equipo remoto)
1. Instala [Tailscale](https://tailscale.com/download) en el servidor y en cada computadora del equipo, con la misma cuenta u organización.
2. Ejecuta el script y elige `tailscale`. Si Tailscale está instalado, el script propone la IP `100.x.y.z`; también puedes usar el nombre MagicDNS.
3. El tráfico va cifrado por Tailscale, así que HTTP es suficiente dentro de la red privada.

### vps (internet con dominio)
1. Crea un registro DNS `A` (y `AAAA` si aplica) que apunte el dominio a la IP del VPS.
2. Abre los puertos 22, 80 y 443 en el firewall del proveedor y del sistema (`sudo ufw allow 22,80,443/tcp`).
3. Ejecuta el script y elige `vps`. Escribe el dominio. El script pone `CADDY_SITE_ADDRESS` = dominio y activa `docker-compose.vps.yml` (puerto 443) mediante `COMPOSE_FILE` en `.env`.
4. Caddy obtiene y renueva el certificado HTTPS automáticamente. URL: `https://cronobit.midominio.com`.
5. Programa copias de seguridad de la base de datos (ver «Copia de seguridad» más abajo), por ejemplo con un `cron` diario.

## Operación diaria
```bash
docker compose ps              # estado de los servicios
docker compose logs -f api     # logs de la API
docker compose down            # detener (los datos quedan en el volumen pgdata)
docker compose up -d           # volver a levantar
```
### Actualizar
- **Si compilas desde el código** (lo que hace `setup.sh`): `git pull` y luego `docker compose up -d --build`.
- **Si usas las imágenes publicadas:** cambia `CRONOBIT_VERSION` en `.env` y luego ejecuta `docker compose pull && docker compose up -d`.

En los dos casos, las migraciones de la base de datos se aplican solas al arrancar la API. Antes de actualizar, haz una copia de seguridad (abajo). Revisa también el [CHANGELOG](../CHANGELOG.md) y vuelve a cargar la extensión nueva en Chrome: en `chrome://extensions`, el botón ↻.

### Copia de seguridad
```bash
docker compose exec db pg_dump -U cronobit -Fc cronobit > cronobit-$(date +%F).dump
# restaurar en una instalación vacía:
docker compose exec -T db pg_restore -U cronobit -d cronobit --clean < cronobit-AAAA-MM-DD.dump
```
Guarda también el `.env`. Sin la `ENCRYPTION_KEY` no se pueden leer las conexiones de Jira guardadas: habría que volver a conectarlas.

## Instalar con las imágenes publicadas (sin compilar)
Cada versión publica las imágenes `ghcr.io/kewingj/cronobit-api` y `ghcr.io/kewingj/cronobit-web` (para amd64 y arm64) y el zip de la extensión en [Releases](https://github.com/kewingJ/cronobit/releases). Así el servidor no tiene que compilar nada, lo que conviene en un VPS pequeño o en una Raspberry Pi.

1. Ejecuta `./scripts/setup.sh` una vez para crear el `.env` con sus secretos. Si ya lo tienes, sáltate este paso.
2. En `.env`, agrega:
   ```env
   COMPOSE_FILE=docker-compose.prod.yml
   CRONOBIT_VERSION=0.1.0
   ```
   En modo vps usa `COMPOSE_FILE=docker-compose.prod.yml:docker-compose.vps.yml` (en Windows, separado con `;`).
3. Ejecuta `docker compose pull && docker compose up -d`.
4. Descarga `cronobit-extension-vX.Y.Z.zip` de la release, descomprímelo y cárgalo en Chrome con **Cargar descomprimida**.

`CRONOBIT_IMAGE_PREFIX` permite usar las imágenes de un fork, por ejemplo `ghcr.io/tu-usuario`.

## Variables de entorno (`.env`)
| Variable | Descripción |
|---|---|
| `APP_MODE` | `local`, `lan`, `tailscale` o `vps` |
| `PUBLIC_URL` | URL pública del servidor, sin `/` final |
| `CADDY_SITE_ADDRESS` | `:80`, o el dominio en modo vps |
| `HTTP_PORT` | Puerto HTTP publicado (80 por defecto) |
| `HTTP_BIND` | `127.0.0.1` = solo esta computadora (modo local); `0.0.0.0` = la red (lan, tailscale, vps) |
| `COMPOSE_FILE` | vps: `docker-compose.yml:docker-compose.vps.yml`; imágenes publicadas: `docker-compose.prod.yml` (en Windows separado con `;`) |
| `CRONOBIT_VERSION` | Con imágenes publicadas: la versión a usar (p. ej. `0.1.0`; por defecto `latest`) |
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | Base de datos |
| `JWT_SECRET` | Firma de sesiones. Fuera de `local` debe tener ≥ 32 caracteres y no ser el de ejemplo |
| `ENCRYPTION_KEY` | Clave Fernet para cifrar credenciales de Jira |
| `CORS_ORIGINS` | Orígenes permitidos, separados por coma |
| `EXTENSION_ID` | ID fijo de la extensión (`cncnjdjhogkececkmjobdpnmaijglljd`); permite sus peticiones por CORS |
| `TZ_DEFAULT` | Zona horaria por defecto (p. ej. `America/Managua`) |
| `BOOTSTRAP_API` | `false` por defecto. Con `true`, `POST /api/v1/auth/bootstrap` crea el primer administrador (solo para pruebas automatizadas) |
| `SMTP_*` | Opcional: correo para invitaciones y reportes |
| `JIRA_OAUTH_CLIENT_ID/SECRET` | Opcional: OAuth de Jira |

## Llave de la extensión (ID fijo)
El ID de una extensión cargada «descomprimida» depende de su clave pública. Para que sea el mismo en todas las computadoras (y `EXTENSION_ID` se conozca de antemano), la clave pública está en `extension/extension-key.pub` y WXT la pone en el manifest.

- Se generó **una sola vez** con `./scripts/extension-key.sh`. Si se vuelve a ejecutar, no la reemplaza.
- La clave privada (`~/.cronobit/extension-key.pem`) **no está en el repositorio**. Solo se necesita para empaquetar o publicar en la Chrome Web Store: guárdala en un lugar seguro (gestor de contraseñas o bóveda del equipo).
- ID resultante: `cncnjdjhogkececkmjobdpnmaijglljd`.

## Desarrollo
```bash
make install   # dependencias locales (pnpm + uv)
make dev       # db + api + worker con recarga (API en http://localhost:8000/api/v1/docs)
corepack pnpm --filter @cronobit/web dev   # web con Vite (proxy de /api a :8000)
make test      # todos los tests
make lint      # ruff, mypy, eslint, prettier, tsc
make e2e       # pruebas de punta a punta (web + extensión) en un stack aparte en :8091
make e2e-down  # borra ese stack y sus datos
```
La primera vez, instala el Chromium de Playwright: `corepack pnpm --filter @cronobit/e2e exec playwright install chromium`.
En desarrollo Postgres queda expuesto en `localhost:54320` (variable `DEV_DB_PORT`).

## Problemas frecuentes
- **"La API no arrancó":** `docker compose logs api`. Si dice `JWT_SECRET must be changed`, revisa `.env` (fuera de `local` el secreto debe ser largo y distinto al de ejemplo).
- **Puerto ocupado:** cambia `HTTP_PORT` en `.env` y actualiza `PUBLIC_URL` con el puerto.
- **Los compañeros no conectan (LAN):** prueba `http://IP/api/v1/health` desde su navegador; si no responde, revisa el firewall y que la IP no haya cambiado.
