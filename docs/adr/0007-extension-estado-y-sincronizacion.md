# ADR 0007 — Extensión: estado local, sesión y sincronización

- **Estado:** aceptado
- **Fecha:** 2026-10-07

## Decisión
- **Estado optimista en `chrome.storage`:** toda acción (iniciar, parar, editar, borrar) se aplica primero al estado local (`currentEntry`, `today`) y se encola en `outbox`. El service worker puede morir en cualquier momento, así que no guarda nada en memoria salvo candados de corta vida.
- **Lógica pura y probada aparte:** `src/lib/timer-state.ts` (cambios locales) y `src/lib/queue.ts` (backoff y fusión de la respuesta del servidor) no tocan storage ni reloj.
- **Una sola cola, vaciada por el background:** `POST /sync/batch` con hasta 200 operaciones en orden. La respuesta canónica reemplaza la copia local; un error permanente deja la entrada con el error visible; errores de red o 5xx reintentan con backoff 1, 2, 5 y 10 min. Mientras haya operaciones pendientes no se pisa el estado local con el del servidor.
- **El refresh del token lo hace solo el background:** los refresh tokens son de un solo uso y la reutilización revoca la sesión, así que popup, panel y opciones piden el token al background (`GET_ACCESS_TOKEN`), que comparte una única petición de refresh entre llamadas concurrentes.
- **Cliente tipado con `openapi-fetch`:** dependencia pequeña (sin dependencias propias) que usa los tipos que ya generamos del OpenAPI; evita escribir a mano un cliente por endpoint. Vive en `packages/shared` y la usarán también la web y el content script.
- **UUIDv7 en el cliente** (`packages/shared/src/uuid.ts`) para entradas y operaciones creadas sin conexión.
- **Permiso de host bajo demanda:** el onboarding pide `optional_host_permissions` solo para el origen del servidor configurado, dentro del clic del usuario.
- **Badge ámbar** con `h:mm` y el ícono «activo» mientras corre un timer; se actualiza con la alarma de 1 minuto y al cambiar `currentEntry`.
