# SPEC 04 — Nuevo diseño del correo con logo

> **Estado:** Implementado
> **Depende de:** SPEC 01, SPEC 03
> **Fecha:** 2026-12-14
> **Objetivo:** Rediseñar la parte HTML del correo de recordatorio según `references/images/template.png`, con el logo de Litoprocess incrustado y sin cambiar sus textos.

## Por qué existe esta spec

Hoy el correo tiene un encabezado azul `#1f4e79`, letra Arial y una tabla de fechas con bordes.
Se quiere que se vea como los demás correos automáticos de Litoprocess (`references/images/template.png`): fondo gris claro, una tarjeta blanca, el logo arriba, una etiqueta en mayúsculas, un título grande, un botón azul marino, una advertencia en naranja y una nota fuera de la tarjeta.

La SPEC 03 pide que el HTML de cada mensaje sea idéntico al de la SPEC 02 (`02-cco-y-prueba-multiple.md`). Esta spec cambia ese HTML a propósito. El asunto y el texto plano no cambian.

## Alcance

**Dentro:**

- Nuevo diseño de la parte HTML que arma `armar_correo` en `service/correo_service.py`.
- Logo de Litoprocess incrustado en el mensaje como imagen inline (`Content-ID`), desde `recordatorio_comisiones/recursos/logo_litoprocess.png`.
- Si el logo no existe o no es un PNG legible, el correo sale sin logo y la bitácora registra una advertencia una vez por ejecución.
- Tipografía del sistema: `-apple-system, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif`.
- Las fechas de apertura y límite se muestran en un bloque de dos filas, sin bordes, con la fecha límite en naranja.
- Debe verse bien en Outlook de escritorio para Windows, Outlook web y el nuevo Outlook, Gmail (web y móvil) y Apple Mail/iOS.
- Actualizar `LEEME.md`.

**Fuera de alcance (para specs futuras):**

- Cambios al texto de los párrafos, al saludo, a la firma o al asunto.
- Cambios a la parte de texto plano.
- Texto de vista previa oculto (*preheader*).
- Modo oscuro específico (`prefers-color-scheme`).
- Logo desde una URL pública o desde una variable del `.env`.
- Botón con esquinas redondeadas en Outlook de escritorio (VML).
- Una opción para generar el HTML sin enviar (se descartó en la SPEC 03).
- Actualizar `references/envio-recordatorio/ejemplo_correo.html`.
- Cambios a `Dockerfile`, `.dockerignore`, `.env.example`, `main.py`, `publicar.sh`, `crontab.ejemplo`, `CLAUDE.md`, `references/` o a specs anteriores.
- Pruebas automatizadas.

## Modelo de datos

### Archivos que aparecen o cambian

```
recordatorio_comisiones/
├── LEEME.md                          # recursos/ y "llega sin logo" en Solución de problemas
├── recursos/
│   └── logo_litoprocess.png          # NUEVO: lo proporciona el usuario
└── service/
    ├── correo_service.py             # Logo, cargar_logo, HTML nuevo, parte inline
    └── recordatorio_service.py       # carga el logo una vez por ejecución
```

El `Dockerfile` copia todo con `COPY . .`, así que `recursos/` entra a la imagen sin cambios.
`.dockerignore` y `.gitignore` no excluyen `recursos/`.

### Archivo del logo

- Ruta: `recordatorio_comisiones/recursos/logo_litoprocess.png`.
- PNG con fondo blanco o transparente, de 320 px de ancho (el doble del ancho mostrado, para pantallas de alta densidad).
- Se muestra a 160 px de ancho. El alto se calcula con la proporción del PNG.

### `Logo` y `cargar_logo` (`service/correo_service.py`)

```python
RUTA_LOGO = Path(__file__).resolve().parent.parent / "recursos" / "logo_litoprocess.png"
ANCHO_LOGO = 160  # px mostrados en el correo

@dataclass(frozen=True)
class Logo:
    datos: bytes
    ancho: int   # px mostrados (ANCHO_LOGO)
    alto: int    # px mostrados, proporcional al PNG

def cargar_logo(ruta: Path = RUTA_LOGO) -> Logo:
    """Lee el PNG y calcula el tamaño mostrado.
    Lanza ValueError si el archivo no empieza con la firma PNG o su encabezado IHDR no es válido;
    OSError si no se puede leer."""
```

- La firma es `b"\x89PNG\r\n\x1a\n"`. El ancho y el alto del PNG se leen del bloque IHDR (bytes 16 a 24, big-endian).
- `alto = round(ANCHO_LOGO * alto_png / ancho_png)`.
- No se agrega ninguna dependencia nueva.

### `armar_correo`

```python
def armar_correo(cfg_correo: ConfigCorreo, cfg_smtp: ConfigSmtp, vendedor: Vendedor,
                 quincena: Quincena, destino: str, logo: Logo | None = None) -> EmailMessage: ...
```

Estructura MIME:

| Con logo | Sin logo |
| --- | --- |
| `multipart/alternative` → `text/plain` + `multipart/related` (`text/html` + `image/png` inline) | `multipart/alternative` → `text/plain` + `text/html` |

- La imagen se agrega con `add_related` sobre la parte HTML, `Content-ID` de `make_msgid(domain="litoprocess.com")` y `Content-Disposition: inline; filename="logo_litoprocess.png"`.
- El HTML la referencia como `<img src="cid:...">` con atributos `width` y `height` de `Logo`, `alt="Litoprocess"` y `border="0"`.
- Sin logo, el HTML no tiene fila de logo ni `<img>`.

### Disposición del HTML (de arriba a abajo)

| Elemento | Contenido | Estilo |
| --- | --- | --- |
| Fondo | — | `#f3f4f6`, relleno vertical 32 px |
| Tarjeta | — | `#ffffff`, borde 1 px `#e5e7eb`, radio 8 px, ancho máximo 560 px, relleno 36 px |
| Logo | Imagen inline (solo si hay logo) | 160 px de ancho, 28 px de espacio debajo |
| Etiqueta | `AUTORIZACIÓN DE COMISIONES` (escrito en mayúsculas en el HTML) | 12 px, `#6b7280`, `letter-spacing:1.5px` |
| Título | El periodo, p. ej. `1ª quincena de diciembre 2026` | 22 px, negrita, `#111827`, interlineado 1.3 |
| Saludo | `Hola, {nombre}:` | Texto base |
| Párrafo | `Te recordamos que ya está abierto el periodo para autorizar tus comisiones de la <strong>{periodo}</strong> en el Sistema de Comisiones.` | Texto base |
| Bloque de fechas | Fila 1: `Fecha de apertura` / `{apertura}`. Fila 2: `Fecha límite` / `{limite}` | Etiqueta 14 px `#6b7280`; valor en negrita `#111827`; el valor de la fecha límite en `#b45309`. Sin bordes, relleno 6 px por fila |
| Botón (solo si `CORREO_URL_SISTEMA` tiene valor) | `Ir al Sistema de Comisiones` | Celda de tabla con `bgcolor="#172069"`, texto `#ffffff` 15 px negrita, relleno 14 × 28 px, radio 6 px |
| Advertencia | `Después de la fecha límite ya no podrás autorizar comisiones de este periodo.` | 14 px, `#b45309` |
| Contacto | `Si tienes dudas, comunícate con {contacto}.` | 14 px, `#6b7280` |
| Separador | — | Línea 1 px `#e5e7eb` a todo el ancho de la tarjeta |
| Firma | `Saludos,<br>Litoprocess` | 14 px, `#6b7280`, relleno 20 × 36 px |
| Nota exterior | `Este es un mensaje automático, por favor no respondas a este correo.` | Fuera de la tarjeta, centrada, 12 px, `#9ca3af` |

- Texto base: 15 px, `#1f2937`, interlineado 1.6, fuente del sistema.
- Todos los estilos van en línea (`style="..."`) y la maquetación usa tablas (`role="presentation"`). No hay `<style>` ni clases.
- La tarjeta usa `width="100%"` con `max-width:560px`, envuelta en una tabla fantasma de 560 px solo para Outlook (`<!--[if mso]>...<![endif]-->`).
- En Outlook de escritorio, la tarjeta y el botón se ven con esquinas rectas. Se acepta.
- Todo valor variable pasa por `html.escape`, igual que hoy.

### `RecordatorioService._enviar`

- Antes de conectar a SMTP llama a `cargar_logo()` una sola vez.
- Si falla (`OSError` o `ValueError`), registra `No se pudo cargar el logo (<ruta>): <motivo>. Los correos se envían sin logo.` como `warning` y usa `logo = None`.
- Pasa `logo` a `armar_correo` en cada envío, también en el reintento.
- No cambian los destinatarios, la CCO, el registro, los reintentos ni los códigos de salida.

## Plan de implementación

1. **Logo y su cargador.** Agregar `recursos/logo_litoprocess.png` con el archivo que proporcione el usuario. Agregar `RUTA_LOGO`, `ANCHO_LOGO`, `Logo` y `cargar_logo` a `correo_service.py`. Todavía nadie los usa. Prueba manual: `python -c "from service.correo_service import cargar_logo; print(cargar_logo())"` muestra un ancho de 160 y un alto proporcional. Con una ruta a un `.txt`, lanza `ValueError`.
   - Si el usuario aún no entrega el PNG, el paso se cierra sin el archivo y los pasos siguientes prueban la ruta sin logo.
2. **HTML nuevo sin logo.** Reescribir la parte HTML de `armar_correo` con la disposición de la tabla anterior y agregar el parámetro `logo` (por defecto `None`, todavía sin uso). El texto plano no cambia. Prueba manual: `python main.py --fecha <apertura> --prueba` llega con el diseño nuevo y sin logo. Con `CORREO_URL_SISTEMA` vacía no aparece el botón.
3. **Logo inline.** En `armar_correo`, cuando `logo` no es `None`, agregar la fila del logo y la parte `image/png` con `add_related`. En `RecordatorioService._enviar`, cargar el logo una vez, registrar la advertencia si falla y pasarlo a cada `armar_correo`. Prueba manual: `--prueba` llega con logo. Si se renombra temporalmente el PNG, llega sin logo y la bitácora tiene una sola advertencia.
4. **`LEEME.md`.** Agregar `recursos/` a la tabla de estructura ("Logo que se incrusta en el correo"). Explicar cómo reemplazar el logo: mismo nombre, PNG de 320 px de ancho y una nueva versión de la imagen Docker. Agregar a "Solución de problemas" la fila "El correo llega sin logo", que remite a la advertencia de la bitácora.
5. **Revisión visual.** Enviar con `--prueba` a una cuenta de cada cliente: Outlook de escritorio para Windows, Outlook web o nuevo Outlook, Gmail web, Gmail móvil y Apple Mail o iOS. Comparar contra `references/images/template.png` y corregir lo que se rompa.

## Criterios de aceptación

- [ ] `recordatorio_comisiones/recursos/logo_litoprocess.png` existe en el repositorio y es un PNG válido.
- [ ] `cargar_logo()` devuelve `Logo` con `ancho == 160` y un `alto` igual a `round(160 * alto_png / ancho_png)`.
- [ ] `cargar_logo(<ruta a un archivo que no es PNG>)` lanza `ValueError`; `cargar_logo(<ruta inexistente>)` lanza `OSError`.
- [ ] Con logo, el mensaje es `multipart/alternative` con `text/plain` y `multipart/related`, y ese `multipart/related` contiene `text/html` y una parte `image/png` inline cuyo `Content-ID` aparece como `cid:` en el HTML.
- [ ] Sin logo, el mensaje es `multipart/alternative` con `text/plain` y `text/html`, y el HTML no contiene `<img`.
- [ ] Con el PNG ausente, `python main.py --fecha <apertura> --prueba` envía los N correos sin logo, la bitácora contiene exactamente una línea `No se pudo cargar el logo` y el código de salida es el mismo que con logo.
- [ ] El HTML contiene, en este orden: `AUTORIZACIÓN DE COMISIONES`, el periodo, `Hola, {nombre}:`, el párrafo del periodo, `Fecha de apertura`, `Fecha límite`, el botón (si hay URL), la advertencia, el contacto, `Saludos,` y la nota de mensaje automático.
- [ ] Con `CORREO_URL_SISTEMA` vacía, el HTML no contiene `Ir al Sistema de Comisiones` ni `href`.
- [ ] El HTML no contiene `<style`, `class=` ni `#1f4e79`.
- [ ] La fecha límite y la advertencia usan `#b45309`; el botón usa `#172069`.
- [ ] Un nombre de vendedor con `<` o `&` aparece escapado en el HTML.
- [ ] El asunto y la parte `text/plain` son idénticos byte a byte a los de la SPEC 03 para el mismo vendedor y la misma quincena.
- [ ] Los destinatarios, la CCO, el registro en `registro_envios.csv` y los códigos de salida son iguales a los de la SPEC 03.
- [ ] En Outlook de escritorio para Windows, Outlook web o nuevo Outlook, Gmail web, Gmail móvil y Apple Mail o iOS, el correo de `--prueba` muestra el logo sin pedir "descargar imágenes", la tarjeta no supera 560 px y en móvil no tiene desplazamiento horizontal.
- [ ] `docker build` seguido de `docker run ... --fecha <apertura> --prueba` envía correos con logo.
- [ ] `LEEME.md` documenta `recursos/`, cómo reemplazar el logo y la fila "El correo llega sin logo".

## Decisiones

- **Sí:** logo incrustado inline con `Content-ID`. Se ve en Outlook sin pedir permiso para descargar imágenes y no depende de un servidor externo.
- **No:** logo desde una URL pública. Outlook bloquea imágenes externas por defecto y agrega una dependencia de un servidor web.
- **No:** logo solo con texto HTML. Siempre se ve, pero no es el logo real.
- **Sí:** si falta el logo, se envía sin él con una advertencia. El recordatorio importa más que el logo y un archivo faltante no debe detener el cron.
- **No:** tratar el logo faltante como error de configuración (código 2). Detendría el envío real por un elemento visual.
- **Sí:** cargar el logo una vez por ejecución en `_enviar`, no por cada correo. Una sola lectura y una sola advertencia en la bitácora.
- **Sí:** ruta fija `recursos/logo_litoprocess.png`, sin variable en el `.env`. El logo viaja con el código y con la imagen Docker; no es configuración del servidor.
- **Sí:** leer el tamaño del PNG para fijar `width` y `height`. Outlook de escritorio necesita ambos atributos para no deformar la imagen. No requiere dependencias nuevas.
- **Sí:** se conservan los textos actuales y se acomodan en la estructura del template. Cambiar el diseño y el texto a la vez hace más difícil revisar el cambio.
- **Sí:** etiqueta `AUTORIZACIÓN DE COMISIONES` y el periodo como título. Es lo que más importa al abrir el correo.
- **Sí:** el título conserva mayúsculas y minúsculas (`1ª quincena de diciembre 2026`). En el template va en mayúsculas porque es el nombre de una orden, que es un dato; aquí es una frase.
- **Sí:** bloque de fechas de dos filas sin bordes y la fecha límite en naranja. Las fechas son el dato principal y se distinguen del resto del texto.
- **No:** fechas dentro del párrafo. Se parece más al template, pero las fechas se leen menos.
- **No:** conservar la tabla con bordes. No combina con el diseño nuevo.
- **Sí:** el contacto en gris pequeño, en el lugar de la línea de "Adjuntos" del template, y la firma `Saludos, Litoprocess` en el pie de la tarjeta.
- **Sí:** el texto plano no cambia. Solo cambia la parte visual.
- **Sí:** el botón conserva `Ir al Sistema de Comisiones`. Es coherente con el texto plano, que no cambia.
- **Sí:** tipografía del sistema. Es la del template y no se cargan fuentes externas.
- **Sí:** se aceptan esquinas rectas en Outlook de escritorio. Las esquinas redondeadas con VML agregan mucho código para un detalle visual.
- **No:** actualizar `references/envio-recordatorio/ejemplo_correo.html`. `references/` es material de referencia y no se modifica.

## Riesgos

| Riesgo | Mitigación |
| --- | --- |
| Outlook de escritorio para Windows deforma el diseño (ancho, márgenes, botón) | Maquetación con tablas, estilos en línea, tabla fantasma de 560 px y `bgcolor` en el botón. Se revisa en el paso 5. |
| El PNG pesa mucho y cada vendedor recibe una copia | El logo debe medir 320 px de ancho. Con un PNG optimizado, el mensaje crece pocos KB. |
| La imagen Docker se construye sin `recursos/` | El correo sale sin logo y la bitácora lo avisa. El criterio de `docker run` lo comprueba antes de publicar. |
| Algunos filtros de spam penalizan los correos con imágenes | Es una sola imagen pequeña inline en un correo con texto. Se revisa en las cuentas de prueba que no llegue a correo no deseado. |
| Gmail recorta mensajes de más de 102 KB y muestra "Ver mensaje completo" | El HTML sin imagen pesa pocos KB. La imagen inline no cuenta para ese límite. |
| Alguien reemplaza el logo con un PNG de otra proporción | El alto se calcula del PNG, así que no se deforma. `LEEME.md` indica el ancho recomendado. |

## Lo que **no** está en esta spec

- Cambios a textos, saludo, firma, asunto o texto plano.
- *Preheader* y modo oscuro específico.
- Logo desde URL o desde el `.env`.
- Esquinas redondeadas en Outlook de escritorio.
- Generar el HTML sin enviar.
- Cambios a `references/`, `Dockerfile`, `.env.example`, `main.py`, `publicar.sh`, `crontab.ejemplo`, `CLAUDE.md` o specs anteriores.
- Pruebas automatizadas.

Cada uno de esos, si llega, va en su propia spec.
