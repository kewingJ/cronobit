# Privacidad

Cronobit es autoalojable: **todos los datos viven en el servidor que instala tu equipo**. Ni el proyecto ni sus autores reciben datos de ninguna instalación.

- **Sin telemetría:** no hay analítica, rastreo ni reportes de errores enviados a terceros.
- **Sin publicidad** ni venta de datos.
- **Sin código remoto:** la extensión trae todo empaquetado; las fuentes y los íconos son locales.

## Qué guarda el servidor
En PostgreSQL, en tu servidor:

| Dato | Para qué |
|---|---|
| Email, nombre, zona horaria, idioma, tema y preferencias | La cuenta y cómo se muestra todo |
| Contraseña | Solo su hash (argon2id); la contraseña nunca se guarda |
| Organizaciones, membresías, roles e invitaciones | Equipos y permisos. El token de una invitación se guarda hasheado y vence a los 7 días |
| Entradas de tiempo (inicio, fin, descripción o nota, tarea, proyecto, tags) | Lo que registras |
| Proyectos y tareas, incluidos los datos de los issues de Jira (clave, título, estado y enlace) | Asociar el tiempo a tu trabajo |
| Conexión con Jira: sitio, nombre e ID de tu cuenta de Atlassian, y tu email y API token | Enviar worklogs a tu nombre. El email y el token se guardan **cifrados** (Fernet, con `ENCRYPTION_KEY`) y nunca se devuelven a la extensión ni a la web |
| Sesiones (refresh tokens) | Mantener tu sesión. Se guardan hasheadas y rotan en cada uso |
| Intentos de inicio de sesión fallidos (IP + email y hora) | Frenar ataques de fuerza bruta. Se borran solos |

Los logs del servidor (`docker compose logs`) registran peticiones con un identificador, pero **nunca** contraseñas ni tokens.

## Qué guarda la extensión
En el almacenamiento de Chrome de tu computadora (`chrome.storage`):
- la URL de tu servidor, tu perfil (nombre, email y zona horaria) y tus preferencias de tema e idioma;
- el refresh token de tu sesión (`storage.local`) y el token de acceso de corta duración (`storage.session`, que se borra al cerrar Chrome);
- el timer en curso, las entradas del día y la cola de cambios pendientes, para funcionar sin conexión.

La extensión **no** lee el contenido de las páginas que visitas. En `*.atlassian.net` solo lee la URL y el título del issue, para mostrar el botón «Iniciar».

## Permisos de la extensión
| Permiso | Para qué |
|---|---|
| `storage` | Guardar lo descrito arriba |
| `alarms` | Actualizar el tiempo del ícono y sincronizar cada minuto |
| `sidePanel` | El panel lateral |
| `idle` | Reservado para detectar inactividad (función opcional futura) |
| `notifications` | Reservado para recordatorios (función opcional futura) |
| Acceso a `https://*.atlassian.net/*` | Mostrar el botón dentro de los issues de Jira |
| Acceso a tu servidor (se pide al conectarlo) | Hablar con el servidor de tu equipo |

## Qué sale hacia Jira
Solo cuando conectas tu cuenta, y siempre desde el servidor (nunca desde la extensión):
- la búsqueda de tus issues asignados;
- los datos del issue que abres;
- los worklogs que decides enviar (duración, inicio y comentario);
- los cambios de estado que pides.

Puedes desconectar Jira cuando quieras desde Opciones o Ajustes, y revocar el token en id.atlassian.com.

## Borrar datos
- **Una entrada:** bórrala desde la extensión o la web. Si ya estaba en Jira, también se borra su worklog.
- **Tu cuenta o todos los datos:** quien administra el servidor puede eliminarlos de la base de datos. `docker compose down -v` borra la instalación completa, con sus datos.
- **La extensión:** desinstalarla borra todo lo que guardaba en Chrome.
