# SPEC 02 — Copia oculta configurable y prueba a varias direcciones

> **Estado:** Implementado
> **Depende de:** SPEC 01
> **Fecha:** 2026-12-14
> **Objetivo:** Agregar al recordatorio una copia oculta (CCO) configurada en `.env` para cada correo real, y permitir que `--prueba` envíe a una o más direcciones.

## Alcance

**Dentro:**

- Variable nueva `CORREO_CCO` en `.env`: cero, una o más direcciones separadas por coma.
- En un envío real, cada recordatorio llega también a todas las direcciones de `CORREO_CCO` como copia oculta. Con N vendedores, cada dirección CCO recibe N correos.
- `--prueba` acepta una o más direcciones separadas por coma (`--prueba a@x.com,b@x.com`). El uso actual con una sola dirección sigue funcionando igual.
- En modo prueba, cada recordatorio se envía una sola vez con todas las direcciones de prueba en el encabezado `To`.
- En modo prueba no se aplica la CCO.
- Con `--simular`, los `.eml` de `vista_previa/` no llevan encabezado `Bcc`.
- Validación: una dirección sin `@` en `CORREO_CCO` es error de configuración (código 2). Una dirección sin `@` en `--prueba` es error de argumentos. En ambos casos no se envía nada.
- Actualizar `.env.example` y `LEEME.md`.

**Fuera de alcance (para specs futuras):**

- Correo de resumen a los CCO al final de la ejecución.
- Lista de direcciones de prueba en `.env` (`CORREO_PRUEBA`) o `--prueba` sin valor.
- Copia visible (CC).
- Separadores distintos de la coma (`;`, saltos de línea).
- Cambios al texto o diseño del correo, incluido un contacto con liga `mailto:`.
- Registrar las direcciones CCO en `registro_envios.csv`.
- Cambiar que `--prueba` anote los envíos con `ERROR` en el registro (comportamiento heredado de la SPEC 01).
- Pruebas automatizadas.
- Cambios a `CLAUDE.md` o a `references/`.

## Modelo de datos

### Archivos que cambian

```
recordatorio_comisiones/
├── .env.example                      # + CORREO_CCO
├── LEEME.md                          # documenta CCO y --prueba múltiple
├── main.py                           # --prueba acepta lista separada por comas
├── utils/
│   ├── configuracion.py              # ConfigCorreo.cco
│   └── correos.py                    # NUEVO: parsear_direcciones()
└── service/
    └── recordatorio_service.py       # prueba como tupla, CCO en el sobre SMTP, rechazos parciales
```

`service/correo_service.py` no cambia. `armar_correo` sigue recibiendo `destino: str`.

### `utils/correos.py` (nuevo)

```python
class DireccionInvalida(ValueError): ...

def parsear_direcciones(texto: str) -> tuple[str, ...]:
    """'a@x.com, b@x.com,,' → ('a@x.com', 'b@x.com').
    Separa por coma, quita espacios, descarta vacíos y duplicados (sin distinguir mayúsculas),
    conserva el orden. Lanza DireccionInvalida si alguna no contiene '@'."""
```

### `ConfigCorreo` (`utils/configuracion.py`)

```python
@dataclass(frozen=True)
class ConfigCorreo:
    nombre_remitente: str
    url_sistema: str
    contacto: str
    cco: tuple[str, ...]   # () si CORREO_CCO está vacía o no existe
```

### `.env.example`

```
# Copia oculta de cada recordatorio real. Una o más direcciones separadas por coma.
# Vacía = sin copia oculta. No se aplica con --prueba.
CORREO_CCO=
```

`CORREO_CCO` es opcional y su valor por defecto es vacío.
Una dirección inválida produce `ErrorConfiguracion` con el texto `CORREO_CCO contiene una dirección inválida: '<valor>'`, y `main.py` sale con 2.

### `RecordatorioService.ejecutar`

```python
def ejecutar(self, hoy: dt.date, simular: bool = False,
             prueba: tuple[str, ...] | None = None) -> int: ...
```

- Encabezado `To` del mensaje: `", ".join(prueba)` en modo prueba, o `vendedor.correo` en envío real.
- Destinatarios del sobre SMTP (`to_addrs` de `send_message`):
  - Modo prueba: `list(prueba)`.
  - Envío real: `[vendedor.correo, *cfg.correo.cco]`.
- La CCO solo vive en el sobre SMTP. El mensaje nunca lleva encabezado `Bcc`, ni en el envío ni en la simulación.
- Al iniciar un envío real con CCO, la bitácora registra `Copia oculta a: <direcciones>`.

### Rechazos parciales del servidor

`send_message` devuelve un diccionario con los destinatarios rechazados cuando al menos uno fue aceptado.

- Si el vendedor (envío real) está entre los rechazados, el envío cuenta como `ERROR` en el registro y en el código de salida.
- Si solo se rechazó alguna dirección CCO, el envío cuenta como `ENVIADO` y la bitácora registra un warning `CCO rechazada por el servidor: <dirección>`.
- En modo prueba, si se rechaza alguna dirección de prueba, la bitácora registra un warning y el envío cuenta como exitoso si al menos una fue aceptada.

## Plan de implementación

1. **Parser de direcciones y `CORREO_CCO`.** Crear `utils/correos.py` con `parsear_direcciones` y `DireccionInvalida`. Agregar `cco` a `ConfigCorreo`, leer `CORREO_CCO` (por defecto vacío) en `cargar_configuracion` y convertir `DireccionInvalida` en `ErrorConfiguracion`. Agregar `CORREO_CCO=` a `.env.example`. El service aún no usa `cco`. Prueba manual: con `CORREO_CCO=sinarroba`, `python main.py --simular` sale con 2 y nombra la variable.
2. **`--prueba` con varias direcciones.** En `main.py`, `--prueba` usa `parsear_direcciones` como `type` de `argparse` y convierte `DireccionInvalida` en `ArgumentTypeError`. `RecordatorioService` recibe `prueba: tuple[str, ...] | None`, arma el encabezado `To` con `", ".join(prueba)` y pasa `to_addrs=list(prueba)` a `send_message`. El nombre del `.eml` en `--simular` sigue siendo la parte local del correo del vendedor. Actualizar el docstring y el `help` de `main.py`. Prueba manual: `python main.py --fecha <apertura> --simular --prueba a@x.com,b@x.com` genera `.eml` con `To: a@x.com, b@x.com`.
3. **CCO en el envío real y rechazos parciales.** En `_enviar`, cuando no es prueba, pasar `to_addrs=[v.correo, *cco]` en el envío y en el reintento. Revisar el diccionario que devuelve `send_message` según la sección "Rechazos parciales del servidor". Registrar `Copia oculta a: ...` al inicio cuando hay CCO. Prueba manual: envío real a un vendedor de prueba con `CORREO_CCO` apuntando a una cuenta propia.
4. **`LEEME.md`.** Documentar `CORREO_CCO` (incluido que cada CCO recibe un correo por vendedor), el uso de `--prueba` con varias direcciones y que la prueba no lleva CCO.

## Criterios de aceptación

- [ ] `.env.example` contiene `CORREO_CCO=` vacía con su comentario.
- [ ] Sin `CORREO_CCO` en el `.env`, o con valor vacío, el proceso se comporta igual que en la SPEC 01: los mensajes, los destinatarios y el registro son los mismos.
- [ ] Con `CORREO_CCO=sinarroba`, `python main.py --simular` registra un error que nombra `CORREO_CCO` y sale con código 2 sin consultar la base.
- [ ] `parsear_direcciones(" a@x.com , ,B@x.com,a@X.com ")` devuelve `("a@x.com", "B@x.com")`.
- [ ] `python main.py --prueba a@x.com,sinarroba` termina con error de `argparse` (código 2) sin consultar la base ni conectar a SMTP.
- [ ] `python main.py --prueba a@x.com` (una sola dirección) funciona igual que en la SPEC 01.
- [ ] Con `--prueba a@x.com,b@x.com` y N vendedores válidos, se hacen exactamente N envíos SMTP. Cada uno tiene `To: a@x.com, b@x.com` y `to_addrs` igual a esas dos direcciones.
- [ ] Con `--prueba` y `CORREO_CCO` con valor, ninguna dirección CCO aparece en `to_addrs`.
- [ ] Con `--prueba`, `registro_envios.csv` no recibe filas `ENVIADO`.
- [ ] En un envío real con `CORREO_CCO=c1@x.com,c2@x.com`, cada `send_message` recibe `to_addrs=[<correo del vendedor>, "c1@x.com", "c2@x.com"]`, también en el reintento tras reconexión.
- [ ] Ningún mensaje generado (enviado o `.eml` de `--simular`) contiene el encabezado `Bcc` ni las direcciones CCO en sus encabezados.
- [ ] En un envío real con CCO, la bitácora contiene una línea `Copia oculta a: c1@x.com, c2@x.com`.
- [ ] Si el servidor rechaza solo una dirección CCO, el vendedor queda `ENVIADO` en el registro y la bitácora tiene el warning `CCO rechazada por el servidor: <dirección>`.
- [ ] Si el servidor rechaza al vendedor y acepta las CCO, el vendedor queda `ERROR` en el registro y el código de salida es 1.
- [ ] El asunto, el texto plano y el HTML de cada mensaje son idénticos a los de la SPEC 01.
- [ ] `LEEME.md` documenta `CORREO_CCO`, el uso de `--prueba` con varias direcciones y que la prueba no lleva CCO.

## Decisiones

- **Sí:** CCO en cada recordatorio. Quien está en copia oculta puede comprobar qué recibió cada vendedor.
- **No:** correo de resumen a los CCO. Es otro mensaje con otro contenido y quedaría para otra spec.
- **Sí:** la CCO solo vive en el sobre SMTP (`to_addrs`), sin encabezado `Bcc`. Así el vendedor nunca ve las direcciones, el `.eml` de simulación queda sin `Bcc` como se pidió y `armar_correo` no cambia.
- **No:** mostrar `Bcc` en los `.eml` de `--simular`. Decisión del usuario.
- **Sí:** `--prueba` acepta direcciones separadas por coma en la línea de comandos. Es compatible con el uso actual de una sola dirección.
- **No:** `CORREO_PRUEBA` en `.env` ni `--prueba` sin valor. Decisión del usuario.
- **Sí:** en prueba, un solo correo por vendedor con todas las direcciones en `To`. N envíos en lugar de N × direcciones.
- **No:** CCO en modo prueba. Las personas en copia oculta no reciben ensayos.
- **Sí:** una dirección inválida detiene todo antes de enviar. Un error de captura en el `.env` o en la línea de comandos no debe pasar desapercibido.
- **No:** omitir direcciones inválidas con un warning. Un error así se perdería en la bitácora.
- **Sí:** solo la coma como separador. Es lo acordado. `;` u otros separadores quedan fuera.
- **Sí:** descartar duplicados en `parsear_direcciones`. Evita que la misma cuenta reciba dos copias del mismo mensaje.
- **Sí:** un rechazo solo de CCO no convierte el envío en `ERROR`. El registro de envíos es por vendedor y el vendedor sí lo recibió.
- **Sí:** `parsear_direcciones` vive en `utils/correos.py`. La usan `configuracion.py` y `main.py`, así que es una utilidad compartida.
- **No:** guardar las CCO en `registro_envios.csv`. El formato del registro se mantiene igual que en la SPEC 01.

## Riesgos

| Riesgo | Mitigación |
| --- | --- |
| Cada dirección CCO recibe un correo por vendedor (18 vendedores = 18 correos) y puede llenar su buzón o parecer spam | Se documenta en `LEEME.md` y en el comentario de `.env.example`. |
| Más destinatarios por mensaje elevan el riesgo de que Microsoft 365 limite el envío | `SMTP_PAUSA_SEGUNDOS` sigue aplicando entre mensajes. Se documenta que conviene pocas direcciones CCO. |
| Un rechazo parcial no lanza excepción, y sin revisarlo el vendedor podría quedar como `ENVIADO` sin haberlo recibido | Se revisa el diccionario de rechazos que devuelve `send_message` (criterios de aceptación). |
| Alguien escribe `--prueba` con espacios (`a@x.com, b@x.com`) y la shell lo parte en dos argumentos | `LEEME.md` indica escribir la lista sin espacios o entre comillas. |

## Lo que **no** está en esta spec

- Correo de resumen a los CCO.
- Direcciones de prueba en `.env` o `--prueba` sin valor.
- Copia visible (CC).
- Separadores distintos de la coma.
- Cambios al texto o diseño del correo.
- Cambios al formato de `registro_envios.csv`.
- Pruebas automatizadas.

Cada uno de esos, si llega, va en su propia spec.
