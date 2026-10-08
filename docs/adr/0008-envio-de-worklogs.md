# ADR 0008 — Envío de worklogs y estados de Jira

- **Estado:** aceptado
- **Fecha:** 2026-10-07

## Decisión
- **Revisar y enviar por defecto.** Una entrada sobre una tarea de Jira pasa por: `none` (corriendo) → `pending` (parada, esperando revisión) → `queued` (la persona la envió; un job la procesa) → `synced` | `error`, o `skipped` si dura menos de 60 s. Editar horas, comentario o tarea de una entrada enviada la devuelve a `pending`. El auto-envío al parar queda para la v1.
- **Un job por worklog** (`push_worklog`), con la conexión de la persona que registró el tiempo (ADR 0006). El job bloquea la fila de la entrada (`FOR UPDATE`) y solo actúa si sigue en `queued`: reintentos y jobs duplicados nunca crean dos worklogs. Se guardan `jira_worklog_id` y `jira_issue_key`: si la entrada cambió de issue, se borra el worklog viejo y se crea el nuevo.
- **Borrar una entrada enviada** encola `delete_worklog` con los datos del worklog (la entrada puede cambiar después).
- **Rate limits:** un 429 se traduce en `RetryLater(Retry-After)`; el worker reprograma el job sin gastar un intento. Errores de red o 5xx usan el backoff normal; al agotar los intentos la entrada queda en `error` con el mensaje.
- **Transiciones de estado:** la lista sale siempre de `GET /issue/{key}/transitions` (el flujo real de cada proyecto); no se asumen nombres de estados. «Mover a En curso al iniciar» es una preferencia personal (`users.preferences.jira_auto_in_progress`), apagada por defecto, y solo mueve issues de la categoría `new` a la primera transición de categoría `indeterminate`: nunca hacia atrás.
- **Datos previos:** la migración 0006 marca como `pending` las entradas terminadas sobre tareas de Jira creadas antes de esta función.
