# SPEC 05 — Ejecución en el servidor con Docker Compose

> **Estado:** Implementado
> **Depende de:** SPEC 02 (`02-imagen-docker-hub-y-cron.md`), SPEC 03
> **Fecha:** 2026-12-14
> **Objetivo:** Ejecutar el recordatorio en el servidor con un `docker-compose.yml` versionado que vive en `/home/docker/recordatorio-comisiones`, y ajustar `publicar.sh`, `crontab.ejemplo` y `LEEME.md` a esa instalación.

## Por qué existe esta spec

La SPEC 02 (`02-imagen-docker-hub-y-cron.md`) instaló el recordatorio con `docker run` directo y rutas en `/opt/recordatorio-comisiones/`. También dejó Docker Compose fuera de alcance. Esta spec reabre esa decisión.

En el servidor, el recordatorio va a vivir en `/home/docker/recordatorio-comisiones`, con un `docker-compose.yml`.
Hoy `publicar.sh`, `crontab.ejemplo` y `LEEME.md` todavía muestran la línea de `docker run` con `/opt`.

Es una instalación nueva: no hay nada que migrar desde `/opt`.

## Alcance

**Dentro:**

- Nuevo `recordatorio_comisiones/docker-compose.yml` con un servicio `recordatorio`. En el servidor se copia con el mismo nombre.
- El tag de la imagen va fijo en el compose (`1.0.0` en el repositorio) y se cambia a mano al actualizar.
- Estructura en el servidor: `docker-compose.yml` en la raíz, el `.env` del recordatorio en `config/.env` y el registro y los logs en `datos/`.
- La red es la de Docker por defecto, como hoy.
- El cron ejecuta `docker compose -f /home/docker/recordatorio-comisiones/docker-compose.yml run --rm -T recordatorio`.
- `publicar.sh` solo cambia el mensaje final. Indica qué línea `image:` poner en el compose del servidor, el comando de prueba y la línea de cron.
- `crontab.ejemplo` cambia a la línea con compose.
- `.dockerignore` excluye `docker-compose.yml` de la imagen.
- `LEEME.md` reemplaza `/opt/recordatorio-comisiones` y `docker run` por la instalación con compose en `/home/docker/recordatorio-comisiones`.

**Fuera de alcance (para specs futuras):**

- Que `publicar.sh` modifique archivos (el compose del repositorio) o despliegue al servidor (ssh, scp, `docker compose pull` remoto).
- Tag de la imagen tomado de una variable (`${TAG_IMAGEN}`) o de un archivo `.env` de compose.
- `network_mode: host` por defecto. Solo se documenta como solución de problemas.
- Mantener `docker run` como alternativa documentada.
- Migrar una instalación existente desde `/opt/recordatorio-comisiones`.
- Servicios permanentes (`docker compose up`, `restart:`), cron dentro del contenedor u otro programador (systemd timers).
- Permisos o creación del usuario `docker` en el servidor.
- Cambios al `Dockerfile`, a `main.py`, a la configuración, a la lógica del recordatorio, a `CLAUDE.md`, a `references/` o a specs anteriores.
- Pruebas automatizadas.

## Modelo de datos

Esta spec no introduce estructuras de datos en el código. Agrega un archivo de compose y cambia rutas y mensajes.

### Archivos que aparecen o cambian

```
recordatorio_comisiones/
├── docker-compose.yml   # NUEVO
├── .dockerignore        # + docker-compose.yml
├── publicar.sh          # mensaje final: compose y cron nuevos
├── crontab.ejemplo      # línea con docker compose run
└── LEEME.md             # sección "Ejecución con Docker" con compose y /home/docker/...
```

### Carpeta en el servidor

```
/home/docker/recordatorio-comisiones/
├── docker-compose.yml   # copia del archivo del repositorio, con el tag en uso
├── config/
│   └── .env             # configuración del recordatorio (chmod 600)
└── datos/
    ├── registro_envios.csv
    ├── cron.log
    └── logs/
```

El `.env` va en `config/` y no junto al compose. Compose lee por sí solo el `.env` de su carpeta para interpolar `${...}`, y una contraseña con `$` lo rompería.

### `docker-compose.yml`

```yaml
# Recordatorio de autorización de comisiones.
# En el servidor: /home/docker/recordatorio-comisiones/docker-compose.yml
# Al publicar una versión nueva, cambia el tag de "image" a mano. No uses :latest.
name: recordatorio-comisiones

services:
  recordatorio:
    image: tonovarela/recordatorio-comisiones:1.0.0
    volumes:
      - ./config/.env:/config/.env:ro
      - ./datos:/datos
```

- Las rutas `./config` y `./datos` son relativas a la carpeta del compose, también cuando se usa `-f` desde otra carpeta.
- No hay `restart`, `ports`, `environment` ni `network_mode`. El `ENTRYPOINT` de la imagen ya fija `--env /config/.env --datos /datos`.
- `name:` fija el nombre del proyecto, sin depender del nombre de la carpeta.

### Comandos en el servidor

| Uso | Comando |
| --- | --- |
| Prueba | `docker compose -f /home/docker/recordatorio-comisiones/docker-compose.yml run --rm -T recordatorio --fecha 2026-12-16 --prueba` |
| Cron | `0 8 * * * docker compose -f /home/docker/recordatorio-comisiones/docker-compose.yml run --rm -T recordatorio >> /home/docker/recordatorio-comisiones/datos/cron.log 2>&1` |
| Descargar la versión nueva | `docker compose -f /home/docker/recordatorio-comisiones/docker-compose.yml pull` |

- `-T` evita que compose pida una terminal, porque cron no tiene.
- La línea de cron no lleva tag, así que no cambia al actualizar de versión.

### Mensaje final de `publicar.sh`

Constante nueva al inicio del script: `readonly RUTA_SERVIDOR="/home/docker/recordatorio-comisiones"`.
La parte "7. Resumen" queda así (con `$DOCKER_REPO`, `$TAG` y `$RUTA_SERVIDOR` sustituidos):

```
Publicado:
  <repo>:<tag>
  <repo>:latest
Tag git local creado: v<tag> (no se subió al remoto).

Para usarla en el servidor, en <ruta>/docker-compose.yml cambia la línea image: a:
    image: <repo>:<tag>
Después pruébala:
    docker compose -f <ruta>/docker-compose.yml run --rm -T recordatorio --fecha AAAA-MM-DD --prueba

Línea de cron (crontab -e en el servidor; no cambia entre versiones):
0 8 * * * docker compose -f <ruta>/docker-compose.yml run --rm -T recordatorio >> <ruta>/datos/cron.log 2>&1
```

Las validaciones, la construcción, la subida, el tag git y los códigos de salida no cambian.

### `crontab.ejemplo`

```
# Recordatorio de autorización de comisiones — todos los días a las 08:00 (hora del servidor).
# El tag de la imagen vive en docker-compose.yml: esta línea no cambia al actualizar de versión.
0 8 * * * docker compose -f /home/docker/recordatorio-comisiones/docker-compose.yml run --rm -T recordatorio >> /home/docker/recordatorio-comisiones/datos/cron.log 2>&1
```

## Plan de implementación

1. **`docker-compose.yml` y `.dockerignore`.**
   - Crear `recordatorio_comisiones/docker-compose.yml` con el contenido del modelo de datos.
   - Agregar `docker-compose.yml` a `.dockerignore`.
   - Prueba manual: `docker compose -f recordatorio_comisiones/docker-compose.yml config` termina con código 0 y muestra las rutas absolutas de `config/.env` y `datos`.
   - Prueba manual: `docker buildx build --platform linux/amd64 --load -t recordatorio-prueba recordatorio_comisiones` seguido de `docker run --rm --entrypoint ls recordatorio-prueba /app` no lista `docker-compose.yml`.
2. **`publicar.sh`.**
   - Agregar `RUTA_SERVIDOR` y reescribir "7. Resumen" como en el modelo de datos.
   - Actualizar el comentario de cabecera para mencionar que el mensaje final indica el tag para el compose.
   - Prueba manual: `bash -n publicar.sh` no da errores.
   - Prueba manual: `./publicar.sh`, `./publicar.sh latest` y `./publicar.sh 1.0.0` (tag git existente) salen con los mismos códigos que antes (2, 2 y 1).
3. **`crontab.ejemplo`.** Reemplazar la línea y los comentarios por los del modelo de datos.
4. **`LEEME.md`.**
   - En "Ejecución con Docker", la tabla de rutas indica que `/config/.env` viene de `config/.env` y `/datos` de `datos/` en `/home/docker/recordatorio-comisiones`.
   - Mencionar que se requiere el plugin `docker compose` (v2), comprobable con `docker compose version`.
   - "Publicar una versión": el script imprime el tag para el compose y la línea de cron.
   - "Preparar el servidor": crear `config/` y `datos/`, copiar `docker-compose.yml` con el tag en uso y copiar el `.env` a `config/.env` con `chmod 600`.
   - "Probar en el servidor" y "Programar en cron": usar los comandos de la tabla del modelo de datos.
   - "Actualizar de versión": cambiar `image:` en el compose, `docker compose ... pull`, probar con `--prueba`. El crontab no se toca.
   - "Solución de problemas": la fila de red indica agregar `network_mode: host` al servicio en `docker-compose.yml`. Agregar la fila `the input device is not a TTY`, que remite a `-T`.
   - Agregar `docker-compose.yml` a la tabla de "Estructura".
   - Quitar todas las menciones a `/opt/recordatorio-comisiones` y a `docker run` como forma de ejecutar en el servidor.

## Criterios de aceptación

- [ ] `recordatorio_comisiones/docker-compose.yml` existe, tiene un solo servicio `recordatorio` con `image: tonovarela/recordatorio-comisiones:1.0.0` y los montajes `./config/.env:/config/.env:ro` y `./datos:/datos`.
- [ ] `docker compose -f recordatorio_comisiones/docker-compose.yml config` termina con código 0.
- [ ] El compose no contiene `restart`, `network_mode`, `environment` ni `${`, y su línea `image:` no usa `:latest`. El comentario `No uses :latest.` de la cabecera se conserva.
- [ ] `.dockerignore` contiene `docker-compose.yml` y la imagen construida no tiene `/app/docker-compose.yml`.
- [ ] `bash -n recordatorio_comisiones/publicar.sh` termina con código 0.
- [ ] `publicar.sh` contiene `RUTA_SERVIDOR="/home/docker/recordatorio-comisiones"` y su resumen imprime `image: $DOCKER_REPO:$TAG`, el comando de prueba con `run --rm -T recordatorio --fecha AAAA-MM-DD --prueba` y la línea de cron con `docker compose -f`.
- [ ] La línea de cron que imprime `publicar.sh` es idéntica, salvo el repositorio, a la de `crontab.ejemplo` y a la de `LEEME.md`.
- [ ] `./publicar.sh` sin argumentos y `./publicar.sh latest` salen con 2; con un tag git existente sale con 1; los mensajes de error no cambian.
- [ ] `grep -rn "/opt/recordatorio-comisiones" recordatorio_comisiones/` no devuelve resultados.
- [ ] `grep -n "docker run" recordatorio_comisiones/crontab.ejemplo recordatorio_comisiones/publicar.sh` no devuelve resultados.
- [ ] En `LEEME.md`, `docker run` no aparece en "Opciones" ni en "Ejecución con Docker". Solo se admite en "OpenSSL en macOS", como prueba local en la Mac de desarrollo, no como forma de ejecutar en el servidor.
- [ ] `LEEME.md` documenta la carpeta `/home/docker/recordatorio-comisiones` con `docker-compose.yml`, `config/.env` y `datos/`, la prueba, el cron, la actualización de versión y las filas de red y TTY en "Solución de problemas".
- [ ] En el servidor, con la estructura de la spec, el comando de prueba con `--prueba` envía los correos a `CORREO_PRUEBA` y deja la bitácora en `/home/docker/recordatorio-comisiones/datos/logs/`.
- [ ] En el servidor, la línea de cron ejecutada a mano (sin terminal, p. ej. `… < /dev/null`) termina sin error de TTY y escribe en `datos/cron.log`.

## Decisiones

- **Sí:** `docker-compose.yml` versionado en el repositorio. La configuración del servidor queda documentada y revisable.
- **No:** compose solo en el servidor o generado por `publicar.sh`. No quedaría rastro de cómo se ejecuta.
- **Sí:** el archivo del repositorio se llama `docker-compose.yml`, igual que en el servidor, y trae el tag `1.0.0` como ejemplo, igual que `crontab.ejemplo`.
- **No:** `docker-compose.ejemplo.yml`. Mismo nombre en ambos lados es más fácil de copiar.
- **Sí:** tag fijo en el compose, cambiado a mano. Mantiene la regla de la SPEC 02: producción no cambia sin que alguien lo decida.
- **No:** tag desde una variable. Agrega otro archivo y la lectura automática del `.env` de compose.
- **Sí:** `publicar.sh` solo cambia su mensaje final. No toca archivos ni el servidor.
- **No:** que `publicar.sh` reescriba el tag del compose del repositorio. Dejaría el repositorio con cambios sin commit justo después de publicar.
- **No:** despliegue remoto desde `publicar.sh`. Requiere credenciales y acceso al servidor; va en otra spec si hace falta.
- **Sí:** `.env` del recordatorio en `config/.env`, no junto al compose. Compose interpreta el `.env` de su carpeta y una contraseña con `$` lo rompería.
- **Sí:** cron con `docker compose -f <ruta> run --rm -T recordatorio`. Una línea que no depende del directorio actual. `-T` porque cron no tiene terminal.
- **No:** `cd <ruta> && docker compose run`. Depende del `cd`.
- **Sí:** la línea de cron no lleva tag. Actualizar de versión solo toca el compose.
- **Sí:** `name: recordatorio-comisiones` en el compose. El proyecto no depende del nombre de la carpeta.
- **Sí:** red por defecto. Mismo comportamiento que el `docker run` actual; `network_mode: host` queda en "Solución de problemas".
- **Sí:** reemplazar `/opt` y `docker run` en toda la documentación. Una sola forma de ejecutar en el servidor evita confusiones.
- **No:** documentar `docker run` como alternativa.
- **Sí:** `docker-compose.yml` excluido de la imagen. No sirve dentro del contenedor.
- **Sí:** sin sección de migración desde `/opt`. Es una instalación nueva.

## Riesgos

| Riesgo | Mitigación |
| --- | --- |
| El servidor no tiene el plugin `docker compose` v2 (solo `docker-compose` v1 o nada) | `LEEME.md` pide comprobar `docker compose version` al preparar el servidor. |
| Alguien deja el `.env` junto al compose y no en `config/` | El montaje `./config/.env` no existe y Docker crea una carpeta con ese nombre. El recordatorio termina con código 2 por falta de configuración y queda en `cron.log`. `LEEME.md` muestra la estructura exacta. |
| El compose del servidor y el del repositorio se desincronizan (tag distinto) | Es esperado: el del repositorio es un ejemplo, como `crontab.ejemplo`. El tag en uso vive en el servidor. |
| El tag `1.0.0` del ejemplo es anterior a `CORREO_PRUEBA` y al diseño nuevo | `LEEME.md` ya advierte sobre `1.0.0`. Al preparar el servidor se pone el tag de la última versión publicada. |
| Al cambiar el tag en el compose, el cron de las 08:00 descarga la imagen nueva y tarda más | Igual que hoy con `docker run`. `LEEME.md` recomienda `docker compose ... pull` al actualizar. |
| `/home/docker` pertenece a otro usuario y el cron no puede escribir en `datos/` | El crontab se instala con el usuario dueño de la carpeta que ejecuta Docker. `LEEME.md` lo indica. |

## Lo que **no** está en esta spec

- Despliegue remoto o cambios automáticos al compose desde `publicar.sh`.
- Tag desde variables o archivos `.env` de compose.
- `docker run` como alternativa documentada.
- Migración desde `/opt/recordatorio-comisiones`.
- `docker compose up`, `restart:`, cron dentro del contenedor o systemd timers.
- Permisos o creación del usuario `docker`.
- Cambios al `Dockerfile`, al código, a `CLAUDE.md`, a `references/` o a specs anteriores.
- Pruebas automatizadas.

Cada uno de esos, si llega, va en su propia spec.
