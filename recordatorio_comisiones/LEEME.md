# Recordatorio de autorización de comisiones

Envía un correo desde **noreply@litoprocess.com** (por SMTP) a cada vendedor en estatus **ALTA** de la vista `v_listAgentesComisiones`, cuando la fecha de hoy es igual a una `fechaAperturaVendedor` de la tabla `calendarioCierres` (base `ComisionesFacturas`, SQL Server). El correo lleva la fecha de apertura y la fecha límite de **la quincena que inicia ese día**.

Se ejecuta una vez al día. Los días que no son de apertura no hace nada.

Se puede instalar de dos formas:

- **Con Docker** (recomendada): el servidor solo necesita Docker y una línea de cron. Ver [Ejecución con Docker](#ejecución-con-docker).
- **Con Python**: instalando Python, el driver ODBC y las dependencias a mano. Ver [Instalación con Python](#instalación-con-python).

> **Antes de cualquier prueba:** usa siempre `--prueba`. Sin esa opción se envía correo real a todos los vendedores.

## Estructura

| Ruta | Para qué sirve |
|---|---|
| `main.py` | Punto de entrada: argumentos, configuración, bitácora y arranque del proceso |
| `utils/` | Configuración (`.env`), bitácora, listas de correos, formato de fechas y nombres |
| `repository/` | Consultas a SQL Server, modelos `Vendedor`/`Quincena` y registro de envíos (CSV) |
| `service/` | Armado del correo, conexión SMTP y lógica del recordatorio |
| `recursos/` | Logo que se incrusta en el correo (`logo_litoprocess.png`). Ver [Logo del correo](#logo-del-correo) |
| `.env.example` | Plantilla de configuración; se copia como `.env` |
| `Dockerfile`, `.dockerignore` | Imagen Docker `linux/amd64` |
| `publicar.sh` | Construye la imagen y la sube a Docker Hub |
| `docker-compose.yml` | Servicio `recordatorio` para el servidor (`/home/docker/recordatorio-comisiones`); el tag de la imagen se cambia a mano |
| `crontab.ejemplo` | Línea de cron que ejecuta el servicio de Compose a diario |

Archivos que se generan solos (en la carpeta de `main.py`, o en la de `--datos`). No se suben al repositorio:

| Ruta | Contenido |
|---|---|
| `.env` | Datos de la base, SMTP y remitente, con contraseñas |
| `registro_envios.csv` | A quién se envió cada periodo y si hubo error |
| `logs/recordatorio_AAAAMM.log` | Bitácora mensual |
`registro_envios.csv` contiene nombres y correos de vendedores: no lo compartas.

## Configuración (`.env`)

Copia `.env.example` como `.env` y captura los valores. Las variables sin valor por defecto son obligatorias; si falta alguna, el proceso termina con código `2` sin enviar nada.

| Variable | Por defecto | Descripción |
|---|---|---|
| `DB_DRIVER` | `ODBC Driver 18 for SQL Server` | Nombre exacto del driver ODBC instalado |
| `DB_SERVIDOR` | — | Servidor de SQL Server |
| `DB_PUERTO` | `1433` | Puerto de SQL Server |
| `DB_NOMBRE` | — | Base de datos (`ComisionesFacturas`) |
| `DB_USUARIO` | — | Usuario SQL con permiso de **solo lectura** sobre `calendarioCierres` y `v_listAgentesComisiones` |
| `DB_CONTRASENA` | — | Contraseña del usuario SQL |
| `DB_CONFIAR_CERTIFICADO` | `si` | `si` agrega `TrustServerCertificate=yes` (certificado autofirmado; el driver 18 cifra por defecto) |
| `SMTP_SERVIDOR` | — | Servidor SMTP (Microsoft 365: `smtp.office365.com`) |
| `SMTP_PUERTO` | — | Puerto SMTP (Microsoft 365: `587`) |
| `SMTP_SEGURIDAD` | `starttls` | `ssl`, `starttls` o `ninguna` |
| `SMTP_USUARIO` | — | Cuenta remitente (`noreply@litoprocess.com`) |
| `SMTP_CONTRASENA` | vacía | Contraseña de la cuenta. Vacía = no se hace login. En Microsoft 365 la cuenta debe tener habilitado *SMTP AUTH* |
| `SMTP_PAUSA_SEGUNDOS` | `1` | Pausa entre correo y correo, para evitar bloqueos por envío masivo |
| `CORREO_NOMBRE_REMITENTE` | `Administracion Litoprocess` | Nombre visible del remitente |
| `CORREO_URL_SISTEMA` | vacía | Liga al Sistema de Comisiones. Vacía = el correo no muestra el botón |
| `CORREO_CONTACTO` | `el área de Comisiones` | A quién acudir con dudas (aparece en el texto del correo) |
| `CORREO_CCO` | vacía | Copia oculta de cada recordatorio real. Ver [Copia oculta](#copia-oculta) |
| `CORREO_PRUEBA` | vacía | Cuentas que reciben los correos de `--prueba` (sin valor), separadas por coma. Ver [Cómo probar](#cómo-probar) |

El `.env` tiene contraseñas: **no lo subas al repositorio** (ya está en `.gitignore`) y en el servidor protégelo con `chmod 600`. El proceso nunca escribe en la base.

## Opciones

| Opción | Efecto |
|---|---|
| `--fecha AAAA-MM-DD` | Procesa esa fecha en lugar de hoy |
| `--prueba` | Prueba: envía cada correo a las cuentas de `CORREO_PRUEBA`, sin copia oculta |
| `--prueba CORREO[,CORREO...]` | Prueba: envía cada correo a esas cuentas (separadas por coma) en lugar de las de `CORREO_PRUEBA`, sin copia oculta |
| `--env RUTA` | Usa otro archivo de configuración en lugar de `.env` |
| `--datos RUTA` | Guarda `registro_envios.csv` y `logs/` en esa carpeta (la crea si no existe) en lugar de junto a `main.py` |

### Cómo probar

Captura en el `.env` las cuentas que reciben las pruebas:

```
CORREO_PRUEBA=tu_correo@litoprocess.com,otra_cuenta@litoprocess.com
```

Y ejecuta con `--prueba`, sin valor:

```
python main.py --fecha 2026-12-16 --prueba
```

Consulta la base y envía los correos de verdad, pero a las cuentas de `CORREO_PRUEBA` en lugar de a los vendedores. Al inicio, la bitácora registra `Modo prueba: correos a ...`.

- Se envía **un correo por vendedor** (19 hoy), cada uno con todas las cuentas de prueba en el *Para*.
- La prueba **no** lleva copia oculta: las direcciones de `CORREO_CCO` no reciben ensayos.
- Este modo no deja envíos exitosos en el registro.
- Si `CORREO_PRUEBA` está vacía, el proceso termina con código `2` sin consultar la base ni enviar nada.

Para probar con otras cuentas sin editar el `.env`, escríbelas después de `--prueba`; reemplazan a las de `CORREO_PRUEBA` en esa ejecución:

```
python main.py --fecha 2026-12-16 --prueba tu_correo@litoprocess.com,otra_cuenta@litoprocess.com
```

Sepáralas por coma **sin espacios** (o escribe la lista entre comillas: `--prueba "a@litoprocess.com, b@litoprocess.com"`).

Con Docker, las mismas opciones van al final del `docker compose ... run --rm -T recordatorio` (ver [Probar en el servidor](#probar-en-el-servidor)).

## Ejecución con Docker

La imagen `linux/amd64` incluye Python 3.12, el driver ODBC 18 y la zona horaria `America/Mexico_City`. Se publica en Docker Hub como `tonovarela/recordatorio-comisiones`. En el servidor se ejecuta con Docker Compose desde `/home/docker/recordatorio-comisiones`:

```
/home/docker/recordatorio-comisiones/
├── docker-compose.yml   # copia de docker-compose.yml del repositorio, con el tag en uso
├── config/
│   └── .env             # configuración del recordatorio, con contraseñas (chmod 600)
└── datos/
    ├── registro_envios.csv
    ├── cron.log
    └── logs/
```

Dentro del contenedor:

| Ruta | Contenido | Origen |
|---|---|---|
| `/app` | El código | La imagen |
| `/config/.env` | La configuración, con contraseñas | `config/.env` del servidor, montado en solo lectura |
| `/datos` | `registro_envios.csv` y `logs/` | `datos/` del servidor, montada en lectura y escritura |

El `.env` nunca entra en la imagen. La carpeta `datos` debe conservarse entre ejecuciones: ahí vive el registro que evita repetir envíos.

El `.env` del recordatorio va en `config/` y **no** junto a `docker-compose.yml`: Compose lee por sí solo el `.env` de su carpeta para sustituir `${...}`, y una contraseña con `$` lo rompería.

### Publicar una versión (en la Mac de desarrollo)

1. Haz commit de todos los cambios de `recordatorio_comisiones/`; el script no publica si hay cambios sin commit.
2. Inicia sesión en Docker Hub (solo la primera vez o cuando expire):
   ```
   docker login
   ```
3. Publica con un número de versión `X.Y.Z` nuevo. El script se puede ejecutar desde cualquier carpeta:
   ```
   ./publicar.sh 1.0.0
   ```
   Construye para `linux/amd64`, sube `tonovarela/recordatorio-comisiones:1.0.0` y `:latest`, y crea el tag git local `v1.0.0` (no lo sube al remoto). No acepta `latest` ni un número ya publicado (si el tag git existe). Al terminar imprime la línea `image:` que hay que poner en el `docker-compose.yml` del servidor, el comando de prueba y la línea de cron. Para usar otro repositorio de Docker Hub:
   ```
   DOCKER_REPO=otro/repo ./publicar.sh 1.0.0
   ```

| Código de `publicar.sh` | Significado |
|---|---|
| `0` | Imagen publicada y tag git creado |
| `1` | Cambios sin commit, tag git ya existente, o falló la construcción o la subida (revisa `docker login`) |
| `2` | Falta el número de versión o no tiene la forma `X.Y.Z` |

### Preparar el servidor

Haz estos pasos con el usuario dueño de `/home/docker` que ejecuta Docker; es el mismo que tendrá el crontab.

1. Instala Docker con el plugin Compose v2. Comprueba que responda:
   ```
   docker compose version
   ```
   El comando antiguo `docker-compose` (v1) no sirve para estas instrucciones.
2. Crea la carpeta de trabajo con `config/` y `datos/` **antes** de la primera ejecución:
   ```
   mkdir -p /home/docker/recordatorio-comisiones/config /home/docker/recordatorio-comisiones/datos
   ```
3. Copia `docker-compose.yml` del repositorio a `/home/docker/recordatorio-comisiones/docker-compose.yml` y cambia el tag de `image:` por el de la última versión publicada.
4. Copia el `.env` (a partir de `.env.example`) a `/home/docker/recordatorio-comisiones/config/.env` y protégelo, porque tiene contraseñas:
   ```
   chmod 600 /home/docker/recordatorio-comisiones/config/.env
   ```

El repositorio de Docker Hub es público: el servidor descarga la imagen sin `docker login`.

### Probar en el servidor

Prueba siempre con `--prueba`. Captura `CORREO_PRUEBA` en `config/.env` y agrega los argumentos al final del comando:

```
docker compose -f /home/docker/recordatorio-comisiones/docker-compose.yml run --rm -T recordatorio --fecha 2026-12-16 --prueba
```

Envía un correo por vendedor a las cuentas de `CORREO_PRUEBA` y deja la bitácora en `/home/docker/recordatorio-comisiones/datos/logs/`. Para usar otras cuentas en esa ejecución: `--prueba tu_correo@litoprocess.com`.

La imagen `1.0.0` es anterior a `CORREO_PRUEBA`: con ella, `--prueba` necesita las direcciones. Usa una versión publicada después de este cambio.

### Programar en cron

1. Abre el crontab del usuario que ejecuta Docker:
   ```
   crontab -e
   ```
2. Agrega la línea de `crontab.ejemplo`:
   ```
   0 9 * * * docker compose -f /home/docker/recordatorio-comisiones/docker-compose.yml run --rm -T recordatorio >> /home/docker/recordatorio-comisiones/datos/cron.log 2>&1
   ```

- La hora del cron (`0 9`) es la del servidor. La fecha que se compara con el calendario es la del contenedor, que usa la hora de la Ciudad de México.
- `-T` evita que Compose pida una terminal, porque cron no tiene.
- La línea no lleva tag: la versión se fija en `docker-compose.yml`, así que no cambia al actualizar.
- `datos/cron.log` guarda la salida de Docker, por ejemplo si falla la descarga de la imagen o falta el `.env`. La bitácora del recordatorio sigue en `datos/logs/`.
- En `docker-compose.yml` usa siempre un tag numérico, **nunca `:latest`**: así una publicación nueva no cambia producción sin que nadie lo decida.

### Actualizar de versión

1. Publica la versión nueva con `./publicar.sh X.Y.Z`.
2. En el servidor, cambia la línea `image:` de `/home/docker/recordatorio-comisiones/docker-compose.yml` al tag nuevo.
3. Descarga la imagen, para que la ejecución de las 08:00 no tenga que hacerlo:
   ```
   docker compose -f /home/docker/recordatorio-comisiones/docker-compose.yml pull
   ```
4. Prueba con `--prueba` (ver [Probar en el servidor](#probar-en-el-servidor)).

El crontab no se toca.

## Instalación con Python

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

4. **Configuración:** copia `.env.example` como `.env` y captura los valores (ver [Configuración](#configuración-env)).

5. **Prueba antes de activar** con `--prueba` (ver [Cómo probar](#cómo-probar)).

6. **Programar la ejecución diaria**
   - **Windows (Programador de tareas):** desencadenador *Diariamente* a las 8:00. Acción: `python.exe` con el argumento `C:\ruta\recordatorio_comisiones\main.py`. Marca *Ejecutar tanto si el usuario inició sesión como si no*.
   - **Linux (cron):** `0 9 * * * /usr/bin/python3 /ruta/recordatorio_comisiones/main.py`

   Fuera de Docker, la fecha de "hoy" es la del sistema operativo: revisa que la zona horaria del servidor sea la de México.

## Copia oculta

Con `CORREO_CCO` en el `.env`, cada recordatorio real se envía también, como copia oculta, a todas esas direcciones:

```
CORREO_CCO=comisiones@litoprocess.com,gerencia@litoprocess.com
```

- Cada dirección recibe **un correo por vendedor**: con 20 vendedores, cada copia oculta recibe 20 correos. Conviene usar pocas direcciones, porque más destinatarios por mensaje aumentan el riesgo de que Microsoft 365 limite el envío.
- El vendedor no ve las direcciones en copia oculta.
- Con `--prueba` no se aplica la copia oculta.
- Si una dirección no tiene `@`, el proceso no envía nada y termina con código `2`.
- Si el servidor rechaza solo una copia oculta, el vendedor queda como enviado y se avisa en el log. Si rechaza al vendedor, cuenta como error.
- Las copias ocultas no se anotan en `registro_envios.csv`.

## Logo del correo

El correo lleva el logo de Litoprocess incrustado en el mensaje (no como liga a una imagen externa), así que Outlook lo muestra sin pedir "descargar imágenes". Se toma de `recursos/logo_litoprocess.png` y se muestra a 160 px de ancho; el alto se calcula con la proporción del PNG.

Para reemplazarlo:

1. Guarda el logo nuevo como PNG de **320 px de ancho** (el doble del ancho mostrado, para pantallas de alta densidad), con fondo blanco o transparente.
2. Sustituye `recursos/logo_litoprocess.png` con el mismo nombre.
3. Prueba con `--prueba` y publica una versión nueva de la imagen Docker (`./publicar.sh X.Y.Z`): el logo viaja dentro de la imagen.

Si el archivo falta o no es un PNG válido, los correos se envían igual, sin logo, y la bitácora registra una vez por ejecución `No se pudo cargar el logo (...)`.

## Comportamiento

- En los días que no son de apertura, el proceso solo deja una línea en el log y termina.
- Si se ejecuta dos veces el mismo día, no repite el envío a quien ya lo recibió. Si alguien falló, se le vuelve a intentar. El registro se lleva por periodo (`AAAA-MM-Qn`) en `registro_envios.csv`, con las columnas `fecha_hora`, `periodo`, `nombre`, `correo`, `resultado` (`ENVIADO` o `ERROR`) y `detalle`.
- Si el servidor SMTP corta la conexión, se reconecta y reintenta una vez ese correo.
- Los vendedores en ALTA que no tengan correo válido se omiten y se avisa en el log.
- La conexión a la base se abre solo para leer y se cierra antes de enviar correos.
- Para agregar quincenas o vendedores basta con actualizar `calendarioCierres` o los agentes en la base. No hace falta tocar el código.

## Códigos de salida

| Código | Significado |
|---|---|
| `0` | Terminó sin errores, simulación terminada, o hoy no es fecha de apertura |
| `1` | Algún envío falló, o la quincena que abre no tiene fecha límite |
| `2` | Falta el `.env`, falta una variable obligatoria, hay una dirección inválida en `CORREO_CCO`, `CORREO_PRUEBA` o `--prueba`, se usó `--prueba` sin valor con `CORREO_PRUEBA` vacía, o hubo un error con la base de datos |

## Solución de problemas

| Síntoma | Causa probable y solución |
|---|---|
| `No se encontró el archivo de configuración` | Falta el `.env`. En Docker debe estar en `/home/docker/recordatorio-comisiones/config/.env`; si no existía, Docker crea en su lugar una carpeta vacía `config/.env`: bórrala y copia el `.env` ahí (ver [Preparar el servidor](#preparar-el-servidor)). |
| `Faltan variables obligatorias` | El `.env` no tiene alguna de las variables marcadas con — en [Configuración](#configuración-env). |
| `No se pudo conectar a … con el driver …` | El servidor de base no responde, el usuario o la contraseña son incorrectos, o el driver no está instalado. Comprueba el nombre con `odbcinst -q -d`. |
| `OpenSSL library could not be loaded` (macOS) | Ver [OpenSSL en macOS](#openssl-en-macos). |
| El contenedor no llega al SQL Server o al SMTP | El servidor no resuelve sus nombres desde la red de Docker. Agrega `network_mode: host` al servicio `recordatorio` en `docker-compose.yml`. |
| `the input device is not a TTY` | Falta `-T` en `docker compose ... run`. Cron no tiene terminal; usa la línea de `crontab.ejemplo`. |
| `No se pudo conectar al servidor SMTP` o error de autenticación | Revisa `SMTP_SERVIDOR`, `SMTP_PUERTO` y `SMTP_SEGURIDAD`. En Microsoft 365, la cuenta debe tener *SMTP AUTH* habilitado. |
| El correo llega sin logo | Busca `No se pudo cargar el logo` en la bitácora: indica la ruta y el motivo. Revisa que `recursos/logo_litoprocess.png` exista, sea un PNG y esté incluido en la versión de la imagen Docker que se ejecuta. Ver [Logo del correo](#logo-del-correo). |
| Un vendedor no recibió el correo | Busca su correo en `registro_envios.csv` y en la bitácora. Si quedó `ERROR`, basta con volver a ejecutar el mismo día: solo se reintentan los que fallaron. |

### OpenSSL en macOS

Error completo:

```
SSL Provider: [OpenSSL library could not be loaded, make sure OpenSSL 1.0, 1.1, or 3.0 is installed]
```

El driver `msodbcsql18` de Homebrew carga OpenSSL desde una ruta fija, `/opt/homebrew/opt/openssl/lib/`. Ese enlace apunta a la versión más reciente de OpenSSL en Homebrew, y desde OpenSSL 4 el driver ya no la acepta (solo 1.0, 1.1 o 3.x). Para comprobarlo:

```
ls -l /opt/homebrew/opt/openssl      # si apunta a openssl@4, es este problema
```

Solución: instala OpenSSL 3 (`brew install openssl@3`, si no está) e indícale al driver que lo use con `DYLD_LIBRARY_PATH`, que tiene prioridad sobre la ruta fija:

```
DYLD_LIBRARY_PATH=/opt/homebrew/opt/openssl@3/lib python main.py --fecha 2026-12-16 --prueba
```

Para no escribirlo cada vez, agrega `export DYLD_LIBRARY_PATH=/opt/homebrew/opt/openssl@3/lib` a tu `~/.zshrc`. `DYLD_FALLBACK_LIBRARY_PATH` no sirve aquí, porque la ruta fija se intenta antes. Otra alternativa es probar con la imagen Docker, que trae su propio driver y OpenSSL:

```
docker run --rm -v "$PWD/.env:/config/.env:ro" -v "$PWD:/datos" recordatorio-comisiones:local --fecha 2026-12-16 --prueba
```

Esto solo afecta a la Mac de desarrollo; la imagen Docker y los servidores Linux no tienen este problema.
