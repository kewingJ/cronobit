# Seguridad

## Versiones con soporte
Solo la última versión publicada recibe correcciones de seguridad.

| Versión | Soporte |
|---|---|
| 0.1.x | ✅ |

## Cómo reportar una vulnerabilidad
**No abras un issue público.** Repórtala en privado desde GitHub: pestaña **Security** del repositorio → **Report a vulnerability** ([enlace directo](https://github.com/kewingJ/cronobit/security/advisories/new)).

Incluye, si puedes:
- qué componente afecta (API, worker, extensión, web o scripts de instalación);
- los pasos para reproducirla y el impacto que ves;
- la versión y el modo de despliegue (local, LAN, Tailscale o VPS).

Te respondemos en un máximo de **7 días**. Te avisaremos cuando la corrección esté publicada y, si quieres, te daremos crédito en las notas de la versión.

## Qué consideramos especialmente sensible
- **Credenciales de Jira:** se guardan cifradas con `ENCRYPTION_KEY` y nunca deberían llegar a la extensión ni a la web.
- **Aislamiento entre organizaciones:** un usuario nunca debe ver ni modificar datos de otra organización.
- **Sesiones:** tokens de acceso, rotación de los refresh tokens y la cookie de la web.

## Recomendaciones para quien instala Cronobit
- Usa el modo `vps` (HTTPS) si el servidor está expuesto a internet. En LAN, usa Tailscale o una red de confianza.
- Guarda el `.env` con permisos restringidos (`setup.sh` lo crea con `600`) y haz copias de seguridad de la base de datos.
- Mantén Cronobit actualizado (ver [docs/despliegue.md](docs/despliegue.md)).
