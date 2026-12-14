"""Armado del correo de recordatorio y conexión SMTP."""
import smtplib
import ssl
import struct
from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid
from html import escape
from pathlib import Path

from repository.modelos import Quincena, Vendedor
from utils.configuracion import ConfigCorreo, ConfigSmtp
from utils.fechas import MESES, fecha_larga
from utils.texto import nombre_propio

RUTA_LOGO = Path(__file__).resolve().parent.parent / "recursos" / "logo_litoprocess.png"
ANCHO_LOGO = 160  # px mostrados en el correo
FIRMA_PNG = b"\x89PNG\r\n\x1a\n"


@dataclass(frozen=True)
class Logo:
    datos: bytes
    ancho: int   # px mostrados (ANCHO_LOGO)
    alto: int    # px mostrados, proporcional al PNG


def cargar_logo(ruta: Path = RUTA_LOGO) -> Logo:
    """Lee el PNG y calcula el tamaño mostrado.
    Lanza ValueError si el archivo no empieza con la firma PNG o su encabezado IHDR no es válido;
    OSError si no se puede leer."""
    datos = Path(ruta).read_bytes()
    if not datos.startswith(FIRMA_PNG):
        raise ValueError("el archivo no es un PNG")
    if len(datos) < 24 or datos[12:16] != b"IHDR":
        raise ValueError("el PNG no tiene un encabezado IHDR válido")
    ancho_png, alto_png = struct.unpack(">II", datos[16:24])
    if not ancho_png or not alto_png:
        raise ValueError("el PNG tiene ancho o alto cero")
    return Logo(datos, ANCHO_LOGO, round(ANCHO_LOGO * alto_png / ancho_png))


def armar_correo(cfg_correo: ConfigCorreo, cfg_smtp: ConfigSmtp, vendedor: Vendedor,
                 quincena: Quincena, destino: str, logo: Logo | None = None) -> EmailMessage:
    nombre = nombre_propio(vendedor.nombre)
    ordinal = "1ª" if quincena.quincena == 1 else "2ª"
    periodo = f"{ordinal} quincena de {MESES[quincena.mes - 1]} {quincena.anio}"
    apertura, limite = fecha_larga(quincena.apertura), fecha_larga(quincena.limite)
    url = cfg_correo.url_sistema.strip()
    contacto = cfg_correo.contacto

    msg = EmailMessage()
    msg["From"] = formataddr((cfg_correo.nombre_remitente, cfg_smtp.usuario))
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

    cid_logo = make_msgid(domain="litoprocess.com") if logo else ""
    msg.add_alternative(_html(nombre, periodo, apertura, limite, url, contacto, logo, cid_logo[1:-1]),
                        subtype="html")
    if logo:
        # La parte HTML pasa a multipart/related con la imagen inline que referencia por cid:.
        msg.get_payload()[1].add_related(logo.datos, maintype="image", subtype="png", cid=cid_logo,
                                         disposition="inline", filename=RUTA_LOGO.name)
    return msg


FUENTE = "-apple-system,'Segoe UI',Roboto,Helvetica,Arial,sans-serif"
TEXTO = f"font-family:{FUENTE};font-size:15px;line-height:1.6;color:#1f2937"
TEXTO_CHICO = f"font-family:{FUENTE};font-size:14px;line-height:1.5"


def _html(nombre: str, periodo: str, apertura: str, limite: str, url: str, contacto: str,
          logo: Logo | None, cid_logo: str) -> str:
    fila_logo = (
        f'<table role="presentation" cellpadding="0" cellspacing="0" border="0">'
        f'<tr><td style="padding:0 0 28px 0">'
        f'<img src="cid:{escape(cid_logo)}" width="{logo.ancho}" height="{logo.alto}" alt="Litoprocess" border="0" '
        f'style="display:block;border:0;outline:none;text-decoration:none;width:{logo.ancho}px;height:{logo.alto}px">'
        f'</td></tr></table>'
    ) if logo else ""
    boton = (
        f'<table role="presentation" cellpadding="0" cellspacing="0" border="0" style="margin:0 0 24px 0">'
        f'<tr><td bgcolor="#172069" style="background:#172069;border-radius:6px;padding:14px 28px">'
        f'<a href="{escape(url)}" style="font-family:{FUENTE};font-size:15px;font-weight:bold;line-height:1.2;'
        f'color:#ffffff;text-decoration:none;display:inline-block">Ir al Sistema de Comisiones</a>'
        f'</td></tr></table>'
    ) if url else ""
    return f"""\
<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Autorización de comisiones</title>
</head>
<body style="margin:0;padding:0;background:#f3f4f6">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" bgcolor="#f3f4f6" style="background:#f3f4f6">
<tr><td align="center" style="padding:32px 12px">
<!--[if mso]><table role="presentation" width="560" cellpadding="0" cellspacing="0" border="0"><tr><td><![endif]-->
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" bgcolor="#ffffff"
       style="max-width:560px;background:#ffffff;border:1px solid #e5e7eb;border-radius:8px;border-collapse:separate">
  <tr><td style="padding:36px 36px 28px 36px;{TEXTO}">
    {fila_logo}
    <p style="margin:0 0 8px 0;font-family:{FUENTE};font-size:12px;line-height:1.4;letter-spacing:1.5px;color:#6b7280">AUTORIZACIÓN DE COMISIONES</p>
    <h1 style="margin:0 0 24px 0;font-family:{FUENTE};font-size:22px;line-height:1.3;font-weight:bold;color:#111827">{escape(periodo)}</h1>
    <p style="margin:0 0 16px 0;{TEXTO}">Hola, {escape(nombre)}:</p>
    <p style="margin:0 0 20px 0;{TEXTO}">Te recordamos que ya está abierto el periodo para autorizar tus comisiones de la
       <strong>{escape(periodo)}</strong> en el Sistema de Comisiones.</p>
    <table role="presentation" cellpadding="0" cellspacing="0" border="0" style="margin:0 0 24px 0">
      <tr><td valign="top" style="padding:6px 24px 6px 0;{TEXTO_CHICO};color:#6b7280">Fecha de apertura</td>
          <td valign="top" style="padding:6px 0;{TEXTO};font-weight:bold;color:#111827">{escape(apertura)}</td></tr>
      <tr><td valign="top" style="padding:6px 24px 6px 0;{TEXTO_CHICO};color:#6b7280">Fecha límite</td>
          <td valign="top" style="padding:6px 0;{TEXTO};font-weight:bold;color:#b45309">{escape(limite)}</td></tr>
    </table>
    {boton}
    <p style="margin:0 0 16px 0;{TEXTO_CHICO};color:#b45309">Después de la fecha límite ya no podrás autorizar comisiones de este periodo.</p>
    <p style="margin:0;{TEXTO_CHICO};color:#6b7280">Si tienes dudas, comunícate con {escape(contacto)}.</p>
  </td></tr>
  <tr><td style="padding:20px 36px;border-top:1px solid #e5e7eb;{TEXTO_CHICO};color:#6b7280">Saludos,<br>Litoprocess</td></tr>
</table>
<!--[if mso]></td></tr></table><![endif]-->
<p style="margin:20px 0 0 0;font-family:{FUENTE};font-size:12px;line-height:1.5;color:#9ca3af;text-align:center">Este es un mensaje automático, por favor no respondas a este correo.</p>
</td></tr></table>
</body>
</html>
"""


def conectar_smtp(cfg_smtp: ConfigSmtp) -> smtplib.SMTP:
    ctx = ssl.create_default_context()
    if cfg_smtp.seguridad == "ssl":
        s = smtplib.SMTP_SSL(cfg_smtp.servidor, cfg_smtp.puerto, context=ctx, timeout=30)
    else:
        s = smtplib.SMTP(cfg_smtp.servidor, cfg_smtp.puerto, timeout=30)
        s.ehlo()
        if cfg_smtp.seguridad == "starttls":
            s.starttls(context=ctx)
            s.ehlo()
    if cfg_smtp.contrasena:
        s.login(cfg_smtp.usuario, cfg_smtp.contrasena)
    return s
