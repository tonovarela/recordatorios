# SPEC 01 — Recordatorio de comisiones con datos desde SQL Server

> **Estado:** Implementado
> **Depende de:** ninguna
> **Fecha:** 2026-12-14
> **Objetivo:** Reescribir el recordatorio de autorización de comisiones como un proyecto Python nuevo en capas (`utils`, `repository`, `service`, `main`) que lee agentes y calendario desde SQL Server con configuración en `.env`.

## Por qué existe esta spec

La implementación de referencia (`references/envio-recordatorio/enviar_recordatorio.py`) lee los datos de Google Sheets y concentra todo en un solo archivo.
Los datos reales viven en SQL Server (`ComisionesFacturas`), como muestra `qry_Recordatorio.sql`.
El proyecto nuevo cambia la fuente de datos a la base y separa responsabilidades por capas.
El comportamiento visible (cuándo se envía, a quién, qué dice el correo, idempotencia y bitácora) se conserva.

## Alcance

**Dentro:**

- Proyecto nuevo en `recordatorio_comisiones/` en la raíz del repo. `references/` no se modifica.
- Lectura de datos con `pyodbc` contra SQL Server, autenticación usuario/contraseña SQL.
- Toda la configuración (BD, SMTP, remitente, URL, contacto) en un archivo `.env` cargado con `python-dotenv`. Desaparece `config.ini`.
- Estructura en cuatro capas: `utils/`, `repository/`, `service/` y `main.py`.
- Dataclasses `Vendedor` y `Quincena` en `repository/modelos.py`.
- Opciones de CLI: `--fecha`, `--simular`, `--prueba CORREO` y `--env RUTA` (sustituye a `--config`).
- Registro de envíos en `registro_envios.csv` local, con el mismo formato y la misma clave de periodo `AAAA-MM-Qn` que la referencia.
- Bitácora en `logs/recordatorio_AAAAMM.log` más salida a consola, igual que la referencia.
- Correo (asunto, texto plano y HTML) idéntico al de la referencia.
- `requirements.txt`, `.env.example`, `.gitignore` y `LEEME.md` con instrucciones de instalación (incluido el driver ODBC).

**Fuera de alcance (para specs futuras):**

- Fuente de datos CSV o Google Sheets. Solo existe el repository de SQL Server.
- Pruebas automatizadas (pytest). La verificación es manual con `--simular` y `--prueba`.
- Registro de envíos en una tabla de la BD. Cualquier escritura en la base.
- Autenticación Windows (`Trusted_Connection`).
- Plantilla HTML en archivo aparte o cambios al texto del correo.
- SQLAlchemy u otro ORM.
- Empaquetado (`pyproject.toml`), Docker o instalador de la tarea programada.
- Modificar `CLAUDE.md` del repo.

## Modelo de datos

### Estructura de archivos

```
recordatorio_comisiones/
├── main.py
├── requirements.txt              # pyodbc, python-dotenv
├── .env.example
├── .gitignore                    # .env, registro_envios.csv, logs/, vista_previa/, __pycache__/
├── LEEME.md
├── utils/
│   ├── __init__.py
│   ├── configuracion.py          # carga .env → Configuracion
│   ├── bitacora.py               # configurar_bitacora(base: Path)
│   ├── fechas.py                 # DIAS, MESES, fecha_larga()
│   └── texto.py                  # nombre_propio()
├── repository/
│   ├── __init__.py
│   ├── modelos.py                # Vendedor, Quincena
│   ├── conexion.py               # abrir_conexion(cfg_bd) → pyodbc.Connection
│   ├── calendario_repository.py  # CalendarioRepository.quincena_que_abre(fecha)
│   ├── agentes_repository.py     # AgentesRepository.vendedores_alta()
│   └── registro_envios_repository.py  # RegistroEnviosRepository (CSV)
└── service/
    ├── __init__.py
    ├── correo_service.py         # armar_correo(), conectar_smtp()
    └── recordatorio_service.py   # RecordatorioService.ejecutar() → código de salida
```

### Modelos (`repository/modelos.py`)

```python
@dataclass(frozen=True)
class Vendedor:
    nombre: str        # viene de v_listAgentesComisiones.nombreAgente
    correo: str        # "" si la columna es NULL

@dataclass(frozen=True)
class Quincena:
    anio: int
    mes: int
    quincena: int      # 1 o 2
    apertura: date
    limite: date | None  # None si fechaLimiteVendedor es NULL

    @property
    def periodo(self) -> str:   # "2026-12-Q2", clave del registro de envíos
        ...
```

### Configuración (`utils/configuracion.py`)

```python
@dataclass(frozen=True)
class ConfigBD:
    driver: str; servidor: str; puerto: int; nombre: str
    usuario: str; contrasena: str; confiar_certificado: bool

@dataclass(frozen=True)
class ConfigSmtp:
    servidor: str; puerto: int; seguridad: str  # ssl | starttls | ninguna
    usuario: str; contrasena: str; pausa_segundos: float

@dataclass(frozen=True)
class ConfigCorreo:
    nombre_remitente: str; url_sistema: str; contacto: str

@dataclass(frozen=True)
class Configuracion:
    bd: ConfigBD; smtp: ConfigSmtp; correo: ConfigCorreo
```

### Variables del `.env` (`.env.example`)

```
DB_DRIVER=ODBC Driver 18 for SQL Server
DB_SERVIDOR=
DB_PUERTO=1433
DB_NOMBRE=ComisionesFacturas
DB_USUARIO=
DB_CONTRASENA=
DB_CONFIAR_CERTIFICADO=si

SMTP_SERVIDOR=smtp.office365.com
SMTP_PUERTO=587
SMTP_SEGURIDAD=starttls
SMTP_USUARIO=noreply@litoprocess.com
SMTP_CONTRASENA=
SMTP_PAUSA_SEGUNDOS=1

CORREO_NOMBRE_REMITENTE=Administracion Litoprocess
CORREO_URL_SISTEMA=
CORREO_CONTACTO=el área de Comisiones
```

Obligatorias: `DB_SERVIDOR`, `DB_NOMBRE`, `DB_USUARIO`, `DB_CONTRASENA`, `SMTP_SERVIDOR`, `SMTP_PUERTO`, `SMTP_USUARIO`.
Las demás tienen el valor por defecto mostrado.
`SMTP_CONTRASENA` vacía significa "no hacer login", igual que la referencia.

### Consultas (`repository/`)

Siempre parametrizadas con `?`. Nunca se arma SQL concatenando valores.

- Calendario: `SELECT TOP 1 anio, mes, quincena, fechaAperturaVendedor, fechaLimiteVendedor FROM calendarioCierres WHERE CAST(fechaAperturaVendedor AS date) = ? ORDER BY anio, mes, quincena`
- Agentes: `SELECT nombreAgente, correo FROM v_listAgentesComisiones WHERE estatus = 'ALTA' ORDER BY nombreAgente`

Las columnas de fecha son `date`/`datetime`. Si `pyodbc` devuelve `datetime`, el repository lo convierte con `.date()`.
`parse_fecha` con múltiples formatos no se porta.

### Códigos de salida de `main.py`

- `0`: envío terminado sin errores, simulación terminada, o la fecha no es de apertura.
- `1`: al menos un envío falló, o la quincena que abre no tiene fecha límite.
- `2`: falta el `.env`, falta una variable obligatoria o no se pudo conectar a la BD.

## Plan de implementación

1. **Esqueleto.** Crear `recordatorio_comisiones/` con `requirements.txt`, `.gitignore`, `.env.example`, los `__init__.py` de `utils/`, `repository/` y `service/`, y un `main.py` con `argparse` (`--fecha`, `--simular`, `--prueba`, `--env`) que solo registra los argumentos y sale con 0. Prueba manual: `python main.py --help` muestra las cuatro opciones.
2. **`utils/`.** Implementar `fechas.py` (`DIAS`, `MESES`, `fecha_larga`) y `texto.py` (`nombre_propio`) copiando la lógica de la referencia. Implementar `bitacora.py` (archivo mensual en `logs/` más consola). Implementar `configuracion.py`: carga el `.env` de la ruta de `--env` (por defecto `recordatorio_comisiones/.env`) y valida las variables obligatorias. `main.py` carga la configuración y la bitácora. Prueba manual: sin `.env`, `main.py` registra qué falta y sale con 2.
3. **Conexión y modelos.** Implementar `repository/modelos.py` y `repository/conexion.py`. La cadena de conexión usa `DRIVER`, `SERVER=servidor,puerto`, `DATABASE`, `UID`, `PWD` y `TrustServerCertificate=yes` cuando `DB_CONFIAR_CERTIFICADO=si`. Un error de `pyodbc` se registra sin mostrar la contraseña y `main.py` sale con 2. Prueba manual: con un `.env` válido la conexión abre y cierra.
4. **Repositories de lectura.** Implementar `CalendarioRepository.quincena_que_abre(fecha) -> Quincena | None` y `AgentesRepository.vendedores_alta() -> list[Vendedor]`. `main.py` registra la quincena encontrada y cuántos vendedores en ALTA hay. La conexión se cierra al terminar de leer. Prueba manual: `python main.py --fecha 2026-12-16` registra la quincena y el conteo.
5. **Registro de envíos.** Implementar `RegistroEnviosRepository` con `ya_enviados(quincena) -> set[str]` y `registrar(quincena, vendedor, resultado, detalle="")`. Mismo archivo (`registro_envios.csv` en `recordatorio_comisiones/`), mismas columnas y misma clave que la referencia. Aún no se usa desde `main.py`.
6. **Correo.** Implementar `service/correo_service.py` con `armar_correo(cfg_correo, cfg_smtp, vendedor, quincena, destino) -> EmailMessage` y `conectar_smtp(cfg_smtp)`, portando el texto y el HTML sin cambios. Prueba manual: generar un mensaje y compararlo con el de la referencia (criterio de aceptación).
7. **Orquestación.** Implementar `RecordatorioService` con la lógica de `main()` de la referencia, en este orden: buscar la quincena, validar la fecha límite, obtener vendedores, filtrar los que no tienen `@` en el correo (warning en bitácora), y luego simular o enviar con reconexión y un reintento, pausa entre mensajes y registro. `main.py` queda en: parsear argumentos, cargar configuración y bitácora, construir repositories y service, y llamar a `sys.exit(servicio.ejecutar(...))`. Prueba manual: `python main.py --fecha 2026-12-16 --simular`.
8. **`LEEME.md`.** Documentar la instalación (Python 3.10+, ODBC Driver 18 for SQL Server, `pip install -r requirements.txt`), copiar `.env.example` a `.env`, los comandos de prueba (`--simular`, `--prueba`) y la programación diaria (Programador de tareas / cron), en español.

## Criterios de aceptación

- [ ] Existe `recordatorio_comisiones/` con exactamente las carpetas `utils/`, `repository/`, `service/` y el archivo `main.py` como punto de entrada.
- [ ] `references/envio-recordatorio/` no tiene ningún cambio.
- [ ] Ningún archivo del proyecto nuevo importa `gspread` ni lee `config.ini`.
- [ ] `requirements.txt` lista `pyodbc` y `python-dotenv`, y nada más.
- [ ] `.env.example` contiene todas las variables de la sección "Variables del `.env`" y ninguna contraseña con valor.
- [ ] `.gitignore` excluye `.env`, `registro_envios.csv`, `logs/`, `vista_previa/` y `__pycache__/`.
- [ ] `python main.py --help` muestra `--fecha`, `--simular`, `--prueba` y `--env`.
- [ ] Sin archivo `.env`, `python main.py` registra el error y sale con código 2.
- [ ] Con `DB_CONTRASENA` incorrecta, `python main.py --simular` sale con código 2 y la contraseña no aparece en consola ni en `logs/`.
- [ ] `python main.py --fecha <fecha que no es de apertura> --simular` registra "no es fecha de apertura" y sale con código 0 sin crear `vista_previa/`.
- [ ] `python main.py --fecha <fecha de apertura> --simular` crea en `vista_previa/` un `.eml` por cada vendedor en ALTA con correo válido, y no se conecta a SMTP.
- [ ] El número de `.eml` generados es igual al número de filas de `SELECT nombreAgente, correo FROM v_listAgentesComisiones WHERE estatus = 'ALTA'` cuyo correo contiene `@`.
- [ ] Para el mismo `Vendedor`, `Quincena` y configuración, el asunto, el texto plano y el HTML que produce `armar_correo` son idénticos byte a byte a los de la referencia (se excluyen los encabezados `Date` y `Message-ID`).
- [ ] Un vendedor en ALTA con correo vacío o sin `@` genera un warning en la bitácora con su nombre y no recibe correo.
- [ ] `python main.py --fecha <fecha de apertura> --prueba <correo>` envía todos los mensajes a esa única cuenta y no agrega filas a `registro_envios.csv`.
- [ ] Una ejecución real seguida de otra el mismo día no reenvía a quien quedó `ENVIADO` y sí reintenta a quien quedó `ERROR`.
- [ ] Si la quincena que abre tiene `fechaLimiteVendedor` en NULL, el proceso registra el error y sale con código 1 sin enviar nada.
- [ ] Las dos consultas usan parámetros `?` o literales fijos; ninguna concatena valores de entrada.
- [ ] Todos los identificadores, comentarios, mensajes de bitácora y textos del proyecto están en español.

## Decisiones

- **Sí:** `pyodbc` con ODBC Driver 18. Es el driver oficial y el más estable.
- **No:** `pymssql`. Mantenimiento irregular.
- **No:** SQLAlchemy. Sobra para dos `SELECT`.
- **Sí:** toda la configuración en `.env`. Una sola fuente y los secretos fuera del código.
- **No:** conservar `config.ini`. Tendría dos lugares para configurar lo mismo.
- **Sí:** autenticación usuario/contraseña SQL. Funciona igual en Windows, Linux y Mac.
- **No:** autenticación Windows. Ata la ejecución a una máquina del dominio.
- **Sí:** filtrar `estatus = 'ALTA'` y la fecha de apertura en SQL. Se traen menos filas y se aprovecha que las columnas ya son `date`/`datetime`.
- **No:** portar `parse_fecha` ni `normalizar`. Existían para tolerar texto libre y encabezados de Google Sheets, que ya no aplican.
- **Sí:** el mapeo `nombreAgente` → `Vendedor.nombre` vive en `AgentesRepository`. El service no conoce nombres de columnas.
- **Sí:** la validación de correo (`@`) vive en `RecordatorioService`. Es regla de negocio, no de acceso a datos.
- **Sí:** cerrar la conexión a BD antes de empezar a enviar correos. No se retiene una conexión durante el ciclo SMTP.
- **Sí:** `registro_envios.csv` local con el formato de la referencia. No requiere permisos de escritura en la BD y conserva la compatibilidad.
- **No:** tabla de registro en la BD. La app solo tendrá permisos de lectura.
- **Sí:** dataclasses en `repository/modelos.py`. Respeta las cuatro capas pedidas sin agregar `models/`.
- **Sí:** el correo idéntico a la referencia. Cambiar el contenido es otra decisión y otra spec.
- **Sí:** `--env` sustituye a `--config`. Mismo propósito, apunta a otro archivo de configuración.
- **Sí:** código de salida 2 para errores de configuración o conexión. Lo distingue de los fallos de envío (1), igual que la referencia usa 2 cuando falta la configuración.
- **No:** pruebas automatizadas. Decisión del usuario. La verificación es manual con `--simular` y `--prueba`.
- **No:** fuente CSV para pruebas sin conexión. Decisión del usuario. Solo existe el repository de SQL Server.

## Riesgos

| Riesgo | Mitigación |
| --- | --- |
| El servidor no tiene instalado ODBC Driver 18 | `DB_DRIVER` es configurable y `LEEME.md` documenta la instalación. El error de `pyodbc` se registra con el nombre del driver y sale con 2. |
| ODBC Driver 18 cifra por defecto y rechaza el certificado autofirmado del servidor | `DB_CONFIAR_CERTIFICADO=si` agrega `TrustServerCertificate=yes`. |
| `references/envio-recordatorio/config.ini` contiene la contraseña SMTP real | No se copia a ningún archivo del proyecto nuevo. `.env.example` lleva la contraseña vacía y el usuario la captura en su `.env`. |
| El `.env` con credenciales se sube a un repositorio | `.gitignore` excluye `.env` desde el primer paso. |
| Más de una fila de `calendarioCierres` con la misma fecha de apertura | `TOP 1 ... ORDER BY anio, mes, quincena` toma una sola, como la referencia toma la primera coincidencia. |
| Un mensaje de error de conexión incluye la cadena de conexión con la contraseña | `conexion.py` registra solo servidor, base y driver, nunca la cadena completa. |
| Ejecutar sin `--simular` ni `--prueba` durante la verificación envía correos reales a todos los vendedores | `LEEME.md` y los criterios de aceptación indican usar siempre `--simular` o `--prueba` al probar. |

## Lo que **no** está en esta spec

- Fuente de datos CSV o Google Sheets.
- Pruebas automatizadas.
- Registro de envíos en la base de datos o cualquier escritura en SQL Server.
- Autenticación Windows.
- Cambios al contenido o diseño del correo.
- Empaquetado, Docker o instalación automática de la tarea programada.
- Cambios a `CLAUDE.md` o a `references/`.

Cada uno de esos, si llega, va en su propia spec.
