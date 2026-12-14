# SPEC 03 — Cuentas de prueba en `.env` en lugar de vista previa

> **Estado:** Implementado
> **Depende de:** SPEC 01, SPEC 02 (`02-cco-y-prueba-multiple.md`), SPEC 02 (`02-imagen-docker-hub-y-cron.md`)
> **Fecha:** 2026-12-14
> **Objetivo:** Reemplazar `--simular` y la carpeta `vista_previa/` por un único modo `--prueba` que, sin valor, envía cada recordatorio a las cuentas de `CORREO_PRUEBA` del `.env`.

## Por qué existe esta spec

Hoy hay dos modos de prueba: `--simular`, que guarda un `.eml` por vendedor en `vista_previa/`, y `--prueba a@x.com,b@x.com`, que envía de verdad a las cuentas escritas en la línea de comandos.
Se quiere que los correos de prueba lleguen a un buzón y que las cuentas de prueba vivan en el `.env`, para no tener que escribirlas en cada ejecución ni en el `docker run`.

La SPEC 02 (`02-cco-y-prueba-multiple.md`) dejó fuera de alcance `CORREO_PRUEBA` y `--prueba` sin valor. Esta spec reabre esa decisión.

## Alcance

**Dentro:**

- Variable nueva `CORREO_PRUEBA` en `.env`: cero, una o más direcciones separadas por coma, con el mismo formato y el mismo parser que `CORREO_CCO`.
- `--prueba` sin valor envía cada recordatorio a las direcciones de `CORREO_PRUEBA`.
- `--prueba a@x.com,b@x.com` sigue funcionando y reemplaza a `CORREO_PRUEBA` en esa ejecución.
- Si se usa `--prueba` sin valor y `CORREO_PRUEBA` está vacía, el proceso termina con código 2 sin consultar la base ni conectar a SMTP.
- Una dirección sin `@` en `CORREO_PRUEBA` es error de configuración (código 2) en cualquier ejecución, también en la real.
- Se elimina el modo `--simular` y todo lo que escribe en `vista_previa/`.
- `--simular` sigue reconociéndose solo para terminar con código 2 y un mensaje que remite a `--prueba`. No aparece en `--help`.
- Al iniciar una ejecución de prueba, la bitácora registra a qué cuentas se envía.
- Actualizar `.env.example`, `LEEME.md` y el comentario del `Dockerfile`.

**Fuera de alcance (para specs futuras):**

- Un modo que solo consulte la base sin enviar correo (por ejemplo `--verificar`).
- Enviar un solo correo de muestra en lugar de uno por vendedor.
- Cambiar que `--prueba` anote los envíos con `ERROR` en el registro (comportamiento heredado de la SPEC 01).
- Copia oculta en modo prueba. Sigue sin aplicarse.
- Quitar `vista_previa/` de `.gitignore` y `.dockerignore`.
- Borrar carpetas `vista_previa/` que ya existan en servidores o equipos de desarrollo.
- Cambios al texto o diseño del correo.
- Cambios a `publicar.sh`, `crontab.ejemplo`, `CLAUDE.md`, `references/` o a specs anteriores.
- Pruebas automatizadas.

## Modelo de datos

### Archivos que cambian

```
recordatorio_comisiones/
├── .env.example                      # + CORREO_PRUEBA
├── Dockerfile                        # comentario de /datos sin vista_previa/
├── LEEME.md                          # --prueba con CORREO_PRUEBA, sin --simular ni vista_previa/
├── main.py                           # --prueba con valor opcional; --simular retirado
├── utils/
│   └── configuracion.py              # ConfigCorreo.prueba
└── service/
    └── recordatorio_service.py       # sin modo simular ni carpeta de vista previa
```

`utils/correos.py` y `service/correo_service.py` no cambian.

### `ConfigCorreo` (`utils/configuracion.py`)

```python
@dataclass(frozen=True)
class ConfigCorreo:
    nombre_remitente: str
    url_sistema: str
    contacto: str
    cco: tuple[str, ...]
    prueba: tuple[str, ...]   # () si CORREO_PRUEBA está vacía o no existe
```

`CORREO_PRUEBA` es opcional y su valor por defecto es vacío.
Una dirección inválida produce `ErrorConfiguracion` con el texto `CORREO_PRUEBA contiene una dirección inválida: '<valor>'`, y `main.py` sale con 2.

### `.env.example`

```
# Cuentas que reciben los correos de una ejecución con --prueba (sin valor).
# Una o más direcciones separadas por coma. Cada cuenta recibe un correo por vendedor.
CORREO_PRUEBA=
```

### Opción `--prueba` (`main.py`)

| Uso | Destinatarios de la prueba |
| --- | --- |
| sin `--prueba` | Ninguno: envío real a los vendedores, igual que hoy |
| `--prueba` | `cfg.correo.prueba` (de `CORREO_PRUEBA`) |
| `--prueba a@x.com,b@x.com` | `("a@x.com", "b@x.com")`; `CORREO_PRUEBA` se ignora en esa ejecución |
| `--prueba ""` o `--prueba ,` | Error de `argparse` (código 2), como hoy |

- `--prueba` usa `nargs="?"` con `const=()`. La tupla vacía significa "tomar `CORREO_PRUEBA`".
- `main.py` resuelve las cuentas después de cargar la configuración y antes de crear el service.
- Si la tupla resultante está vacía, `main.py` registra el error `--prueba sin direcciones y CORREO_PRUEBA está vacía en <ruta del .env>` y sale con 2.
- Al iniciar una prueba, la bitácora registra `Modo prueba: correos a <direcciones>`.

### Opción `--simular` retirada

```python
ap.add_argument("--simular", action="store_true", help=argparse.SUPPRESS)
# después de parse_args():
#   ap.error("--simular se eliminó; usa --prueba (envía a las cuentas de CORREO_PRUEBA)")
```

`ap.error` termina con código 2 antes de configurar la bitácora, cargar el `.env` o consultar la base.

### `RecordatorioService`

```python
class RecordatorioService:
    def __init__(self, cfg: Configuracion, calendario: CalendarioRepository,
                 agentes: AgentesRepository, registro: RegistroEnviosRepository): ...

    def ejecutar(self, hoy: dt.date, prueba: tuple[str, ...] | None = None) -> int: ...
```

- Se eliminan el parámetro `simular`, el método `_simular` y `carpeta_vista_previa`.
- `_enviar` no cambia: en prueba, `To` es `", ".join(prueba)`, `to_addrs` es `list(prueba)` y no hay CCO.

### `--datos`

El `help` de `--datos` queda `Carpeta para registro_envios.csv y logs/ (por defecto la de main.py)`. `--datos` ya no tiene relación con `vista_previa/`.

## Plan de implementación

1. **`CORREO_PRUEBA` en la configuración.** Agregar `prueba` a `ConfigCorreo`, leer `CORREO_PRUEBA` (por defecto vacía) con `parsear_direcciones` en `cargar_configuracion` y convertir `DireccionInvalida` en `ErrorConfiguracion`. Agregar `CORREO_PRUEBA=` con su comentario a `.env.example`. El resto del código aún no la usa. Prueba manual: con `CORREO_PRUEBA=sinarroba`, `python main.py --fecha <apertura> --simular` sale con 2 y nombra la variable.
2. **`--prueba` con valor opcional.** En `main.py`, cambiar `--prueba` a `nargs="?"` con `const=()`. Resolver las cuentas con `CORREO_PRUEBA` cuando no hay valor, salir con 2 si quedan vacías y registrar `Modo prueba: correos a ...`. Actualizar el `help` y el docstring. Prueba manual: `python main.py --fecha <apertura> --prueba` con `CORREO_PRUEBA` capturada envía N correos a esas cuentas. Con `CORREO_PRUEBA` vacía sale con 2 sin consultar la base.
3. **Retirar `--simular`.** Ocultar `--simular` y terminar con `ap.error` si se usa. Quitar `simular`, `_simular` y `carpeta_vista_previa` de `RecordatorioService` y de `main.py`. Actualizar el `help` de `--datos`, el docstring de `main.py` y el comentario de `/datos` en el `Dockerfile`. Prueba manual: `python main.py --simular` sale con 2 y el mensaje que remite a `--prueba`, sin crear `logs/` nuevos ni consultar la base.
4. **`LEEME.md`.**
   - Documentar `CORREO_PRUEBA` en la tabla de configuración.
   - Documentar `--prueba` con y sin valor en la tabla de opciones y en "Cómo probar".
   - Quitar `--simular` y `vista_previa/` de la estructura, las opciones, los ejemplos de Docker, "Solución de problemas" y "OpenSSL en macOS".
   - Cambiar los comandos de prueba en el servidor a `--prueba`.
   - Agregar a "Códigos de salida" `CORREO_PRUEBA` inválida o vacía con `--prueba`.

## Criterios de aceptación

- [ ] `.env.example` contiene `CORREO_PRUEBA=` vacía con su comentario.
- [ ] Con `CORREO_PRUEBA=a@x.com,sinarroba`, cualquier ejecución (con o sin `--prueba`) registra un error que nombra `CORREO_PRUEBA` y sale con 2 sin consultar la base.
- [ ] Con `CORREO_PRUEBA=a@x.com,b@x.com` y N vendedores válidos, `python main.py --fecha <apertura> --prueba` hace exactamente N envíos SMTP. Cada uno tiene `To: a@x.com, b@x.com` y `to_addrs` igual a esas dos direcciones.
- [ ] Con `CORREO_PRUEBA=a@x.com` y `--prueba c@x.com,d@x.com`, cada envío tiene `to_addrs` igual a `["c@x.com", "d@x.com"]` y ninguno incluye `a@x.com`.
- [ ] Con `CORREO_PRUEBA` vacía o ausente, `python main.py --prueba` registra un error que nombra `CORREO_PRUEBA` y sale con 2 sin consultar la base ni conectar a SMTP.
- [ ] `python main.py --prueba ""` termina con error de `argparse` (código 2).
- [ ] En una ejecución de prueba, la bitácora contiene `Modo prueba: correos a <direcciones>`.
- [ ] Con `--prueba` y `CORREO_CCO` con valor, ninguna dirección CCO aparece en `to_addrs`.
- [ ] Con `--prueba`, `registro_envios.csv` no recibe filas `ENVIADO`.
- [ ] `python main.py --simular` (solo o con otras opciones) sale con 2, muestra un mensaje que menciona `--prueba` y no consulta la base.
- [ ] `python main.py --help` no muestra `--simular` y sí muestra `--prueba` con valor opcional.
- [ ] Ninguna ejecución crea la carpeta `vista_previa/`.
- [ ] `grep -rn "simular\|vista_previa" main.py service/` no devuelve resultados, salvo la definición oculta de `--simular` y su mensaje en `main.py`.
- [ ] Sin `--prueba`, el envío real se comporta igual que en la SPEC 02 (`02-cco-y-prueba-multiple.md`): mismos destinatarios, misma CCO y mismo registro.
- [ ] El asunto, el texto plano y el HTML de cada mensaje son idénticos a los de la SPEC 02 (`02-cco-y-prueba-multiple.md`).
- [ ] `docker run ... <imagen> --fecha <apertura> --prueba` con `CORREO_PRUEBA` en el `.env` montado envía a esas cuentas.
- [ ] `.gitignore` y `.dockerignore` siguen conteniendo `vista_previa/`.
- [ ] `LEEME.md` documenta `CORREO_PRUEBA` y `--prueba` con y sin valor, y no menciona `--simular` ni `vista_previa/`.

## Decisiones

- **Sí:** un solo modo de prueba, `--prueba`. Hoy `--simular` y `--prueba` hacen casi lo mismo. Uno solo es más fácil de explicar y de recordar.
- **No:** conservar `--simular` con otro comportamiento. Dos opciones que envían a cuentas de prueba confunden.
- **No:** eliminar `--prueba` con direcciones en la línea de comandos. Sirve para probar con otra cuenta sin editar el `.env`.
- **Sí:** las direcciones de la línea de comandos reemplazan a `CORREO_PRUEBA`, no se suman. Así se sabe exactamente quién recibe la prueba.
- **Sí:** `CORREO_PRUEBA` como nombre de la variable. Sigue el prefijo `CORREO_` de `CORREO_CCO` y `CORREO_CONTACTO`, con el mismo formato.
- **Sí:** un correo por vendedor en la prueba. Permite revisar el nombre y los datos de cada vendedor, igual que el `--prueba` actual.
- **No:** un solo correo de muestra. Menos ruido, pero no se revisa cada vendedor.
- **Sí:** `--prueba` sin cuentas es error de configuración antes de consultar la base. Una prueba nunca debe convertirse en envío real ni consultar la base sin necesidad.
- **Sí:** validar `CORREO_PRUEBA` siempre al cargar el `.env`, también en la ejecución real. Es coherente con `CORREO_CCO` y un error de captura no pasa desapercibido. Se acepta que una dirección mal escrita detenga producción hasta corregirla.
- **Sí:** `--simular` termina con un mensaje que remite a `--prueba`. Quien siga la documentación anterior entiende qué cambió.
- **No:** dejar el error genérico de `argparse` (`unrecognized arguments`). No explica qué usar en su lugar.
- **Sí:** conservar `vista_previa/` en `.gitignore` y `.dockerignore`. Una carpeta vieja con nombres y correos de vendedores nunca entra al repositorio ni a la imagen pública.
- **No:** un modo que solo consulte la base sin enviar. Va en otra spec si hace falta. La comprobación en el servidor se hace con `--prueba`.
- **Sí:** se acepta perder la vista previa sin conexión. Toda prueba necesita SMTP y deja N correos en los buzones de prueba.

## Riesgos

| Riesgo | Mitigación |
| --- | --- |
| Alguien escribe `python main.py --fecha <apertura>` creyendo que es una prueba y envía correo real a todos | Igual que hoy. `LEEME.md` muestra los comandos de prueba siempre con `--prueba`. |
| Una dirección mal escrita en `CORREO_PRUEBA` detiene el envío real del cron | Decisión aceptada. El error nombra la variable y queda en la bitácora y en `cron.log`. |
| Cada cuenta de prueba recibe N correos por ejecución (19 hoy) | Se documenta en `LEEME.md` y en el comentario de `.env.example`. |
| Scripts o notas que usan `--simular` dejan de funcionar | `--simular` termina con código 2 y un mensaje que remite a `--prueba`, sin consultar la base ni enviar nada. |
| Sin vista previa, probar en un equipo sin acceso al SMTP ya no es posible | Decisión aceptada. Un modo sin envío queda para otra spec. |
| La imagen Docker publicada (`1.0.0`) sigue aceptando `--simular` | El cambio llega con una nueva versión de la imagen. `crontab.ejemplo` no usa `--simular`, así que el cron no se ve afectado. |

## Lo que **no** está en esta spec

- Modo que solo consulte la base sin enviar correo.
- Un solo correo de muestra por prueba.
- Copia oculta en modo prueba.
- Cambios al registro de errores en modo prueba.
- Limpieza de `vista_previa/` en `.gitignore`, `.dockerignore` o carpetas existentes.
- Cambios al texto o diseño del correo.
- Cambios a `publicar.sh`, `crontab.ejemplo`, `CLAUDE.md`, `references/` o specs anteriores.
- Pruebas automatizadas.

Cada uno de esos, si llega, va en su propia spec.
