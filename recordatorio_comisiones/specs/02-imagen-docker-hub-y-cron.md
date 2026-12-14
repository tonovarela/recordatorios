# SPEC 02 — Imagen Docker publicada en Docker Hub y ejecución desde cron

> **Estado:** Implementado
> **Depende de:** SPEC 01
> **Fecha:** 2026-12-14
> **Objetivo:** Empaquetar `recordatorio_comisiones/` en una imagen Docker `linux/amd64` que `publicar.sh <tag>` construye y sube a Docker Hub, y documentar cómo el crontab de un servidor la ejecuta a diario.

## Por qué existe esta spec

La SPEC 01 dejó fuera de alcance Docker y la instalación de la tarea programada.
Hoy, instalar el recordatorio en un servidor exige Python 3.10+, el driver ODBC 18 y las dependencias, todo a mano.
Con una imagen, el servidor solo necesita Docker y una línea de cron.

El código actual tiene tres puntos que obligan a decidir antes de construir la imagen:

- `cargar_configuracion` lee únicamente el archivo `.env` (`dotenv_values`) y no las variables de entorno del proceso.
- `registro_envios.csv`, `logs/` y `vista_previa/` se escriben junto a `main.py`. En un contenedor `--rm` se pierden al terminar, y perder el registro rompe la idempotencia.
- `dt.date.today()` usa la zona horaria del contenedor, que por defecto es UTC.

## Alcance

**Dentro:**

- Nueva opción `--datos RUTA` en `main.py`. Su valor por defecto es la carpeta de `main.py`, así que fuera de Docker el comportamiento no cambia.
- `Dockerfile` y `.dockerignore` en `recordatorio_comisiones/`.
- Imagen basada en `python:3.12-slim-bookworm` con `msodbcsql18`, `tzdata` y `TZ=America/Mexico_City`.
- `ENTRYPOINT` que fija `--env /config/.env --datos /datos`. Los argumentos de `docker run` se agregan después (`--fecha`, `--simular`, `--prueba`).
- Script `recordatorio_comisiones/publicar.sh <tag>` en bash. Valida el tag y que git esté limpio, construye para `linux/amd64` con `buildx`, sube `<repo>:<tag>` y `<repo>:latest`, y crea el tag git local `v<tag>`.
- El repositorio de Docker Hub se toma de `DOCKER_REPO`, con valor por defecto `tonovarela/recordatorio-comisiones`. El repositorio es público.
- `recordatorio_comisiones/crontab.ejemplo` con la línea diaria a las 08:00, rutas en `/opt/recordatorio-comisiones/` y un tag fijo.
- Nueva sección "Ejecución con Docker" en `LEEME.md` (publicar, preparar el servidor, probar y programar en cron), más `--datos` en la tabla de opciones.

**Fuera de alcance (para specs futuras):**

- Imagen multi-arquitectura o `linux/arm64`.
- Leer la configuración desde variables de entorno (`docker run --env-file`). `configuracion.py` no cambia.
- Que el script haga `docker login` o maneje credenciales de Docker Hub.
- Push del tag git al remoto.
- CI/CD (GitHub Actions u otro) que publique automáticamente.
- Docker Compose, Kubernetes o un script envoltorio (`ejecutar.sh`) en el servidor.
- Ejecutar el contenedor con un usuario distinto de root.
- Verificar en Docker Hub si el tag ya existe antes de subirlo.
- Rotación o limpieza de `logs/` y de imágenes viejas en el servidor.
- Cambios a `CLAUDE.md`, a `references/` o a la lógica del recordatorio (repositories, service, correo).

## Modelo de datos

Esta spec no introduce estructuras de datos nuevas. Agrega archivos, una opción de CLI y convenciones de rutas.

### Archivos nuevos o modificados

```
recordatorio_comisiones/
├── main.py            # MODIFICADO: opción --datos
├── LEEME.md           # MODIFICADO: sección "Ejecución con Docker" y --datos en Opciones
├── Dockerfile         # NUEVO
├── .dockerignore      # NUEVO
├── publicar.sh        # NUEVO (ejecutable, chmod +x)
└── crontab.ejemplo    # NUEVO
```

### Opción `--datos` (`main.py`)

```python
ap.add_argument("--datos", default=str(BASE), metavar="RUTA",
                help="Carpeta para registro_envios.csv, logs/ y vista_previa/ (por defecto la de main.py)")
```

`main.py` crea la carpeta si no existe. A partir de ella calcula lo que hoy calcula a partir de `BASE`:

- `configurar_bitacora(datos)` → `datos/logs/recordatorio_AAAAMM.log`
- `RegistroEnviosRepository(datos / "registro_envios.csv")`
- `carpeta_vista_previa=datos / "vista_previa"`

El valor por defecto de `--env` sigue siendo `BASE / ".env"`, no se mueve a `--datos`.

### Rutas dentro del contenedor

| Ruta | Contenido | Origen |
| --- | --- | --- |
| `/app` | Código (`main.py`, `utils/`, `repository/`, `service/`) | Imagen |
| `/config/.env` | Configuración con contraseñas | Archivo del host montado en solo lectura |
| `/datos` | `registro_envios.csv`, `logs/`, `vista_previa/` | Carpeta del host montada en lectura y escritura |

### `Dockerfile` (forma esperada)

```dockerfile
FROM python:3.12-slim-bookworm

ENV TZ=America/Mexico_City \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Driver ODBC 18 de Microsoft (Debian 12) + zona horaria
RUN apt-get update \
 && apt-get install -y --no-install-recommends curl gnupg ca-certificates tzdata \
 && curl -fsSL https://packages.microsoft.com/keys/microsoft.asc \
      | gpg --dearmor -o /usr/share/keyrings/microsoft-prod.gpg \
 && echo "deb [arch=amd64 signed-by=/usr/share/keyrings/microsoft-prod.gpg] https://packages.microsoft.com/debian/12/prod bookworm main" \
      > /etc/apt/sources.list.d/mssql-release.list \
 && apt-get update \
 && ACCEPT_EULA=Y apt-get install -y --no-install-recommends msodbcsql18 \
 && apt-get purge -y curl gnupg && apt-get autoremove -y \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .

ENTRYPOINT ["python", "main.py", "--env", "/config/.env", "--datos", "/datos"]
```

### `.dockerignore`

```
.env
registro_envios.csv
logs/
vista_previa/
__pycache__/
publicar.sh
crontab.ejemplo
Dockerfile
.dockerignore
.gitignore
```

### `publicar.sh`

Uso: `./publicar.sh X.Y.Z`. Se puede ejecutar desde cualquier carpeta; el script se ubica a sí mismo y usa `recordatorio_comisiones/` como contexto de build.

| Variable | Por defecto | Uso |
| --- | --- | --- |
| `DOCKER_REPO` | `tonovarela/recordatorio-comisiones` | Repositorio de Docker Hub |

La plataforma `linux/amd64` es una constante dentro del script, no un parámetro.

Pasos, en este orden. Si un paso falla, el script se detiene, imprime el motivo en español y no ejecuta los siguientes:

1. Exactamente un argumento. Si no, imprime el uso y sale con 2.
2. El tag cumple `^[0-9]+\.[0-9]+\.[0-9]+$`. Así `latest` y cualquier otro texto quedan rechazados. Si no, sale con 2.
3. `git status --porcelain -- .` sobre `recordatorio_comisiones/` está vacío. Si no, lista los cambios y sale con 1.
4. El tag git `v<tag>` no existe todavía. Si existe, sale con 1.
5. `docker buildx build --platform linux/amd64 -t "$DOCKER_REPO:<tag>" -t "$DOCKER_REPO:latest" --push .` Si falla, sale con 1 y sugiere revisar `docker login`.
6. `git tag v<tag>` sobre `HEAD`, solo local.
7. Imprime las dos referencias publicadas y la línea de cron sugerida con `<tag>`.

Códigos de salida: `0` publicado, `1` validación de git o error de build/push, `2` uso incorrecto.

### `crontab.ejemplo`

```
# Recordatorio de autorización de comisiones — todos los días a las 08:00 (hora del servidor).
# Actualizar el tag a mano al publicar una versión nueva. No usar :latest aquí.
0 8 * * * docker run --rm -v /opt/recordatorio-comisiones/.env:/config/.env:ro -v /opt/recordatorio-comisiones/datos:/datos tonovarela/recordatorio-comisiones:1.0.0 >> /opt/recordatorio-comisiones/datos/cron.log 2>&1
```

`cron.log` guarda la salida de Docker, por ejemplo cuando falla el pull o no existe el `.env`. La bitácora del recordatorio sigue en `datos/logs/`.

## Plan de implementación

1. **Opción `--datos`.** Agregar `--datos` a `main.py` y usar esa carpeta para la bitácora, el registro y `vista_previa/`, creándola si no existe. Agregar `--datos` a la tabla "Opciones" de `LEEME.md`. Prueba manual: `python main.py --datos /tmp/rc-datos --fecha <apertura> --simular` crea `/tmp/rc-datos/logs/` y `/tmp/rc-datos/vista_previa/`, y no escribe nada nuevo junto a `main.py`. Sin `--datos`, todo sigue como antes.
2. **`Dockerfile` y `.dockerignore`.** Crear los dos archivos según la sección del modelo de datos. Prueba manual: `docker buildx build --platform linux/amd64 --load -t recordatorio-comisiones:local .` termina sin error. Luego `docker run --rm recordatorio-comisiones:local --help` muestra `--datos`.
3. **Prueba local del contenedor.** Sin cambios de código, solo verificación: ejecutar la imagen local con el `.env` y una carpeta de datos montados, y `--fecha <apertura> --simular`. Revisar que los `.eml` aparezcan en la carpeta del host, que `date` dentro del contenedor muestre la hora de México y que `odbcinst -q -d` liste `ODBC Driver 18 for SQL Server`. Si algo falla, se corrige el `Dockerfile` en este paso.
4. **`publicar.sh`.** Crear el script con las validaciones y el orden de la sección del modelo de datos, y marcarlo ejecutable. Prueba manual de las ramas de error: sin argumentos, con `latest`, con `1.0`, con un archivo modificado sin commit y con un tag git existente. Ninguna debe llegar a construir.
5. **Primera publicación.** Hacer commit de todo lo anterior, `docker login` y `./publicar.sh 1.0.0`. Verificar en Docker Hub que `1.0.0` y `latest` existen para `linux/amd64` y que el tag git `v1.0.0` existe en local.
6. **`crontab.ejemplo` y `LEEME.md`.** Crear `crontab.ejemplo` y agregar a `LEEME.md` la sección "Ejecución con Docker" con:
   - cómo publicar (`docker login`, `./publicar.sh X.Y.Z`, `DOCKER_REPO`);
   - cómo preparar el servidor (crear `/opt/recordatorio-comisiones/datos`, copiar `.env`, `chmod 600 .env`);
   - cómo probar con `--simular` y `--prueba` usando `docker run`;
   - cómo instalar la línea de cron con `crontab -e`;
   - cómo actualizar de versión (cambiar el tag en el crontab).

   El commit de este paso queda después del tag `v1.0.0`. No cambia la imagen porque `.dockerignore` excluye `crontab.ejemplo`, pero `LEEME.md` sí entra en la imagen. Por eso el paso 6 se puede hacer antes del paso 5 si se prefiere que la `1.0.0` lleve la documentación final.

## Criterios de aceptación

- [ ] `python main.py --help` muestra `--datos` además de `--fecha`, `--simular`, `--prueba` y `--env`.
- [ ] `python main.py --fecha <apertura> --simular` sin `--datos` escribe `logs/` y `vista_previa/` junto a `main.py`, igual que antes de esta spec.
- [ ] `python main.py --datos /tmp/rc-datos --fecha <apertura> --simular` escribe `logs/` y `vista_previa/` dentro de `/tmp/rc-datos` y crea la carpeta si no existía.
- [ ] Existen `Dockerfile`, `.dockerignore`, `publicar.sh` (con permiso de ejecución) y `crontab.ejemplo` en `recordatorio_comisiones/`.
- [ ] `docker buildx build --platform linux/amd64 --load -t recordatorio-comisiones:local .` termina con código 0.
- [ ] `docker run --rm --entrypoint ls recordatorio-comisiones:local -a /app` no lista `.env`, `registro_envios.csv`, `logs`, `vista_previa` ni `publicar.sh`.
- [ ] `docker run --rm --entrypoint odbcinst recordatorio-comisiones:local -q -d` lista `[ODBC Driver 18 for SQL Server]`.
- [ ] `docker run --rm --entrypoint date recordatorio-comisiones:local` muestra la zona `CST` (hora de la Ciudad de México).
- [ ] Ejecutar `docker run --rm -v <ruta>/.env:/config/.env:ro -v <ruta>/datos:/datos recordatorio-comisiones:local --fecha <apertura> --simular` deja en `<ruta>/datos/vista_previa/` un `.eml` por vendedor en ALTA con correo válido, y `<ruta>/datos/logs/recordatorio_AAAAMM.log` existe.
- [ ] La misma ejecución sin montar `/config/.env` termina con código 2 y registra que no encontró el archivo de configuración.
- [ ] `./publicar.sh` sin argumentos imprime el uso y sale con 2 sin invocar `docker`.
- [ ] `./publicar.sh latest` y `./publicar.sh 1.0` salen con 2 sin invocar `docker`.
- [ ] Con un archivo modificado sin commit en `recordatorio_comisiones/`, `./publicar.sh 9.9.9` lista el cambio y sale con 1 sin invocar `docker`.
- [ ] Si el tag git `v<tag>` ya existe, `./publicar.sh <tag>` sale con 1 sin invocar `docker`.
- [ ] Tras `./publicar.sh 1.0.0` exitoso, `docker manifest inspect tonovarela/recordatorio-comisiones:1.0.0` y `docker manifest inspect tonovarela/recordatorio-comisiones:latest` muestran `linux/amd64` y el mismo digest.
- [ ] Tras `./publicar.sh 1.0.0` exitoso, `git tag -l v1.0.0` devuelve `v1.0.0`, y `git ls-remote --tags origin v1.0.0` no lo devuelve.
- [ ] `DOCKER_REPO=otro/repo ./publicar.sh X.Y.Z` usa `otro/repo` como destino (se ve en la salida del script).
- [ ] `crontab.ejemplo` contiene una línea que ejecuta a las 08:00 diario con `--rm`, el `.env` montado `:ro`, `datos` montado en `/datos` y un tag numérico, no `latest`.
- [ ] `LEEME.md` tiene la sección "Ejecución con Docker" con publicar, preparar el servidor, probar, programar en cron y actualizar de versión.
- [ ] Ningún archivo nuevo o modificado contiene contraseñas, y ninguno copia valores de `references/envio-recordatorio/config.ini`.
- [ ] `configuracion.py`, `repository/`, `service/` y `utils/` (salvo lo que pida `--datos`, que vive en `main.py`) no tienen cambios.
- [ ] Todos los textos, comentarios y mensajes del script, el `Dockerfile` y la documentación están en español.

## Decisiones

- **Sí:** solo `linux/amd64`. Es la arquitectura del servidor. Se construye desde la Mac arm64 con `buildx --platform`.
- **No:** imagen multi-arquitectura. Hace más lento el build y `msodbcsql18` en arm64 tiene más restricciones, para una plataforma que no se usa.
- **Sí:** montar el `.env` como archivo de solo lectura en `/config/.env`. No requiere cambios en `configuracion.py` y el `.env` nunca entra en la imagen.
- **No:** `docker run --env-file`. Obligaría a cambiar `configuracion.py` para leer variables del proceso.
- **Sí:** opción `--datos` con valor por defecto en la carpeta de `main.py`. Es coherente con `--env` y fuera de Docker no cambia nada.
- **No:** variable de entorno `RECORDATORIO_DATOS`. Una opción de CLI es más visible en `--help` y en el `ENTRYPOINT`.
- **No:** montar `registro_envios.csv` como archivo suelto. Si no existe en el host, Docker crea una carpeta con ese nombre y el registro falla.
- **Sí:** `ENTRYPOINT` con `--env` y `--datos` fijos. La línea de cron no necesita argumentos y las pruebas solo agregan `--fecha`/`--simular`/`--prueba`.
- **Sí:** `TZ=America/Mexico_City` y `tzdata` en la imagen. El "hoy" que se compara con `fechaAperturaVendedor` no depende de que alguien recuerde pasar `-e TZ`. Se puede sobreescribir con `-e TZ=`.
- **Sí:** `python:3.12-slim-bookworm`. Debian 12 tiene el repositorio oficial de `msodbcsql18` y la imagen es pequeña.
- **Sí:** aceptar la EULA de Microsoft (`ACCEPT_EULA=Y`) al instalar `msodbcsql18`. Es requisito del paquete.
- **Sí:** contenedor ejecutado como root. Evita problemas de permisos con la carpeta `datos` montada del host. Usar un usuario sin privilegios queda fuera de alcance.
- **Sí:** repositorio público `tonovarela/recordatorio-comisiones`, configurable con `DOCKER_REPO`. El servidor hace pull sin login. Decisión del usuario.
- **Sí:** subir `<tag>` y `latest` en cada publicación. El crontab usa siempre el tag numérico, así que mover `latest` no cambia producción.
- **No:** usar `latest` en el crontab. Una publicación cambiaría producción sin que nadie lo decida.
- **Sí:** el tag debe ser `X.Y.Z` numérico. Rechaza `latest` y textos libres que confundan versiones.
- **Sí:** exigir que `recordatorio_comisiones/` no tenga cambios sin commit. Cada tag de imagen corresponde a un commit.
- **Sí:** crear el tag git `v<tag>` local, después de un push exitoso. Si el push falla no queda un tag git huérfano.
- **No:** hacer push del tag git al remoto. Decisión del usuario. El repo no tiene remoto configurado hoy.
- **Sí:** `docker login` previo, a cargo del usuario. El script no maneja credenciales.
- **No:** modo `--sin-subir` en el script. La construcción local se prueba con `docker buildx build --load` directamente (paso 2).
- **Sí:** `crontab.ejemplo` más la sección en `LEEME.md`. El cron llama directo a `docker run`, sin script envoltorio.
- **Sí:** redirigir la salida del cron a `datos/cron.log`. Así quedan registrados los errores que ocurren antes de que arranque Python, como un pull fallido o un montaje inexistente.

## Riesgos

| Riesgo | Mitigación |
| --- | --- |
| La imagen pública expone nombres de tablas y vistas internas, el texto del correo y la cuenta `noreply@litoprocess.com` | Decisión aceptada por el usuario. `.dockerignore` excluye `.env` y un criterio de aceptación verifica que no esté en `/app`. Si se requiere privacidad, basta con cambiar la visibilidad en Docker Hub y hacer `docker login` en el servidor. |
| Se sube por error un `.env` o un `registro_envios.csv` con correos de vendedores | `.dockerignore` los excluye y un criterio de aceptación lo comprueba con `ls -a /app`. |
| El `.env` en `/opt/recordatorio-comisiones/` queda legible por otros usuarios del servidor | `LEEME.md` indica `chmod 600`. |
| El build cruzado arm64 → amd64 usa emulación QEMU y es lento o falla | Docker Desktop incluye QEMU para `buildx`. El paso 2 lo valida antes de publicar. |
| Microsoft cambia la URL o la llave del repositorio de `msodbcsql18` y el build se rompe | El error aparece en el build, antes del push. El `Dockerfile` concentra esas URLs en un solo `RUN`. |
| Volver a publicar el mismo número sobrescribe la imagen en Docker Hub | El tag git `v<tag>` existente bloquea la publicación. Verificar en Docker Hub queda fuera de alcance. |
| El servidor no resuelve el nombre del SQL Server o del SMTP desde la red bridge de Docker | La prueba `--simular` del paso 3 y de `LEEME.md` se hace en el servidor antes de activar el cron. Si falla, se documenta `--network host` o `--add-host` en `LEEME.md`. |
| La carpeta `datos` del host no existe y Docker la crea como root | `LEEME.md` indica crearla antes. Como el contenedor corre como root, puede escribir en ella de todos modos. |
| El cron del host está en otra zona horaria y corre a una hora inesperada | La hora del cron es la del servidor. La fecha que evalúa el recordatorio es la del contenedor (México). `LEEME.md` lo aclara. |
| Una prueba en el servidor sin `--simular` ni `--prueba` envía correos reales a todos | `LEEME.md` muestra los comandos de prueba siempre con `--simular` o `--prueba`. |

## Lo que **no** está en esta spec

- Imagen multi-arquitectura o arm64.
- Configuración por variables de entorno.
- Login automático en Docker Hub, CI/CD o push del tag git.
- Docker Compose, Kubernetes o script envoltorio en el servidor.
- Usuario no root en el contenedor.
- Rotación de logs o limpieza de imágenes.
- Cambios a la lógica del recordatorio, a `CLAUDE.md` o a `references/`.

Cada uno de esos, si llega, va en su propia spec.
