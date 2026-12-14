"""Armado del correo de recordatorio y conexión SMTP."""
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid
from html import escape

from repository.modelos import Quincena, Vendedor
from utils.configuracion import ConfigCorreo, ConfigSmtp
from utils.fechas import MESES, fecha_larga
from utils.texto import nombre_propio


def armar_correo(cfg_correo: ConfigCorreo, cfg_smtp: ConfigSmtp, vendedor: Vendedor,
                 quincena: Quincena, destino: str) -> EmailMessage:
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
