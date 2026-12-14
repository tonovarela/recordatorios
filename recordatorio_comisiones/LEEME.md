# Recordatorio de autorización de comisiones

Envía un correo desde **noreply@litoprocess.com** (por SMTP) a cada vendedor en estatus **ALTA** de la vista `v_listAgentesComisiones`, cuando la fecha de hoy es igual a una `fechaAperturaVendedor` de la tabla `calendarioCierres` (base `ComisionesFacturas`, SQL Server). El correo lleva la fecha de apertura y la fecha límite de **la quincena que inicia ese día**.

## Estructura

| Ruta | Para qué sirve |
|---|---|
| `main.py` | Punto de entrada: argumentos, configuración, bitácora y arranque del proceso |
| `utils/` | Configuración (`.env`), bitácora, formato de fechas y nombres |
| `repository/` | Consultas a SQL Server, modelos `Vendedor`/`Quincena` y registro de envíos (CSV) |
| `service/` | Armado del correo, conexión SMTP y lógica del recordatorio |
| `.env` | Datos de la base, SMTP, remitente y liga al sistema (se crea a partir de `.env.example`) |
| `registro_envios.csv` | Se genera solo: a quién se envió y si hubo error |
| `logs/` | Se genera solo: bitácora mensual |
| `vista_previa/` | Se genera con `--simular`: un `.eml` por vendedor |
| `Dockerfile`, `.dockerignore` | Imagen Docker `linux/amd64` (ver *Ejecución con Docker*) |
| `publicar.sh` | Construye la imagen y la sube a Docker Hub |
| `crontab.ejemplo` | Línea de cron para ejecutar la imagen a diario |

## Instalación en el servidor

Hay dos formas de instalarlo: directamente con Python (esta sección) o con Docker (ver *Ejecución con Docker*), que solo requiere Docker y una línea de cron en el servidor.

1. **Python 3.10 o superior.**

2. **Driver ODBC de Microsoft para SQL Server** (versión 18):
   - **Windows:** descarga e instala *Microsoft ODBC Driver 18 for SQL Server* desde el sitio de Microsoft.
   - **Linux:** sigue la guía de Microsoft para tu distribución (paquete `msodbcsql18`, requiere `unixODBC`).
   - **macOS:** `brew tap microsoft/mssql-release https://github.com/Microsoft/homebrew-mssql-release` y luego `brew install msodbcsql18`.

   Si el servidor tiene otra versión del driver, escribe su nombre exacto en `DB_DRIVER`.

3. **Dependencias de Python:**
   ```
   pip install -r requirements.txt
   ```

4. **Configuración:** copia `.env.example` como `.env` y captura los valores.
   - `DB_SERVIDOR`, `DB_USUARIO` y `DB_CONTRASENA`: un usuario SQL con permiso de **solo lectura** sobre `calendarioCierres` y `v_listAgentesComisiones`. El proceso nunca escribe en la base.
   - `DB_CONFIAR_CERTIFICADO=si` si el servidor usa un certificado autofirmado (el driver 18 cifra por defecto).
   - `SMTP_CONTRASENA`: la contraseña de noreply@. Si usan Microsoft 365, la cuenta debe tener habilitado *SMTP AUTH*.
   - `CORREO_CCO` (opcional): una o más direcciones separadas por coma que reciben **copia oculta** de cada recordatorio real (ver *Copia oculta* más abajo). Si se deja vacía, no hay copia oculta.
   - El `.env` tiene contraseñas: **no lo subas al repositorio** (ya está en `.gitignore`).

5. **Prueba antes de activar.** Al probar, usa siempre `--simular` o `--prueba`; sin ellos se envía correo real a todos los vendedores.
   ```
   python main.py --fecha 2026-12-16 --simular
   ```
   No envía nada: guarda un `.eml` por vendedor en `vista_previa/` para abrirlos en Outlook.
   ```
   python main.py --fecha 2026-12-16 --prueba tu_correo@litoprocess.com
   ```
   Envía los correos de verdad, pero todos a tu cuenta. Este modo no deja envíos exitosos en el registro.
   ```
   python main.py --fecha 2026-12-16 --prueba tu_correo@litoprocess.com,otra_cuenta@litoprocess.com
   ```
   Para probar con varias cuentas, sepáralas por coma **sin espacios** (o escribe la lista entre comillas: `--prueba "a@litoprocess.com, b@litoprocess.com"`). Cada recordatorio se envía una sola vez, con todas las cuentas de prueba en el *Para*. La prueba **no** lleva copia oculta: las direcciones de `CORREO_CCO` no reciben ensayos.

6. **Programar la ejecución diaria**
   - **Windows (Programador de tareas):** desencadenador *Diariamente* a las 8:00. Acción: `python.exe` con el argumento `C:\ruta\recordatorio_comisiones\main.py`. Marca *Ejecutar tanto si el usuario inició sesión como si no*.
   - **Linux (cron):** `0 8 * * * /usr/bin/python3 /ruta/recordatorio_comisiones/main.py`

## Ejecución con Docker

La imagen `linux/amd64` incluye Python 3.12, el driver ODBC 18 y la zona horaria `America/Mexico_City`. Dentro del contenedor:

| Ruta | Contenido | Origen |
|---|---|---|
| `/app` | El código | La imagen |
| `/config/.env` | La configuración, con contraseñas | Archivo del servidor, montado en solo lectura |
| `/datos` | `registro_envios.csv`, `logs/` y `vista_previa/` | Carpeta del servidor, montada en lectura y escritura |

El `.env` nunca entra en la imagen. La carpeta `datos` debe conservarse entre ejecuciones: ahí vive el registro que evita repetir envíos.

### Publicar una versión (en la Mac de desarrollo)

1. Haz commit de todos los cambios de `recordatorio_comisiones/`; el script no publica si hay cambios sin commit.
2. Inicia sesión en Docker Hub (solo la primera vez o cuando expire):
   ```
   docker login
   ```
3. Publica con un número de versión `X.Y.Z` nuevo:
   ```
   ./publicar.sh 1.0.0
   ```
   Construye para `linux/amd64`, sube `tonovarela/recordatorio-comisiones:1.0.0` y `:latest`, y crea el tag git local `v1.0.0`. No acepta `latest` ni un número ya publicado (si el tag git existe). Para usar otro repositorio de Docker Hub:
   ```
   DOCKER_REPO=otro/repo ./publicar.sh 1.0.0
   ```

### Preparar el servidor

1. Instala Docker.
2. Crea la carpeta de trabajo y la de datos **antes** de la primera ejecución:
   ```
   sudo mkdir -p /opt/recordatorio-comisiones/datos
   ```
3. Copia el `.env` (a partir de `.env.example`) a `/opt/recordatorio-comisiones/.env` y protégelo, porque tiene contraseñas:
   ```
   sudo chmod 600 /opt/recordatorio-comisiones/.env
   ```

El repositorio de Docker Hub es público: el servidor descarga la imagen sin `docker login`.

### Probar en el servidor

Prueba siempre con `--simular` o `--prueba`; sin ellos se envía correo real a todos los vendedores. Los argumentos van al final del `docker run`:

```
docker run --rm -v /opt/recordatorio-comisiones/.env:/config/.env:ro -v /opt/recordatorio-comisiones/datos:/datos tonovarela/recordatorio-comisiones:1.0.0 --fecha 2026-12-16 --simular
```

Deja un `.eml` por vendedor en `/opt/recordatorio-comisiones/datos/vista_previa/` y la bitácora en `/opt/recordatorio-comisiones/datos/logs/`.

```
docker run --rm -v /opt/recordatorio-comisiones/.env:/config/.env:ro -v /opt/recordatorio-comisiones/datos:/datos tonovarela/recordatorio-comisiones:1.0.0 --fecha 2026-12-16 --prueba tu_correo@litoprocess.com
```

Si el contenedor no logra conectarse al SQL Server o al SMTP (por ejemplo, porque no resuelve sus nombres desde la red de Docker), agrega `--network host` al `docker run`.

### Programar en cron

1. Abre el crontab del usuario que ejecuta Docker:
   ```
   crontab -e
   ```
2. Agrega la línea de `crontab.ejemplo`, con el tag de la versión publicada:
   ```
   0 8 * * * docker run --rm -v /opt/recordatorio-comisiones/.env:/config/.env:ro -v /opt/recordatorio-comisiones/datos:/datos tonovarela/recordatorio-comisiones:1.0.0 >> /opt/recordatorio-comisiones/datos/cron.log 2>&1
   ```

- La hora del cron (`0 8`) es la del servidor. La fecha que se compara con el calendario es la del contenedor, que usa la hora de la Ciudad de México.
- `datos/cron.log` guarda la salida de Docker, por ejemplo si falla la descarga de la imagen o falta el `.env`. La bitácora del recordatorio sigue en `datos/logs/`.
- Usa siempre un tag numérico, **nunca `:latest`**: así una publicación nueva no cambia producción sin que nadie lo decida.

### Actualizar de versión

1. Publica la versión nueva con `./publicar.sh X.Y.Z`.
2. Prueba en el servidor con `--simular` usando el tag nuevo.
3. Cambia el tag en la línea del crontab (`crontab -e`). La siguiente ejecución descarga la imagen nueva por sí sola.

## Opciones

| Opción | Efecto |
|---|---|
| `--fecha AAAA-MM-DD` | Procesa esa fecha en lugar de hoy |
| `--simular` | No envía; guarda los correos en `vista_previa/` |
| `--prueba CORREO[,CORREO...]` | Envía cada correo a esas cuentas (separadas por coma), sin copia oculta |
| `--env RUTA` | Usa otro archivo de configuración en lugar de `.env` |
| `--datos RUTA` | Guarda `registro_envios.csv`, `logs/` y `vista_previa/` en esa carpeta (la crea si no existe) en lugar de junto a `main.py` |

## Copia oculta

Con `CORREO_CCO` en el `.env`, cada recordatorio real se envía también, como copia oculta, a todas esas direcciones:

```
CORREO_CCO=comisiones@litoprocess.com,gerencia@litoprocess.com
```

- Cada dirección recibe **un correo por vendedor**: con 18 vendedores, cada copia oculta recibe 18 correos. Conviene usar pocas direcciones, porque más destinatarios por mensaje aumentan el riesgo de que Microsoft 365 limite el envío.
- El vendedor no ve las direcciones en copia oculta. Los `.eml` de `--simular` tampoco las muestran.
- Con `--prueba` no se aplica la copia oculta.
- Si una dirección no tiene `@`, el proceso no envía nada y termina con código `2`.
- Si el servidor rechaza solo una copia oculta, el vendedor queda como enviado y se avisa en el log. Si rechaza al vendedor, cuenta como error.
- Las copias ocultas no se anotan en `registro_envios.csv`.

## Comportamiento

- En los días que no son de apertura, el proceso solo deja una línea en el log y termina.
- Si se ejecuta dos veces el mismo día, no repite el envío a quien ya lo recibió. Si alguien falló, se le vuelve a intentar.
- Los vendedores en ALTA que no tengan correo válido se omiten y se avisa en el log.
- La conexión a la base se abre solo para leer y se cierra antes de enviar correos.
- Para agregar quincenas o vendedores basta con actualizar `calendarioCierres` o los agentes en la base. No hace falta tocar el código.

## Códigos de salida

| Código | Significado |
|---|---|
| `0` | Terminó sin errores, simulación terminada, o hoy no es fecha de apertura |
| `1` | Algún envío falló, o la quincena que abre no tiene fecha límite |
| `2` | Falta el `.env`, falta una variable obligatoria, hay una dirección inválida en `CORREO_CCO` o en `--prueba`, o hubo un error con la base de datos |
