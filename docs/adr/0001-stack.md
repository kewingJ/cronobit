# ADR 0001 — Stack y estructura del repositorio

- **Estado:** aceptado
- **Fecha:** 2026-10-06

## Contexto
Cronobit es un time tracker para equipos de desarrollo cuyo cliente principal es una extensión de Chrome (MV3), con backend propio autoalojable y sincronización de worklogs con Jira Cloud. Primero lo usa un equipo pequeño y después se publica como código abierto. Se necesita un stack conocido, con buen soporte a largo plazo, que se pueda levantar con `docker compose up` y un `.env`.

## Decisión

### Estructura
- Monorepo en la raíz de este repositorio (no en una subcarpeta), con **pnpm workspaces** para el código JS/TS (`extension`, `web`, `packages/*`) y un proyecto Python independiente en `backend/`.
- `packages/ui`: tokens CSS y componentes React compartidos por la extensión y la web.
- `packages/shared`: tipos TypeScript generados del OpenAPI del backend y utilidades de tiempo.

### Versiones base (octubre 2026)
| Pieza | Versión | Notas |
|---|---|---|
| Node.js | 22 LTS | En desarrollo (`.nvmrc`) y en las imágenes (`node:22-alpine`). Node 20 dejó de tener soporte en abril de 2026. |
| pnpm | 10.x | Fijado con `packageManager` en `package.json`; se activa con `corepack enable`. |
| TypeScript | 6.0.x | TypeScript 7 (compilador nativo) aún no es compatible con `typescript-eslint`; se revisará cuando lo sea. |
| React | 19 | Reemplaza a React 18 indicado inicialmente: 19 es la versión estable con soporte activo y todo el stack lo admite. |
| Vite | 8 | Web app. |
| WXT | 0.21 | Framework de la extensión MV3. |
| Tailwind CSS | 4 | Configuración en CSS (`@theme`). El "preset" compartido es una hoja CSS en `packages/ui` que mapea los tokens a utilidades de Tailwind. |
| TanStack Query / Router | 5 / 1 | |
| Vitest | 5 | Tests unitarios de frontend. |
| ESLint | 10 (flat config) | Con `typescript-eslint` 8 y Prettier 3. |
| Python | 3.12 | Backend. |
| uv | ≥ 0.12 | Gestor de dependencias Python; lockfile `backend/uv.lock`. También se usa en el Dockerfile. |
| FastAPI | 0.142 | Con Pydantic v2 y `pydantic-settings`. |
| SQLAlchemy | 2.1 (async) + asyncpg | Migraciones con Alembic. |
| PostgreSQL | 16 | Imagen `postgres:16-alpine`. |
| Calidad Python | ruff, mypy (`--strict` en `app/`), pytest + pytest-asyncio + testcontainers | |

### Decisiones puntuales
- **UUIDv7:** Python 3.12 no incluye `uuid.uuid7`; se usa `uuid-utils` (pequeña, mantenida, con wheels precompilados). Las entidades que crea el cliente (entradas de tiempo) llegan con su UUIDv7; el resto lo genera el backend con la misma función.
- **Rate limit del login:** se guarda en Postgres (tabla `login_attempts`), no en memoria, porque la API corre con varios workers de uvicorn. Sin Redis, como pide el MVP.
- **Admin inicial:** `python -m scripts.create_admin` (lo usa el script de instalación). `POST /api/v1/auth/bootstrap` hace lo mismo solo si no hay usuarios y está apagado por defecto (ver ADR 0010).
- **Jobs:** tabla `jobs` en Postgres + worker con `SELECT … FOR UPDATE SKIP LOCKED`.
- **Licencia:** MIT, para facilitar la adopción. No se copia código de proyectos GPL/AGPL.
- **Makefile:** compatible con GNU Make 3.81 (el de macOS), sin `.ONESHELL` ni funciones de Make 4.
- **Versiones de librerías:** se fijan después de consultar la documentación vigente; las actualizaciones mayores se registran en un ADR.

## Consecuencias
- Un solo `pnpm install` en la raíz instala todo el frontend; `uv sync` en `backend/` instala el backend.
- Quien solo quiera usar Cronobit no necesita Node ni Python: Docker compila la web, el backend y la extensión.
- Cambiar TypeScript a 7 o React a una versión mayor futura requiere un nuevo ADR.
