"""Orquestación del recordatorio: decide si hoy se envía, a quién, y lleva el registro."""
import datetime as dt
import logging
import smtplib
import time
from pathlib import Path

from repository.agentes_repository import AgentesRepository
from repository.calendario_repository import CalendarioRepository
from repository.modelos import Quincena, Vendedor
from repository.registro_envios_repository import RegistroEnviosRepository
from service.correo_service import armar_correo, conectar_smtp
from utils.configuracion import Configuracion


class RecordatorioService:
    def __init__(self, cfg: Configuracion, calendario: CalendarioRepository,
                 agentes: AgentesRepository, registro: RegistroEnviosRepository,
                 carpeta_vista_previa: Path):
        self._cfg = cfg
        self._calendario = calendario
        self._agentes = agentes
        self._registro = registro
        self._carpeta_vista_previa = carpeta_vista_previa

    def ejecutar(self, hoy: dt.date, simular: bool = False,
                 prueba: tuple[str, ...] | None = None) -> int:
        """Devuelve el código de salida: 0 sin errores, 1 si algún envío falló o falta la fecha límite."""
        q = self._calendario.quincena_que_abre(hoy)
        if not q:
            logging.info("%s no es fecha de apertura. No hay envío.", hoy)
            return 0
        if not q.limite:
            logging.error("La quincena que abre el %s no tiene fecha límite válida.", hoy)
            return 1

        vendedores = self._con_correo_valido(self._agentes.vendedores_alta())
        logging.info("Abre %s-%02d Q%d (límite %s). Vendedores en ALTA: %d",
                     q.anio, q.mes, q.quincena, q.limite, len(vendedores))

        if simular:
            return self._simular(q, vendedores, prueba)
        return self._enviar(q, vendedores, prueba)

    @staticmethod
    def _con_correo_valido(vendedores: list[Vendedor]) -> list[Vendedor]:
        validos = []
        for v in vendedores:
            if "@" not in v.correo:
                logging.warning("Vendedor en ALTA sin correo válido, se omite: %s", v.nombre)
                continue
            validos.append(v)
        return validos

    def _correo(self, v: Vendedor, q: Quincena, destino: str):
        return armar_correo(self._cfg.correo, self._cfg.smtp, v, q, destino)

    def _simular(self, q: Quincena, vendedores: list[Vendedor], prueba: tuple[str, ...] | None) -> int:
        carpeta = self._carpeta_vista_previa
        carpeta.mkdir(exist_ok=True)
        for v in vendedores:
            msg = self._correo(v, q, ", ".join(prueba) if prueba else v.correo)
            (carpeta / f"{v.correo.split('@')[0]}.eml").write_bytes(bytes(msg))
        logging.info("Simulación: %d correos guardados en %s", len(vendedores), carpeta)
        return 0

    @staticmethod
    def _revisar_rechazos(v: Vendedor, rechazados: dict, prueba: tuple[str, ...] | None) -> None:
        """send_message devuelve los destinatarios rechazados cuando al menos uno fue aceptado.
        Lanza SMTPRecipientsRefused si el rechazado es el vendedor (envío real)."""
        if not rechazados:
            return
        if prueba:
            for direccion in rechazados:
                logging.warning("Dirección de prueba rechazada por el servidor: %s", direccion)
            return
        del_vendedor = {d: r for d, r in rechazados.items() if d.lower() == v.correo.lower()}
        for direccion in rechazados:
            if direccion not in del_vendedor:
                logging.warning("CCO rechazada por el servidor: %s", direccion)
        if del_vendedor:
            raise smtplib.SMTPRecipientsRefused(del_vendedor)

    def _enviar(self, q: Quincena, vendedores: list[Vendedor], prueba: tuple[str, ...] | None) -> int:
        enviados = set() if prueba else self._registro.ya_enviados(q)
        cco = () if prueba else self._cfg.correo.cco
        if cco:
            logging.info("Copia oculta a: %s", ", ".join(cco))
        errores = 0
        try:
            smtp = conectar_smtp(self._cfg.smtp)
        except Exception as e:
            logging.error("No se pudo conectar al servidor SMTP %s:%s: %s",
                          self._cfg.smtp.servidor, self._cfg.smtp.puerto, e)
            return 1
        try:
            for v in vendedores:
                if v.correo.lower() in enviados:
                    logging.info("Ya enviado antes, se omite: %s", v.correo)
                    continue
                destino = ", ".join(prueba) if prueba else v.correo
                # Destinatarios del sobre SMTP; la CCO solo vive aquí, nunca en un encabezado Bcc.
                sobre = list(prueba) if prueba else [v.correo, *cco]
                try:
                    try:
                        rechazados = smtp.send_message(self._correo(v, q, destino), to_addrs=sobre)
                        accion = "Enviado"
                    except smtplib.SMTPServerDisconnected:
                        smtp = conectar_smtp(self._cfg.smtp)  # reconecta y reintenta una vez
                        rechazados = smtp.send_message(self._correo(v, q, destino), to_addrs=sobre)
                        accion = "Enviado (reintento)"
                    self._revisar_rechazos(v, rechazados, prueba)
                    logging.info("%s a %s <%s>", accion, v.nombre, destino)
                    if not prueba:
                        self._registro.registrar(q, v, "ENVIADO")
                except Exception as e:
                    errores += 1
                    logging.error("Error con %s: %s", v.correo, e)
                    self._registro.registrar(q, v, "ERROR", str(e))
                time.sleep(self._cfg.smtp.pausa_segundos)
        finally:
            try:
                smtp.quit()
            except Exception:
                pass

        logging.info("Terminado. Errores: %d", errores)
        return 1 if errores else 0
