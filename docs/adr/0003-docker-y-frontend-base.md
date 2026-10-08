# ADR 0003 — Organización de Docker y base del frontend

- **Estado:** aceptado (la paleta y la tipografía fueron reemplazadas por [ADR 0004](0004-identidad-visual.md))
- **Fecha:** 2026-10-06

## Contexto
La Fase 0 deja listo el esqueleto que se despliega con `docker compose up` y que la extensión y la web van a extender. Varias piezas admiten más de una forma razonable de hacerse.

## Decisión

### Docker
- **`web` y `caddy` son servicios separados.** `web` es una imagen de Caddy con la build estática de la web (fallback SPA). `caddy` es la puerta de entrada: `/api/*` → `api`, resto → `web`, y HTTPS en modo vps. Así no hay volúmenes compartidos ni builds “huérfanas”.
- **Desarrollo en `docker-compose.dev.yml`**, no en `docker-compose.override.yml`. Un override se aplica solo con `docker compose up`, y los compañeros que siguen la guía terminarían con recarga y puertos de desarrollo. `make dev` incluye el archivo de desarrollo de forma explícita.
- **El puerto 443 solo en modo vps** (`docker-compose.vps.yml`, activado con `COMPOSE_FILE` en `.env`). En local/LAN/Tailscale no se usa y suele estar ocupado.
- **La API y el worker comparten imagen** (`backend/Dockerfile`), multi-stage con uv y usuario no root. `docker-entrypoint.sh` decide el rol (`api`, `api-dev`, `worker`).
- **`extension-build`** compila dentro de un contenedor Node 22 y copia el resultado a `./dist-extension`, devolviendo los archivos al usuario del host (`HOST_UID`/`HOST_GID`).

### Frontend
- **Tailwind 4 con `@theme reference`**: `packages/ui/src/theme.css` genera utilidades (`bg-accent`, `text-text-muted`…) que leen las variables de `tokens.css` sin redefinirlas. El modo oscuro solo cambia los tokens.
- **Ajustes de contraste de la paleta** (WCAG AA verificado en `tokens.test.ts`):
  - `--color-text-muted` claro pasa de `#6b7280` a `#5f6672` (el original daba 4.4:1 sobre el fondo).
  - Texto sobre coral: nuevo token `--color-accent-contrast` (azul noche/oscuro), porque blanco sobre coral da 2.8:1.
  - `--color-accent-hover` claro pasa a `#ff8466` (más claro) para conservar el contraste con texto oscuro.
  - Botón destructivo: nuevos tokens `--color-danger-strong` / `--color-danger-contrast`.
- **i18n con i18next + react-i18next** en la web y en la extensión (es/en desde el día 1). El nombre y la descripción de la extensión usan `_locales` de Chrome.
- **Router de la web en modo código** (TanStack Router sin generador de archivos) mientras haya pocas rutas.
- **Íconos generados por `scripts/generate_icons.py`** (solo biblioteca estándar de Python), reproducibles y sin herramientas de diseño.

## Consecuencias
- `make up` / `docker compose up -d` levantan el stack de producción; `make dev` el de desarrollo.
- Cualquier color nuevo de texto debe agregarse al test de contraste.
