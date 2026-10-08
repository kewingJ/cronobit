# Contribuir a Cronobit

¡Gracias por tu interés! Cronobit lo creó y lo mantiene [@kewingJ](https://github.com/kewingJ). Esta guía explica cómo levantar el proyecto, qué convenciones seguimos y cómo proponer un cambio.

> **English:** issues and pull requests in English are welcome too. The code is in English; docs and UI texts are in Spanish (with English translations in `i18n/en.json`).

## Antes de empezar
- Para un cambio grande (una función nueva, un cambio de arquitectura), abre primero un issue y lo conversamos. Así nadie pierde trabajo.
- Las decisiones de arquitectura están en [`docs/adr/`](docs/adr). Si tu cambio contradice una, propón un ADR nuevo en el mismo PR.
- Busca issues con la etiqueta `good first issue` si quieres un buen punto de partida.

## Entorno de desarrollo

Requisitos: Docker, Node 22 (con Corepack), [uv](https://docs.astral.sh/uv/) y GNU Make.

```bash
make install                                  # pnpm + uv
make dev                                      # db + api + worker con recarga (API en :8000)
corepack pnpm --filter @cronobit/web dev      # web con Vite en :5173
corepack pnpm --filter @cronobit/extension dev  # extensión con recarga (WXT)
```

Para cargar la extensión de desarrollo, abre `chrome://extensions` y usa **Cargar descomprimida** con la carpeta `extension/.output/chrome-mv3-dev`.

### Estructura
| Carpeta | Qué hay |
|---|---|
| `backend/` | API FastAPI, modelos, servicios, worker y migraciones (Alembic) |
| `extension/` | Extensión de Chrome (WXT, React) |
| `web/` | Web app (React, Vite, TanStack) |
| `packages/ui` | Componentes y tokens de diseño compartidos |
| `packages/shared` | Tipos generados del OpenAPI y utilidades de tiempo |
| `e2e/` | Pruebas de punta a punta con Playwright |
| `docs/` | Despliegue, Jira, privacidad y ADRs |

## Convenciones
- **Idioma:**
  - el código, los nombres, las tablas y los endpoints van en inglés;
  - los textos de la interfaz se escriben en `es.json` y en `en.json`, sin excepción;
  - los commits y la documentación van en español.
- **Commits:** [Conventional Commits](https://www.conventionalcommits.org/es/) en español, por ejemplo `feat(timer): iniciar el timer desde Jira` o `fix(sync): no duplicar entradas al reintentar`.
- **Ramas:** `feat/…`, `fix/…`, `docs/…`, creadas desde `main`.
- **API:**
  - si cambias el backend, ejecuta `make openapi` para regenerar los tipos de `packages/shared` (el CI falla si quedan desactualizados);
  - los errores llevan `code` y, si la persona debe entender el motivo, `details.reason` con su texto traducido en las apps (ver ADR 0009).
- **Diseño:** sigue [`DESIGN.md`](DESIGN.md), que es una sola identidad para la extensión y la web. Usa los componentes de `packages/ui` y los tokens, nunca colores sueltos.
- **Principios** que no se negocian (detalle en los ADRs):
  - el backend es la fuente de verdad;
  - el timer se calcula desde `started_at`, nunca vive en memoria;
  - los IDs UUIDv7 se generan en el cliente;
  - toda consulta filtra por organización;
  - los secretos de Jira viven solo en el backend.

## Antes de abrir el PR
```bash
make lint   # ruff, mypy, eslint, prettier y tsc
make test   # pytest (con PostgreSQL en contenedor) y vitest
make e2e    # si tocaste flujos de la web o de la extensión
```
- Agrega pruebas para lo nuevo y para el error que corriges.
- Si cambias algo visible, adjunta capturas en tema claro y oscuro.
- Actualiza la documentación y anota el cambio en `CHANGELOG.md`, en la sección **[Sin publicar]**.

## Cómo se revisa
- Un PR pequeño y enfocado se revisa más rápido.
- El CI tiene que pasar entero: backend, frontend, OpenAPI, build de la extensión, imágenes Docker y e2e.
- Podemos pedirte cambios. Es parte normal del proceso, no un rechazo.

## Reportar errores o pedir funciones
Usa las plantillas de [issues](https://github.com/kewingJ/cronobit/issues/new/choose). Para fallas de seguridad **no abras un issue público**: sigue [SECURITY.md](SECURITY.md).

Al participar aceptas el [Código de conducta](CODE_OF_CONDUCT.md).
