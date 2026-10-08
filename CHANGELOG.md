# Cambios

Todos los cambios importantes de Cronobit se anotan aquí.
El formato sigue [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y el proyecto usa [versionado semántico](https://semver.org/lang/es/).

## [Sin publicar]

## [0.1.0] - 2026-10-07

Primera versión para uso interno de equipos pequeños.

### Agregado
- **Extensión de Chrome (MV3):**
  - bienvenida para conectar la URL del servidor e iniciar sesión;
  - popup con una acción grande, Iniciar/Parar;
  - panel lateral con las pestañas «Hoy» y «Enviar a Jira»;
  - tiempo en curso en el ícono de la barra;
  - opciones: servidor, cuenta, Jira, tema e idioma.
- **Sin conexión:** los cambios se guardan en una cola y se sincronizan en orden al volver la red, sin duplicar. Si dos dispositivos editan lo mismo, gana el último cambio.
- **Jira Cloud con API token:**
  - cada persona conecta su propia cuenta, con el token cifrado en el servidor;
  - importación automática de los issues asignados;
  - botón «Iniciar» dentro de cada issue;
  - cambio de estado del issue y opción «Mover a En curso al iniciar».
- **Revisar y enviar worklogs:** el envío se hace en segundo plano. Cada entrada muestra su estado: Por enviar, Enviando, Enviado, Error u Omitido (las de menos de 1 minuto). Editar o borrar una entrada ya enviada actualiza o borra su worklog.
- **Web:**
  - semana con entradas manuales;
  - reportes resumen y detallado con gráfico por día y exportación a CSV;
  - equipo con roles e invitaciones por enlace;
  - «Enviar a Jira»;
  - ajustes de perfil y conexión con Jira.
- **Servidor:**
  - API FastAPI con PostgreSQL, multiusuario y multiorganización;
  - roles: propietario, administrador, manager y miembro;
  - un solo timer activo por persona;
  - reportes por día local que respetan el horario de verano.
- **Instalación con Docker Compose** y script guiado (`setup.sh` y `setup.ps1`) para los modos local, LAN, Tailscale y VPS con HTTPS automático.
- **Imágenes publicadas** en GitHub Container Registry (`cronobit-api` y `cronobit-web`) y `docker-compose.prod.yml` para instalar sin compilar.
- **Interfaz** en español e inglés, con tema claro, oscuro o el del sistema.
- **Pruebas:** backend con PostgreSQL real, frontend con Vitest y de punta a punta con Playwright (web y extensión).

### Seguridad
- **CSV:** el texto libre (descripciones, tareas, nombres) se exporta neutralizado, así una hoja de cálculo nunca lo ejecuta como fórmula.
- **Primer administrador:** `POST /auth/bootstrap` está apagado por defecto (`BOOTSTRAP_API`). El administrador se crea con `scripts.create_admin`.
- **Modo `local`:** solo escucha en la propia computadora (`HTTP_BIND=127.0.0.1`).
- **Web:** cabeceras `Content-Security-Policy` y `Strict-Transport-Security`.
- **Extensión:** el botón dentro de Jira solo puede iniciar y parar el timer; los tokens y el resto de acciones quedan para las páginas de la propia extensión.
- **Logs:** los tokens de invitación no se registran.
- **CI y releases:**
  - acciones fijadas por commit, credenciales de git sin persistir y releases sin cachés;
  - Dependabot activo;
  - Dependabot solo propone versiones con al menos 3 días publicadas, y pnpm rechaza paquetes cuya publicación perdió confianza.

[Sin publicar]: https://github.com/kewingJ/cronobit/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/kewingJ/cronobit/releases/tag/v0.1.0
