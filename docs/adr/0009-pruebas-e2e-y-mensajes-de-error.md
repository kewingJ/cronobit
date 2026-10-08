# ADR 0009 — Pruebas e2e y mensajes de error traducibles

- **Estado:** aceptado
- **Fecha:** 2026-10-07

## Contexto
La Fase 1 necesita probar de punta a punta lo que usa el equipo: la web y la extensión hablando con un servidor real. Además, varias pantallas mostraban el mensaje de error del servidor tal cual, en inglés, aunque la interfaz estuviera en español.

## Decisiones

### 1. Playwright en un paquete `e2e/` contra un stack aislado
- `scripts/e2e.sh` (o `make e2e`) levanta un stack de Docker Compose aparte: proyecto `cronobit-e2e`, puerto 8091 y valores de prueba en `e2e/stack.env`. Nunca toca los datos del stack normal.
- El primer administrador se crea en `global-setup.ts` con `POST /auth/bootstrap`. Si ya existe, se reutiliza: las pruebas se pueden repetir sobre la misma base, porque los nombres llevan un sufijo único.
- `make e2e-down` borra ese stack con sus datos.
- En CI corre un job `e2e`. Ante una falla, sube el reporte de Playwright y los logs de la API y el worker.

### 2. La extensión se prueba con un build `e2e`
- `wxt build --mode e2e` genera `.output/chrome-mv3-e2e`. Es igual al de producción, pero además declara `http://localhost/*` y `http://127.0.0.1/*` en `host_permissions`.
- Motivo: un navegador automatizado no puede aceptar el diálogo de permisos de Chrome. Con el permiso ya concedido, `permissions.request` responde que sí sin mostrar nada.
- El build normal **no cambia**: el permiso del servidor se sigue pidiendo durante el onboarding.
- Se carga en el Chromium de Playwright (`channel: "chromium"`), que permite extensiones en modo headless. Chrome y Edge oficiales ya no aceptan `--load-extension`.
- El caso «sin conexión» se simula bloqueando `/api/**` con `context.route`, que también intercepta las peticiones del service worker.
- Para la página de Jira se usa una copia mínima de su estructura (`e2e/fixtures/jira-issue.html`), servida en `https://cronobit-e2e.atlassian.net` con `route.fulfill`.

### 3. Errores con un motivo legible por máquina
- El servidor sigue respondiendo `{error: {code, message, details}}`. Donde el código solo no alcanza para explicar el problema, `details.reason` lo precisa: `last_owner`, `owner_only`, `role_too_high`, `already_member`, `other_email` y `account_fields`.
- `message` está en inglés y es para logs y para quien use la API. La web (`errorMessage`) y la extensión (`errorText`) traducen por `reason` y luego por `code`, y **nunca** muestran `message`.
- En la extensión, la cola guarda el `code` del error de sincronización, no el texto, para poder traducirlo al mostrarlo.

### 4. El botón dentro de Jira usa el idioma de la extensión
Antes usaba `chrome.i18n`, que sigue el idioma de Chrome y no la opción «Idioma» de la extensión. Ahora toma sus textos de los mismos archivos de i18n (`jiraButton`), según la preferencia guardada, y cambia en vivo al cambiarla.

## Consecuencias
- `make e2e` necesita Docker y el Chromium de Playwright (`corepack pnpm --filter @cronobit/e2e exec playwright install chromium`, una vez).
- Un error nuevo que la persona deba entender lleva su `reason` y su texto en `errors.*`, en español y en inglés.
