# ADR 0005 — API de catálogo, equipo y sesión web

- **Estado:** aceptado
- **Fecha:** 2026-10-07

## Decisión
- **Paginación por keyset** (`?cursor=…&limit=…`): orden por una columna visible (nombre o título) más el `id` UUIDv7 como desempate; el cursor es opaco (base64 de ambos valores). Estable aunque se agreguen filas. Respuesta `{items, next_cursor}`.
- **Permisos** (`app/core/permissions.py`, owner > admin > manager > member):
  - member: crea tareas y tags; ve proyectos y miembros; solo sus propias entradas.
  - manager: además crea/edita/archiva proyectos y borra tags.
  - admin: además invita, revoca invitaciones y cambia roles; no puede invitar con un rol mayor al suyo.
  - owner: además otorga o cambia el rol owner. La organización siempre conserva al menos un owner activo.
  - Un recurso de otra organización responde **404**, nunca 403.
- **Invitaciones:** token aleatorio de un solo uso, guardado como SHA-256, vigente 7 días. El enlace (`PUBLIC_URL/invite/<token>`) solo se devuelve al crearla; sin SMTP se copia y se comparte. Una invitación nueva al mismo email reemplaza a la pendiente. Aceptar:
  - con sesión iniciada: solo si el email coincide;
  - sin sesión: crea la cuenta con nombre y contraseña e inicia sesión;
  - si el email ya tiene cuenta, pide iniciar sesión primero.
- **Proyectos de Jira:** índice único parcial `(org_id, jira_project_key)` para emparejarlos automáticamente al importar issues.
- **Sesión en la web:** refresh token en cookie `httpOnly`, `SameSite=Strict`, `Path=/api/v1/auth`; la extensión sigue recibiendo los tokens en JSON.
