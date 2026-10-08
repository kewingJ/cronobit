<p align="center">
  <img src="extension/public/icons/icon-128.png" width="72" height="72" alt="" />
</p>

<h1 align="center">Cronobit</h1>

<p align="center">
  Registra tu tiempo por tarea desde Chrome y envíalo a Jira como worklogs.<br />
  Autoalojable, de código abierto y pensado para equipos de desarrollo.
</p>

<p align="center">
  <a href="README.en.md">English</a> ·
  <a href="docs/despliegue.md">Despliegue</a> ·
  <a href="docs/jira.md">Jira</a> ·
  <a href="CHANGELOG.md">Cambios</a> ·
  <a href="CONTRIBUTING.md">Contribuir</a>
</p>

<p align="center">
  <a href="https://github.com/kewingJ/cronobit/actions/workflows/ci.yml"><img src="https://github.com/kewingJ/cronobit/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/licencia-MIT-3A3DAF" alt="Licencia MIT" /></a>
</p>

---

<p align="center">
  <img src="docs/img/extension.png" width="840" alt="Popup y panel lateral de la extensión con el timer en curso y las entradas del día" />
</p>

## Qué es

Cronobit es un time tracker al estilo de Toggl Track que vive **al lado de Jira**. Inicias el timer con un clic desde el issue en el que estás trabajando, lo paras al cambiar de tarea y, al final del día, revisas lo registrado y lo envías a Jira como worklogs.

Corre en **tu propio servidor** con Docker. Tus datos se quedan en tu infraestructura, y las credenciales de Jira nunca salen del backend.

## Características

**Extensión de Chrome**
- Botón **Iniciar** dentro de cada issue de Jira y en el popup, con una sola acción grande para iniciar y parar.
- El tiempo siempre a la vista: en el ícono de la barra, en el popup, en el panel lateral y en el propio issue.
- **Funciona sin conexión:** lo que registras se guarda y se envía cuando vuelve la red.

**Jira Cloud**
- Cada persona conecta su propia cuenta, así que los worklogs quedan a su nombre.
- Sus issues asignados se importan como tareas.
- **Revisar y enviar:** antes de mandar nada, ajustas el comentario de cada worklog. Si editas o borras una entrada ya enviada, el worklog de Jira se actualiza o se borra, nunca se duplica.
- Cambias el estado del issue (En curso, En revisión…) sin salir de Cronobit.

**Web**
- Tu semana, con la posibilidad de agregar entradas a mano.
- Reportes por proyecto, tarea, persona, tag o día, con gráfico y exportación a CSV.
- Gestión del equipo: roles e invitaciones por enlace.

**Para todos**
- Español e inglés, tema claro y oscuro, accesible con teclado.

<p align="center">
  <img src="docs/img/reportes.png" width="840" alt="Reporte semanal en la web: total, gráfico de horas por día y tabla por proyecto" />
</p>

## Instalación en 3 pasos

Necesitas [Docker](https://docs.docker.com/get-docker/) (Docker Desktop en Windows y macOS). No hace falta Node ni Python.

**1. Servidor.** Descarga el código y ejecuta el instalador:

```bash
git clone https://github.com/kewingJ/cronobit.git
cd cronobit
./scripts/setup.sh            # Linux / macOS
# Windows: powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
```

El script:
- pregunta cómo se va a usar el servidor (solo en tu computadora, en la oficina, entre casas con Tailscale o en un VPS con dominio);
- genera los secretos y levanta los servicios;
- compila la extensión en `dist-extension/`;
- crea el administrador.

**2. Extensión** (una vez por computadora). Abre `chrome://extensions`, activa **Modo de desarrollador**, pulsa **Cargar descomprimida** y elige la carpeta `dist-extension`. También puedes usar el zip de la [última release](https://github.com/kewingJ/cronobit/releases/latest), descomprimido.

**3. Conectar.** En la bienvenida de la extensión escribe la URL del servidor que mostró el script e inicia sesión. Para conectar Jira, ve a Opciones → Jira y usa tu API token ([guía](docs/jira.md)).

Para invitar a tu equipo, entra a la web (la misma URL), abre **Equipo → Invitar** y comparte el enlace.

## Modos de despliegue

El código es el mismo en todos los modos; solo cambia el `.env`.

| Modo | Para quién | URL típica |
|---|---|---|
| `local` | Probar en tu computadora | `http://localhost` |
| `lan` | Equipo en la misma oficina | `http://192.168.1.50` |
| `tailscale` | Equipo en casas distintas | `http://100.x.y.z` |
| `vps` | Servidor en internet, con HTTPS automático | `https://cronobit.tu-dominio.com` |

En [docs/despliegue.md](docs/despliegue.md) tienes el detalle de cada modo, las variables, cómo actualizar y cómo usar las imágenes publicadas sin compilar nada.

## Preguntas frecuentes

**¿Docker instala la extensión en Chrome?**
No. Chrome no permite que otro programa instale extensiones. Se carga a mano una sola vez por computadora (paso 2). Más adelante estará en la Chrome Web Store.

**¿Necesito Jira?**
No. Puedes registrar tiempo con tareas creadas a mano y usar los reportes. Jira es opcional, y cada persona decide si conecta su cuenta.

**¿Dónde se guardan mis datos?**
En el servidor que instalas tú (PostgreSQL). Cronobit no envía datos a terceros ni tiene telemetría. Más detalle en [docs/privacidad.md](docs/privacidad.md).

**¿Qué pasa si el servidor está apagado o me quedo sin internet?**
La extensión sigue registrando y guarda los cambios. Cuando vuelve la conexión, los envía en orden y sin duplicar.

**¿Funciona con Jira Server / Data Center?**
Todavía no. La versión 0.1 soporta Jira Cloud (`*.atlassian.net`) con API token.

**¿Y en Edge o Firefox?**
Por ahora solo se prueba en Chrome. Edge y Firefox están en el plan.

## Hoja de ruta

- **v1:**
  - conexión con Jira por OAuth;
  - recordatorios, detección de inactividad, Pomodoro y atajos de teclado;
  - timesheets con aprobación;
  - clientes, tarifas y montos facturables;
  - actualizaciones en tiempo real y reportes programados por email;
  - Edge y Firefox;
  - Chrome Web Store.
- **Más adelante:**
  - app para Jira sin extensión (Forge);
  - GitHub, GitLab y Linear;
  - calendario;
  - app de escritorio y móvil.

## Desarrollo

```bash
make install   # dependencias (pnpm + uv)
make dev       # base de datos, API y worker con recarga
make test      # pruebas del backend y del frontend
make e2e       # pruebas de punta a punta (Playwright) en un stack aparte
```

En [CONTRIBUTING.md](CONTRIBUTING.md) está todo lo necesario para proponer cambios.

## Autor

Creado y mantenido por **[@kewingJ](https://github.com/kewingJ)**. Las contribuciones son bienvenidas: mira [CONTRIBUTING.md](CONTRIBUTING.md).

## Licencia

[MIT](LICENSE) © 2026 kewingJ. Puedes usarlo, modificarlo y alojarlo libremente.
