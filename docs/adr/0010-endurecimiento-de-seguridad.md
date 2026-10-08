# ADR 0010 — Endurecimiento de seguridad antes de abrir el repositorio

- **Estado:** aceptado
- **Fecha:** 2026-10-07

## Contexto
Antes de hacer público el repositorio se revisó todo:
- el historial completo con gitleaks y TruffleHog;
- el código con Semgrep y Bandit;
- las dependencias con `pnpm audit` y `pip-audit`;
- los workflows con actionlint y zizmor.

No se encontraron secretos ni dependencias vulnerables. Sí se encontraron puntos para endurecer.

## Decisiones
1. **Exportación CSV neutralizada.** Una celda que empieza con `=`, `+`, `-`, `@`, tabulador o retorno se exporta con un `'` delante (`safe_cell`). Sin esto, la descripción de cualquier miembro podía ejecutarse como fórmula en la hoja de cálculo de quien exporta el reporte del equipo.
2. **`POST /auth/bootstrap` apagado por defecto** (`BOOTSTRAP_API=false`). En un servidor recién expuesto a internet, cualquiera podía crearse como propietario antes que el administrador. La instalación usa `python -m scripts.create_admin` dentro del contenedor. Las pruebas y el stack de e2e lo activan.
3. **`HTTP_BIND`.** En modo `local`, Caddy escucha solo en `127.0.0.1`. Los demás modos escuchan en la red, como antes. Si el `.env` no lo define, el valor por defecto es `0.0.0.0` para no romper instalaciones existentes. La API sigue aceptando el `JWT_SECRET` de ejemplo solo en modo `local`, pero ahora lo advierte en el log al arrancar.
4. **Cabeceras de la web.**
   - `Content-Security-Policy` en la imagen web: solo recursos propios y conexión al mismo origen.
   - `Strict-Transport-Security` en Caddy: solo tiene efecto en HTTPS, es decir, en modo vps.
5. **Mensajes de la extensión según su origen.** El content script de Jira vive dentro de una página web, así que solo puede pedir `TIMER_START`, `TIMER_STOP` y `OPEN_ONBOARDING`. Los tokens, el cierre de sesión, el envío a Jira y la edición de entradas quedan para las páginas de la propia extensión (`src/lib/message-policy.ts`).
6. **Logs sin tokens.** El token de invitación viaja en la ruta (`/invitations/by-token/<token>`); el log lo reemplaza por `***`.
7. **Cadena de suministro.**
   - Las acciones de GitHub se fijan por SHA, con la versión en un comentario, y Dependabot las actualiza.
   - `persist-credentials: false` en todos los checkouts.
   - Los workflows tienen permisos mínimos.
   - El release no usa cachés, que podrían estar envenenadas, y pasa los valores del tag por variables de entorno.
   - Dependabot solo propone versiones con al menos 3 días publicadas (`cooldown`); la mayoría de las versiones maliciosas se retiran antes.
   - pnpm no acepta bajadas de confianza al publicar (`trustPolicy`) y bloquea dependencias de fuentes que no sean el registro.
   - Se probó `minimumReleaseAge` de pnpm. Se descartó porque rompe el actualizador de Dependabot, que vuelve a resolver el lockfile.
   - Para Python se probó un período de espera similar (`exclude-newer`). Se descartó porque impide resolver las versiones mínimas fijadas. Python queda cubierto por `pip-audit` en el CI y por Dependabot.

## Riesgos aceptados (revisar en la v1)
- **El refresh token de la extensión** vive en `chrome.storage.local`, que también puede leer el content script (Chrome no permite restringirlo). El content script no ejecuta código de la página y ahora tiene limitados sus mensajes.
- **En LAN sin Tailscale el tráfico va por http.** La documentación recomienda Tailscale o el modo vps para redes que no sean de confianza.
- **Rotación estricta del refresh token.** Si la página se recarga justo durante una renovación, la sesión se cierra. Es seguro, pero incómodo; un período de gracia corto queda para la v1.
- **Rate limit del login** por IP + email. No hay un límite global por IP.
- **El contenedor que compila la extensión corre como root.** Lo hace para entregar los archivos con el dueño correcto; es una herramienta local, no se despliega.
