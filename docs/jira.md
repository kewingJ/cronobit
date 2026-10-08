# Cronobit y Jira

Cada persona conecta **su propia** cuenta de Jira Cloud. Así los worklogs quedan a su nombre y cada quien ve solo los issues a los que tiene acceso en Jira.

## Conectar tu cuenta (API token)

1. Crea un API token en [id.atlassian.com → Seguridad → API tokens](https://id.atlassian.com/manage-profile/security/api-tokens) → **Crear token de API**. Ponle un nombre como «Cronobit» y una fecha de vencimiento.
2. En la extensión: clic derecho en el ícono → **Opciones** → sección **Jira**.
3. Escribe el sitio (`https://tu-empresa.atlassian.net`), el email de tu cuenta de Atlassian y el token → **Conectar Jira**.
4. Cronobit prueba el token contra Jira antes de guardarlo. El token viaja **una sola vez** al servidor de tu equipo, que lo guarda cifrado (Fernet con `ENCRYPTION_KEY`). Nunca se devuelve ni se guarda en la extensión.

Para dejar de usarlo: **Desconectar** en Opciones, y revoca el token en id.atlassian.com.

## Qué hace Cronobit con Jira

- **Importar mis issues:** trae hasta 200 issues abiertos asignados a ti (`assignee = currentUser() AND statusCategory != Done`) como tareas. Cada proyecto de Jira se empareja con un proyecto de Cronobit por su clave (p. ej. `PAY`); si no existe, se crea.
- **Botón en Jira:** en cualquier issue de `*.atlassian.net` aparece «Iniciar» junto a las migas de pan. Mientras corre muestra el tiempo; un clic lo para. Si Jira cambia su diseño y no encuentra dónde ponerse, aparece flotando abajo a la derecha.
- **Iniciar en un issue** desde el popup: cuando la pestaña activa es un issue, el popup ofrece «Iniciar en ABC-123».
- Al iniciar sobre un issue, la entrada queda ligada a su tarea (y a su proyecto). Los datos del issue se refrescan desde Jira como máximo cada 15 minutos.
- **Revisar y enviar:** en el panel lateral, pestaña **Enviar a Jira**, aparecen agrupadas por día las entradas sobre tareas de Jira que ya paraste. Ajusta el comentario (la nota de la entrada), desmarca lo que no quieras enviar y pulsa **Enviar N entradas**. El servidor las envía en segundo plano; cada entrada muestra *Por enviar*, *Enviando…*, *Enviado a Jira* o el error de Jira.
- **Cambiar el estado del issue:** en la pestaña **Hoy**, debajo de cada entrada de Jira aparece su estado («Tareas por hacer ▾»). Al tocarlo se listan los estados a los que su flujo permite pasar; el cambio se hace con tu cuenta.
- **Mover a «En curso» al iniciar** (Opciones → Jira, apagado por defecto): al iniciar el timer sobre un issue que está por hacer, Cronobit lo pasa al primer estado «en curso» de su flujo.

## Reglas del envío de worklogs
- Jira no acepta worklogs de menos de 60 segundos: esas entradas quedan como *Omitido*.
- El worklog se crea sin tocar la estimación restante del issue (`adjustEstimate=leave`) y sin notificar a nadie.
- Si editas una entrada ya enviada (horas, comentario o tarea), vuelve a *Por enviar*; al enviarla se **actualiza el mismo worklog** (o se mueve al nuevo issue si cambiaste la tarea). Nunca se duplica.
- Si borras una entrada enviada, su worklog se borra en Jira.
- Si Jira limita las peticiones (429), el envío espera lo que Jira indica y reintenta solo.
- Si Jira rechaza tu token, la entrada queda en error y Opciones te pide reconectar.

## Crear un sitio de Jira de prueba (gratis)

1. Entra a [atlassian.com/software/jira/free](https://www.atlassian.com/software/jira/free) y crea una cuenta.
2. Elige un nombre de sitio, por ejemplo `cronobit-pruebas` → tu sitio será `https://cronobit-pruebas.atlassian.net`.
3. Crea un proyecto de tipo Scrum o Kanban (p. ej. clave `PAY`) y 3 o 4 issues asignados a ti.
4. Crea el API token (arriba) y conéctalo en la extensión.

## Problemas frecuentes

- **«Jira no aceptó ese sitio, email o token»:** revisa que el email sea el de tu cuenta de Atlassian y que el token no haya vencido.
- **«Jira rechazó tu token guardado»:** el token fue revocado o venció. Desconecta y conecta con uno nuevo.
- **«ENCRYPTION_KEY is not configured»:** el servidor no tiene clave de cifrado. `scripts/setup.sh` la genera; en instalaciones manuales agrega una (ver `docs/despliegue.md`).
