"""Programa principal: latido, telemetría y órdenes.

El latido y todo lo que decide van en un solo hilo a propósito: si se
cuelga, deja de latir y la ESP32 para los motores. La página de la cámara
corre aparte y solo pide cosas.
"""
import argparse
import json
import os
import queue
import select
import signal
import socket
import subprocess
import sys
import time

from .autonomo import Autonomo
from .camara import Buzon, crear_camara
from .charla import Charla, Pensador
from .frases import frase
from .acompanar import Acompanante
from .enlace import Enlace, buscar_puerto
from .explorar import Cartografo
from .narrador import Narrador, sin_tildes
from .obedecer import Obediencia
from .planificador import Planificador
from .oido import crear_oido
from .ojos import crear_ojos
from .vista import Vista
from .voz import crear_voz
from .web import PUERTO_WEB, servir

LATIDO_S = 0.2
VER_S = 0.1             # diez miradas por segundo, como mucho
ENERGIA_S = 5
REINTENTO_APAGAR_S = 10
APAGAR = "sudo -n /usr/bin/systemctl poweroff"
VCGENCMD = "vcgencmd"
RESUMEN_S = 60
REINTENTO_OJOS_S = 30
SOCKET = "/run/cerebro/ordenes.sock"
TEMPERATURA = "/sys/class/thermal/thermal_zone0/temp"


def temperatura():
    try:
        with open(os.environ.get("CEREBRO_TEMP", TEMPERATURA)) as f:
            return int(f.read()) / 1000
    except (OSError, ValueError):
        return None


def throttled():
    """Valor de `vcgencmd get_throttled`, o None si no se puede leer."""
    try:
        r = subprocess.run(
            [os.environ.get("CEREBRO_VCGENCMD", VCGENCMD), "get_throttled"],
            capture_output=True, text=True, timeout=2, check=True)
        return int(r.stdout.strip().split("=")[1], 16)
    except (OSError, subprocess.SubprocessError, ValueError, IndexError):
        return None


class Cerebro:
    def __init__(self, enlace):
        self.enlace = enlace
        self.telemetria = None
        self.recibidas = 0
        self.siguiente_id = 1
        self.esperando = {}      # id de orden -> quién la mandó
        self.thr = None
        self.apagando = False
        self.ultimo_apagado = -REINTENTO_APAGAR_S
        self.telemetria_en = 0.0
        self.buzon = Buzon()
        self.camara = crear_camara(self.buzon)
        self.vista = Vista(self, self.camara)
        self.ojos = crear_ojos()
        if self.ojos:
            self.camara.tamano_modelo = self.ojos.tamano
        self.narrador = Narrador()
        self.acompanante = Acompanante(self)
        self.cosas = []          # lo que ve ahora mismo
        self.mirado = 0.0
        self.oido = crear_oido()
        self.obediencia = Obediencia(self)
        self.voz = crear_voz(enlace)
        self.pensador = Pensador(Charla())
        self.ojos_fallo = None   # cuándo reintentar tras soltar el chip
        self.ojos_soltados = False
        self.pedidos = queue.Queue()    # órdenes desde la página
        self.cartografo = Cartografo(self)
        self.autonomo = Autonomo(self, self.cartografo, Planificador(
            Charla().completar))

    def pensar(self):
        """La respuesta del modelo, cuando esté."""
        hay, texto = self.pensador.recoger()
        if hay:
            self.decir(texto or frase("sin_respuesta"))

    @property
    def hablando(self):
        return self.voz is not None and self.voz.hablando

    def decir(self, texto):
        """En voz alta; sin voz, lo que quepa en la pantalla."""
        if not self.voz:
            self.mandar({"o": "texto", "s": sin_tildes(texto)[:20]})
            return
        if self.oido:
            self.oido.vaciar()        # no se escucha mientras habla
        self.voz.decir(texto)

    def escuchar(self):
        """Lo transcrito desde la última vuelta."""
        if not self.oido:
            return
        if self.hablando:
            self.oido.vaciar()
            return
        self.oido.atender()
        for texto, despierto in self.oido.frases():
            self.obediencia.frase(texto, despierto)

    def oir(self, datos):
        """Un trozo de audio de la ESP32."""
        t = self.telemetria or {}
        if (self.oido and t.get("escucha") and not self.apagando
                and not self.hablando):
            self.oido.meter(datos, t.get("despierto", False),
                            t.get("nombre", ""))

    def mirar(self, ahora):
        """Reconoce lo que haya delante y manda lo que toque decir."""
        if not (self.ojos and self.vista.encendida):
            self.cosas = []
            for orden in self.narrador.olvidar():
                self.mandar(orden)
            return
        if self.pensador.ocupado or self.autonomo.pensando:   # el chip
            if not self.ojos_soltados:
                self.ojos.soltar()
                self.ojos_soltados = True
            return
        if self.cartografo.arrancando(ahora):
            return
        if ahora - self.mirado < VER_S:
            return
        if self.ojos_fallo and ahora < self.ojos_fallo:
            return
        self.mirado = ahora
        try:
            self.cosas = self.ojos.mirar(self.camara.imagen())
            self.ojos_soltados, self.ojos_fallo = False, None
        except Exception as e:        # el chip falla u ocupado
            self.cosas = []
            self.acompanante.terminar("ya no reconozco")
            if self.ojos_soltados:    # aún lo tiene el modelo: luego
                print("El chip sigue ocupado:", e)
                self.ojos_fallo = ahora + REINTENTO_OJOS_S
            else:
                print("Dejo de reconocer:", e)
                self.ojos = None
            return
        if self.acompanante.activo:      # el texto taparía los ojos
            for orden in self.narrador.olvidar():
                self.mandar(orden)
            self.acompanante.ver(ahora, self.cosas)
            return
        for orden in self.narrador.ver(ahora, self.cosas):
            self.mandar(orden)

    def latir(self):
        estado = {"apagando": self.apagando,
                  "camara": self.vista.indicador,
                  "oye": self.oido is not None and not self.apagando}
        if self.thr is not None:
            estado["thr"] = self.thr
        self.enlace.enviar("L", json.dumps(estado).encode())

    def mirar_energia(self):
        antes, self.thr = self.thr, throttled()
        if self.thr != antes:
            print("get_throttled:",
                  "no disponible" if self.thr is None else hex(self.thr))

    def apagar(self):
        ahora = time.monotonic()
        if ahora - self.ultimo_apagado < REINTENTO_APAGAR_S:
            return
        self.ultimo_apagado = ahora
        print("La ESP32 pide apagar la Raspberry Pi")
        self.apagando = True
        self.acompanante.terminar("apagado")
        self.cartografo.parar("apagado")
        self.cartografo.apagar_radar()
        self.vista.parar()
        self.latir()             # confirma antes de que paren el servicio
        orden = os.environ.get("CEREBRO_APAGAR", APAGAR).split()
        try:
            subprocess.run(orden, timeout=10, check=True)
        except (OSError, subprocess.SubprocessError) as e:
            print("No puedo apagar:", e)
            self.apagando = False
            self.latir()

    def mandar(self, orden, quien=None):
        orden = dict(orden, id=self.siguiente_id)
        # Decidiendo solo, lo que mueve va marcado: la placa puede negarlo
        if self.autonomo.activo and orden.get("v") is not False and orden[
                "o"] in ("marcha", "explorar", "seguir", "casa", "gesto"):
            orden["auto"] = True
        self.siguiente_id += 1
        if quien:
            self.esperando[orden["id"]] = quien
        self.enlace.orden(orden)

    def trama(self, tipo, datos, ordenes):
        if tipo == "A":
            self.oir(datos)
            return
        if tipo == "P":
            if self.voz:
                self.voz.recibir(datos)
            return
        try:
            mensaje = json.loads(datos)
        except ValueError:
            print("Datos no válidos en una trama", tipo)
            return
        if tipo == "T":
            self.recibir_telemetria(mensaje)
        elif tipo == "R":
            quien = self.esperando.pop(mensaje.get("id"), None)
            if not mensaje.get("ok"):
                print("La ESP32 no acepta la orden:", mensaje.get("msg"))
            if callable(quien):
                quien(mensaje)
            elif quien:
                try:
                    ordenes.sendto(datos, quien)
                except OSError:
                    pass

    def recibir_telemetria(self, t):
        anterior, self.telemetria = self.telemetria, t
        self.recibidas += 1
        self.telemetria_en = time.monotonic()
        self.cartografo.telemetria(t)
        if t.get("apagar"):
            self.apagar()
        if anterior is None:
            print("Telemetría recibida. Estado:", t.get("estado"))
            return
        if t.get("estado") != anterior.get("estado"):
            print("Estado:", t.get("estado"))
        if t.get("info") != anterior.get("info"):      # botón mantenido
            grados = temperatura()
            if grados is not None:
                texto = f"Pi {grados:.1f} C"
                if self.thr:
                    texto += f" {self.thr:#x}"
                self.mandar({"o": "texto", "s": texto[:20]})

    def atender_orden(self, ordenes):
        datos, quien = ordenes.recvfrom(1024)
        try:
            orden = json.loads(datos)
            if orden["o"] == "estado":
                ordenes.sendto(json.dumps(self.telemetria).encode(), quien)
                return
            if orden["o"] == "seguir":         # la lleva la Pi
                motivo = (self.acompanante.pedir() if orden["v"]
                          else self.acompanante.terminar("orden"))
                ordenes.sendto(json.dumps(
                    {"ok": not motivo, "msg": motivo or ""}).encode(), quien)
                return
            if orden["o"] == "solo" and orden["v"] is not False:
                ordenes.sendto(b'{"ok":false,"msg":"Se enciende desde el movil"}',
                               quien)
                return
            if orden["o"] == "mapa":           # radar, explorar, guardar...
                self.cartografo.pedir(orden["v"])
                ordenes.sendto(b'{"ok":true,"msg":""}', quien)
                return
            if orden["o"] == "camara":         # no llega a la ESP32
                self.vista.pedir(bool(orden["v"]))
                ordenes.sendto(b'{"ok":true,"msg":""}', quien)
                return
        except (ValueError, KeyError, TypeError):
            ordenes.sendto(b'{"ok":false,"msg":"JSON no valido"}', quien)
            return
        self.mandar(orden, quien)


def abrir_socket(ruta):
    if os.path.exists(ruta):
        os.unlink(ruta)
    s = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
    s.bind(ruta)
    os.chmod(ruta, 0o600)
    return s


def main():
    p = argparse.ArgumentParser(prog="cerebro")
    p.add_argument("--puerto", default=os.environ.get("CEREBRO_PUERTO"))
    p.add_argument("--socket",
                   default=os.environ.get("CEREBRO_SOCKET", SOCKET))
    p.add_argument("--web", type=int,
                   default=int(os.environ.get("CEREBRO_WEB", PUERTO_WEB)))
    a = p.parse_args()
    sys.stdout.reconfigure(line_buffering=True)
    # Al parar el servicio se sale sin mandar nada: así la prueba de
    # parada comprueba de verdad que la ESP32 se para sola
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))

    puerto = a.puerto or buscar_puerto()
    print("Puerto:", puerto)
    enlace = Enlace(puerto)       # si falla, systemd lo vuelve a intentar
    ordenes = abrir_socket(a.socket)
    cerebro = Cerebro(enlace)
    servir(cerebro, a.web)
    latido = resumen = energia = time.monotonic()
    while True:
        ahora = time.monotonic()
        if ahora >= energia:
            cerebro.mirar_energia()
            energia = ahora + ENERGIA_S
        if ahora >= latido:
            cerebro.latir()
            latido = ahora + LATIDO_S
        espera = 0.01 if cerebro.hablando else 0.05
        listos, _, _ = select.select([enlace, ordenes], [], [],
                                     min(espera, max(0, latido - ahora)))
        for tipo, datos in enlace.leer(enlace in listos):
            cerebro.trama(tipo, datos, ordenes)
        if ordenes in listos:
            cerebro.atender_orden(ordenes)
        cerebro.vista.atender(time.monotonic())
        cerebro.acompanante.atender(time.monotonic())
        while not cerebro.pedidos.empty():
            cerebro.mandar(cerebro.pedidos.get())
        cerebro.cartografo.atender()
        cerebro.autonomo.atender()
        cerebro.mirar(time.monotonic())
        cerebro.escuchar()
        cerebro.pensar()
        if cerebro.voz:
            cerebro.voz.atender()
        if ahora - resumen >= RESUMEN_S:
            resumen = ahora
            print(f"Telemetrías: {cerebro.recibidas}  "
                  f"bytes descartados: {enlace.analizador.tiradas}")


if __name__ == "__main__":
    main()
