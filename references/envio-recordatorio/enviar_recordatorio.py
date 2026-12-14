#!/usr/bin/env python3
"""
Recordatorio de autorización de comisiones — Litoprocess

Se ejecuta una vez al día (Programador de tareas / cron). Si la fecha de hoy
coincide con alguna fechaAperturaVendedor de la hoja "Calendario", envía un
correo a cada vendedor con estatus ALTA de la hoja "Agentes" con las fechas de
apertura y límite de ESA quincena (la que inicia en la fecha de apertura).

Uso:
    python enviar_recordatorio.py                     # ejecución normal (hoy)
    python enviar_recordatorio.py --fecha 2026-12-16  # simular otra fecha
    python enviar_recordatorio.py --simular           # no envía; guarda .eml de vista previa
    python enviar_recordatorio.py --prueba yo@litoprocess.com   # envía todo a una sola cuenta
"""
import argparse
import configparser
import csv
import datetime as dt
import logging
import smtplib
import ssl
import sys
import time
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid
from html import escape
from pathlib import Path

BASE = Path(__file__).resolve().parent

DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre"]


# --------------------------------------------------------------------------- utilidades
def fecha_larga(f: dt.date) -> str:
    return f"{DIAS[f.weekday()]} {f.day} de {MESES[f.month - 1]} de {f.year}"


def parse_fecha(valor: str) -> dt.date | None:
    valor = (valor or "").strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d"):
        try:
            return dt.datetime.strptime(valor, fmt).date()
        except ValueError:
            pass
    return None


def nombre_propio(nombre: str) -> str:
    return " ".join(p.capitalize() for p in nombre.split())


def normalizar(fila: dict) -> dict:
    """Encabezados sin espacios ni mayúsculas para tolerar cambios menores en la hoja."""
    return {(k or "").strip().lower(): (v or "").strip() if isinstance(v, str) else v
            for k, v in fila.items()}


# --------------------------------------------------------------------------- lectura de datos
def leer_hojas(cfg) -> tuple[list[dict], list[dict]]:
    fuente = cfg.get("datos", "fuente", fallback="sheets").lower()
    if fuente == "csv":
        def leer(ruta):
            with open(BASE / ruta, encoding="utf-8-sig", newline="") as fh:
                return [normalizar(r) for r in csv.DictReader(fh)]
        return (leer(cfg.get("datos", "csv_agentes")),
                leer(cfg.get("datos", "csv_calendario")))

    import gspread  # pip install gspread
    gc = gspread.service_account(filename=str(BASE / cfg.get("datos", "credenciales")))
    agentes = gc.open_by_key(cfg.get("datos", "id_agentes")).sheet1.get_all_records()
    calendario = gc.open_by_key(cfg.get("datos", "id_calendario")).sheet1.get_all_records()
    norm = lambda filas: [normalizar({k: str(v) for k, v in r.items()}) for r in filas]
    return norm(agentes), norm(calendario)


def quincena_que_abre(calendario: list[dict], hoy: dt.date) -> dict | None:
    for fila in calendario:
        if parse_fecha(fila.get("fechaaperturavendedor", "")) == hoy:
            return {
                "anio": int(fila["año"] if "año" in fila else fila["anio"]),
                "mes": int(fila["mes"]),
                "quincena": int(fila["quincena"]),
                "apertura": hoy,
                "limite": parse_fecha(fila.get("fechalimitevendedor", "")),
            }
    return None


def vendedores_alta(agentes: list[dict]) -> list[dict]:
    lista = []
    for a in agentes:
        if a.get("estatus", "").upper() != "ALTA":
            continue
        correo = a.get("correo", "")
        if "@" not in correo:
            logging.warning("Vendedor en ALTA sin correo válido, se omite: %s", a.get("nombre"))
            continue
        lista.append({"nombre": a.get("nombre", ""), "correo": correo})
    return lista


# --------------------------------------------------------------------------- correo
def armar_correo(cfg, vendedor: dict, q: dict, destino: str) -> EmailMessage:
    nombre = nombre_propio(vendedor["nombre"])
    ordinal = "1ª" if q["quincena"] == 1 else "2ª"
    periodo = f"{ordinal} quincena de {MESES[q['mes'] - 1]} {q['anio']}"
    apertura, limite = fecha_larga(q["apertura"]), fecha_larga(q["limite"])
    url = cfg.get("correo", "url_sistema", fallback="").strip()
    contacto = cfg.get("correo", "contacto", fallback="el área de Comisiones")

    msg = EmailMessage()
    msg["From"] = formataddr((cfg.get("correo", "nombre_remitente"), cfg.get("smtp", "usuario")))
    msg["To"] = destino
    msg["Subject"] = f"Recordatorio: autorización de comisiones – {periodo}"
    msg["Date"] = formatdate(localtime=True)
    msg["Message-ID"] = make_msgid(domain="litoprocess.com")

    liga_txt = f"\nIngresa aquí: {url}\n" if url else ""
    msg.set_content(
        f"Hola, {nombre}:\n\n"
        f"Te recordamos que ya está abierto el periodo para autorizar tus comisiones de la "
        f"{periodo} en el Sistema de Comisiones.\n\n"
        f"  Fecha de apertura: {apertura}\n"
        f"  Fecha límite:      {limite}\n"
        f"{liga_txt}\n"
        f"Después de la fecha límite ya no podrás autorizar comisiones de este periodo.\n\n"
        f"Si tienes dudas, comunícate con {contacto}.\n\n"
        f"Saludos,\nLitoprocess\n\n"
        f"Este es un mensaje automático, por favor no respondas a este correo.\n"
    )

    boton = (f'<p style="margin:24px 0"><a href="{escape(url)}" style="background:#1f4e79;color:#fff;'
             f'padding:10px 20px;border-radius:4px;text-decoration:none;display:inline-block">'
             f'Ir al Sistema de Comisiones</a></p>') if url else ""
    msg.add_alternative(f"""\
<!DOCTYPE html>
<html lang="es"><body style="margin:0;padding:0;background:#f4f4f4">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f4f4f4;padding:24px 0">
<tr><td align="center">
<table role="presentation" width="560" cellpadding="0" cellspacing="0"
       style="background:#ffffff;border-radius:6px;font-family:Arial,Helvetica,sans-serif;color:#222;font-size:15px;line-height:1.5">
  <tr><td style="background:#1f4e79;color:#fff;padding:16px 24px;font-size:18px;border-radius:6px 6px 0 0">
      Autorización de comisiones</td></tr>
  <tr><td style="padding:24px">
    <p style="margin-top:0">Hola, {escape(nombre)}:</p>
    <p>Te recordamos que ya está abierto el periodo para autorizar tus comisiones de la
       <strong>{escape(periodo)}</strong> en el Sistema de Comisiones.</p>
    <table role="presentation" cellpadding="0" cellspacing="0" style="border-collapse:collapse;margin:16px 0;width:100%">
      <tr><td style="padding:10px 12px;border:1px solid #ddd;background:#f7f9fc;width:45%">Fecha de apertura</td>
          <td style="padding:10px 12px;border:1px solid #ddd"><strong>{escape(apertura)}</strong></td></tr>
      <tr><td style="padding:10px 12px;border:1px solid #ddd;background:#f7f9fc">Fecha límite</td>
          <td style="padding:10px 12px;border:1px solid #ddd;color:#b00020"><strong>{escape(limite)}</strong></td></tr>
    </table>
    {boton}
    <p>Después de la fecha límite ya no podrás autorizar comisiones de este periodo.</p>
    <p>Si tienes dudas, comunícate con {escape(contacto)}.</p>
    <p style="margin-bottom:0">Saludos,<br>Litoprocess</p>
  </td></tr>
  <tr><td style="padding:12px 24px;font-size:12px;color:#888;border-top:1px solid #eee">
      Este es un mensaje automático, por favor no respondas a este correo.</td></tr>
</table>
</td></tr></table>
</body></html>
""", subtype="html")
    return msg


def conectar_smtp(cfg):
    host = cfg.get("smtp", "servidor")
    puerto = cfg.getint("smtp", "puerto")
    seguridad = cfg.get("smtp", "seguridad", fallback="starttls").lower()
    ctx = ssl.create_default_context()
    if seguridad == "ssl":
        s = smtplib.SMTP_SSL(host, puerto, context=ctx, timeout=30)
    else:
        s = smtplib.SMTP(host, puerto, timeout=30)
        s.ehlo()
        if seguridad == "starttls":
            s.starttls(context=ctx)
            s.ehlo()
    usuario, clave = cfg.get("smtp", "usuario"), cfg.get("smtp", "contrasena", fallback="")
    if clave:
        s.login(usuario, clave)
    return s


# --------------------------------------------------------------------------- registro de envíos
REGISTRO = BASE / "registro_envios.csv"


def ya_enviados(q: dict) -> set[str]:
    if not REGISTRO.exists():
        return set()
    clave = f"{q['anio']}-{q['mes']:02d}-Q{q['quincena']}"
    with open(REGISTRO, encoding="utf-8", newline="") as fh:
        return {r["correo"].lower() for r in csv.DictReader(fh)
                if r["periodo"] == clave and r["resultado"] == "ENVIADO"}


def registrar(q: dict, vendedor: dict, resultado: str, detalle: str = ""):
    nuevo = not REGISTRO.exists()
    with open(REGISTRO, "a", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        if nuevo:
            w.writerow(["fecha_hora", "periodo", "nombre", "correo", "resultado", "detalle"])
        w.writerow([dt.datetime.now().isoformat(timespec="seconds"),
                    f"{q['anio']}-{q['mes']:02d}-Q{q['quincena']}",
                    vendedor["nombre"], vendedor["correo"], resultado, detalle])


# --------------------------------------------------------------------------- principal
def main():
    ap = argparse.ArgumentParser(description="Recordatorio de autorización de comisiones")
    ap.add_argument("--fecha", help="Fecha a procesar AAAA-MM-DD (por defecto hoy)")
    ap.add_argument("--simular", action="store_true", help="No envía; guarda .eml en vista_previa/")
    ap.add_argument("--prueba", metavar="CORREO", help="Envía todos los correos a esta cuenta")
    ap.add_argument("--config", default=str(BASE / "config.ini"))
    args = ap.parse_args()

    (BASE / "logs").mkdir(exist_ok=True)
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
        handlers=[logging.FileHandler(BASE / "logs" / f"recordatorio_{dt.date.today():%Y%m}.log",
                                      encoding="utf-8"),
                  logging.StreamHandler(sys.stdout)])

    cfg = configparser.ConfigParser(interpolation=None)
    if not cfg.read(args.config, encoding="utf-8"):
        logging.error("No se encontró %s", args.config)
        return 2

    hoy = dt.date.fromisoformat(args.fecha) if args.fecha else dt.date.today()
    agentes, calendario = leer_hojas(cfg)

    q = quincena_que_abre(calendario, hoy)
    if not q:
        logging.info("%s no es fecha de apertura. No hay envío.", hoy)
        return 0
    if not q["limite"]:
        logging.error("La quincena que abre el %s no tiene fecha límite válida.", hoy)
        return 1

    vendedores = vendedores_alta(agentes)
    logging.info("Abre %s-%02d Q%d (límite %s). Vendedores en ALTA: %d",
                 q["anio"], q["mes"], q["quincena"], q["limite"], len(vendedores))

    if args.simular:
        carpeta = BASE / "vista_previa"
        carpeta.mkdir(exist_ok=True)
        for v in vendedores:
            msg = armar_correo(cfg, v, q, args.prueba or v["correo"])
            (carpeta / f"{v['correo'].split('@')[0]}.eml").write_bytes(bytes(msg))
        logging.info("Simulación: %d correos guardados en %s", len(vendedores), carpeta)
        return 0

    enviados = set() if args.prueba else ya_enviados(q)
    pausa = cfg.getfloat("smtp", "pausa_segundos", fallback=1.0)
    errores = 0
    smtp = conectar_smtp(cfg)
    try:
        for v in vendedores:
            if v["correo"].lower() in enviados:
                logging.info("Ya enviado antes, se omite: %s", v["correo"])
                continue
            destino = args.prueba or v["correo"]
            try:
                smtp.send_message(armar_correo(cfg, v, q, destino))
                logging.info("Enviado a %s <%s>", v["nombre"], destino)
                if not args.prueba:
                    registrar(q, v, "ENVIADO")
            except smtplib.SMTPServerDisconnected:
                smtp = conectar_smtp(cfg)          # reconecta y reintenta una vez
                try:
                    smtp.send_message(armar_correo(cfg, v, q, destino))
                    logging.info("Enviado (reintento) a %s <%s>", v["nombre"], destino)
                    if not args.prueba:
                        registrar(q, v, "ENVIADO")
                except Exception as e:
                    errores += 1
                    logging.error("Error con %s: %s", v["correo"], e)
                    registrar(q, v, "ERROR", str(e))
            except Exception as e:
                errores += 1
                logging.error("Error con %s: %s", v["correo"], e)
                registrar(q, v, "ERROR", str(e))
            time.sleep(pausa)
    finally:
        try:
            smtp.quit()
        except Exception:
            pass

    logging.info("Terminado. Errores: %d", errores)
    return 1 if errores else 0


if __name__ == "__main__":
    sys.exit(main())
