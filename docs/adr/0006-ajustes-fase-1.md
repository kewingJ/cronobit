# ADR 0006 — Ajustes de la Fase 1

- **Estado:** aceptado
- **Fecha:** 2026-10-07
- **Complementa:** [ADR 0005](0005-api-de-catalogo-y-equipo.md)

## Decisiones

### 1. Conexiones de Jira por usuario
Cada miembro conecta **su propia** cuenta de Jira (sitio + email + API token). En `integrations`, `user_id` es obligatorio para las conexiones de tipo API token, y los worklogs se envían con las credenciales de quien registró el tiempo: en Jira quedan a su nombre. Un miembro sin conexión puede registrar tiempo igual; sus entradas quedan como «Sin Jira» hasta que conecte la suya. Ningún miembro puede ver, usar ni borrar la conexión de otro.

### 2. Cookie de refresh en la web: `Secure` solo con https
La cookie del refresh token de la web (`cronobit_refresh`, `httpOnly`, `SameSite=Strict`, `Path=/api/v1/auth/web`) lleva el atributo `Secure` solo cuando el esquema de `PUBLIC_URL` es `https` (modo vps). En local, LAN y Tailscale se sirve por http, y un navegador descarta una cookie `Secure` en http: la sesión web no funcionaría.

### 3. Llave fija de la extensión
- La llave RSA se genera **una sola vez** con `scripts/extension-key.sh`.
- La **clave pública** (base64 DER) se versiona en `extension/extension-key.pub`, y WXT la pone como `key` en el manifest. Así el ID de la extensión es el mismo para todo el equipo y para cada build.
- El **`.pem` privado no entra al repo** (`*.pem` ya está en `.gitignore`). Solo hace falta para empaquetar o publicar en la Chrome Web Store; se guarda fuera del repositorio.
- Con el ID fijo, `EXTENSION_ID` se conoce de antemano y CORS queda configurado desde la instalación.

### 4. Paginación de entradas de tiempo
`GET /time-entries` pagina por **(started_at, id) descendente**: primero lo más reciente, con el `id` UUIDv7 como desempate. El cursor sigue siendo opaco.
