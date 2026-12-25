"""Programa principal: latido, telemetría y órdenes.

Un solo hilo a propósito: si el programa se cuelga, deja de latir y la
ESP32 para los motores.
"""
import argparse
import json
import os
import select
import signal
import socket
import sys
import time

from .enlace import Enlace, buscar_puerto

LATIDO_S = 0.2
RESUMEN_S = 60
SOCKET = "/run/cerebro/ordenes.sock"
TEMPERATURA = "/sys/class/thermal/thermal_zone0/temp"


def temperatura():
    try:
        with open(os.environ.get("CEREBRO_TEMP", TEMPERATURA)) as f:
            return int(f.read()) / 1000
    except (OSError, ValueError):
        return None


class Cerebro:
    def __init__(self, enlace):
        self.enlace = enlace
        self.telemetria = None
        self.recibidas = 0
        self.siguiente_id = 1
        self.esperando = {}      # id de orden -> quién la mandó

    def mandar(self, orden, quien=None):
        orden = dict(orden, id=self.siguiente_id)
        self.siguiente_id += 1
        if quien:
            self.esperando[orden["id"]] = quien
        self.enlace.orden(orden)

    def trama(self, tipo, datos, ordenes):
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
            if quien:
                try:
                    ordenes.sendto(datos, quien)
                except OSError:
                    pass

    def recibir_telemetria(self, t):
        anterior, self.telemetria = self.telemetria, t
        self.recibidas += 1
        if anterior is None:
            print("Telemetría recibida. Estado:", t.get("estado"))
            return
        if t.get("estado") != anterior.get("estado"):
            print("Estado:", t.get("estado"))
        if t.get("info") != anterior.get("info"):      # botón mantenido
            grados = temperatura()
            if grados is not None:
                self.mandar({"o": "texto", "s": f"Pi {grados:.1f} C"})

    def atender_orden(self, ordenes):
        datos, quien = ordenes.recvfrom(1024)
        try:
            orden = json.loads(datos)
            if orden["o"] == "estado":
                ordenes.sendto(json.dumps(self.telemetria).encode(), quien)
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
    latido = resumen = time.monotonic()
    while True:
        ahora = time.monotonic()
        if ahora >= latido:
            enlace.enviar("L")
            latido = ahora + LATIDO_S
        listos, _, _ = select.select([enlace, ordenes], [], [],
                                     min(0.05, max(0, latido - ahora)))
        for tipo, datos in enlace.leer(enlace in listos):
            cerebro.trama(tipo, datos, ordenes)
        if ordenes in listos:
            cerebro.atender_orden(ordenes)
        if ahora - resumen >= RESUMEN_S:
            resumen = ahora
            print(f"Telemetrías: {cerebro.recibidas}  "
                  f"bytes descartados: {enlace.analizador.tiradas}")


if __name__ == "__main__":
    main()
