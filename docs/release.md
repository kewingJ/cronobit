# Publicar una versión

Guía para quien mantiene el proyecto.

## Cómo funciona
Al subir un tag `vX.Y.Z`, el workflow [`release.yml`](../.github/workflows/release.yml):
1. comprueba que todas las piezas declaren la misma versión y que exista su sección en `CHANGELOG.md` (`scripts/check-version.sh`);
2. compila la extensión y la empaqueta como `cronobit-extension-vX.Y.Z.zip`;
3. construye y publica las imágenes `ghcr.io/<dueño>/cronobit-api` y `cronobit-web` para amd64 y arm64, con las etiquetas `X.Y.Z`, `X.Y` y `latest`;
4. crea la release en GitHub con el zip y las notas tomadas del CHANGELOG (`scripts/release-notes.sh`).

Un tag con guion, como `v0.2.0-rc.1`, se publica como *pre-release* y no mueve `latest`.

## Pasos
1. **Cambia la versión** en estos archivos:
   - `package.json`, `extension/package.json` y `web/package.json`;
   - `backend/pyproject.toml` y `backend/app/__init__.py`.

   Luego ejecuta `cd backend && uv lock` para que el lock tome la versión nueva.
2. **Mueve lo de `[Sin publicar]`** en `CHANGELOG.md` a una sección `## [X.Y.Z] - AAAA-MM-DD` y actualiza los enlaces del final.
3. **Comprueba:** `./scripts/check-version.sh X.Y.Z`, `make lint`, `make test` y `make e2e`.
4. **Haz el commit** (`chore(release): vX.Y.Z`), súbelo a `main` y espera a que el CI esté en verde.
5. **Crea el tag y súbelo:**
   ```bash
   git tag -a vX.Y.Z -m "Cronobit vX.Y.Z"
   git push origin vX.Y.Z
   ```
6. **Sigue el workflow** en la pestaña *Actions* y revisa la release que se creó.

## Solo la primera vez
- **Imágenes públicas:** GitHub crea los paquetes como privados. En el perfil → *Packages* → `cronobit-api` → *Package settings* → *Change visibility* → **Public**, y lo mismo con `cronobit-web`. En esa misma página, en *Manage Actions access*, confirma que el repositorio `cronobit` tenga permiso de escritura.
- **Reportes de seguridad privados:** *Settings* → *Code security* → activa **Private vulnerability reporting**. `SECURITY.md` apunta ahí.
- **Etiqueta `good first issue`:** créala en *Issues* → *Labels* (la mencionan CONTRIBUTING y las plantillas).

## Chrome Web Store (más adelante)
- **Cuenta de desarrollador:** pago único de 5 USD.
- **Primero como «No listada» (Unlisted)** para el equipo; cuando esté madura, pública.
- **El paquete** es el mismo zip de la release. El `key` del manifest debe ser el de `extension/extension-key.pub`. Para subirlo por primera vez puede pedirse el `.pem` privado (guardado fuera del repo, ver `docs/despliegue.md`).
- **Revisión:** la extensión necesita un servidor. Da a quien revisa una URL de prueba con un usuario demo, o instrucciones claras para levantar uno; si no, la pueden rechazar por «no funcional».
- **Pestaña de privacidad:**
  - propósito único: «registrar tiempo de trabajo por tarea y sincronizarlo con Jira»;
  - justifica cada permiso con la tabla de [docs/privacidad.md](privacidad.md);
  - declara que no hay código remoto;
  - enlaza `docs/privacidad.md` como política de privacidad.
- **Recursos gráficos:**
  - capturas de 1280×800 (popup, panel lateral, botón en Jira y reportes) en tema claro y oscuro;
  - el ícono de 128 px;
  - un mosaico promocional de 440×280.
