# Recordatorio de autorización de comisiones

Envía un correo desde **noreply@litoprocess.com** (por SMTP) a cada vendedor en estatus **ALTA** de la hoja *Agentes*, cuando la fecha de hoy es igual a una `fechaAperturaVendedor` de la hoja *Calendario*. El correo lleva la fecha de apertura y la fecha límite de **la quincena que inicia ese día**.

## Archivos

| Archivo | Para qué sirve |
|---|---|
| `enviar_recordatorio.py` | El proceso |
| `config.ini` | Datos de SMTP, remitente, liga al sistema e IDs de las hojas |
| `cuenta_servicio.json` | Llave de la cuenta de servicio de Google (ver paso 2) |
| `registro_envios.csv` | Se genera solo: a quién se envió y si hubo error |
| `logs/` | Se genera solo: bitácora mensual |

## Instalación en el servidor

1. **Python 3.10 o superior.** Luego:
   ```
   pip install gspread
   ```

2. **Acceso a las hojas de Google** (solo lectura):
   - En Google Cloud Console, crea un proyecto y habilita la *Google Sheets API*.
   - Crea una **cuenta de servicio**, genera una llave JSON y guárdala junto al script como `cuenta_servicio.json`.
   - Comparte las hojas *Agentes* y *Calendario* con el correo de la cuenta de servicio (termina en `iam.gserviceaccount.com`), con permiso de **Lector**.

3. **SMTP:** en `config.ini` escribe el servidor, el puerto y la contraseña de noreply@. Si usan Microsoft 365, la cuenta debe tener habilitado *SMTP AUTH*.

4. **Prueba antes de activar:**
   ```
   python enviar_recordatorio.py --fecha 2026-12-16 --simular
   ```
   No envía nada: guarda los 18 correos como `.eml` en `vista_previa/` para abrirlos en Outlook.
   ```
   python enviar_recordatorio.py --fecha 2026-12-16 --prueba tu_correo@litoprocess.com
   ```
   Envía los 18 correos de verdad, pero todos a tu cuenta. Este modo no deja nada en el registro.

5. **Programar la ejecución diaria**
   - **Windows (Programador de tareas):** desencadenador *Diariamente* a las 8:00. Acción: `python.exe` con el argumento `C:\ruta\enviar_recordatorio.py`. Marca *Ejecutar tanto si el usuario inició sesión como si no*.
   - **Linux (cron):** `0 8 * * * /usr/bin/python3 /ruta/enviar_recordatorio.py`

## Comportamiento

- En los días que no son de apertura, el proceso solo deja una línea en el log y termina.
- Si se ejecuta dos veces el mismo día, no repite el envío a quien ya lo recibió. Si alguien falló, se le vuelve a intentar.
- Los vendedores en ALTA que no tengan correo se omiten y se avisa en el log.
- Para agregar quincenas o vendedores, solo hay que editar las hojas de Google. No hace falta tocar el script.
