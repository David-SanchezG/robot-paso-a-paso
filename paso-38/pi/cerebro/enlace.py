"""Puerto serie con la ESP32."""
import glob
import json
import time

import serial

from .tramas import Analizador, montar

PATRON = "/dev/serial/by-id/usb-Espressif_USB_JTAG*"
CADUCA_S = 0.1


def buscar_puerto():
    encontrados = sorted(glob.glob(PATRON))
    return encontrados[0] if encontrados else "/dev/ttyACM0"


class Enlace:
    def __init__(self, puerto):
        self.serie = serial.Serial(puerto, 115200, timeout=0,
                                   write_timeout=0.2, exclusive=True)
        self.analizador = Analizador()
        self._avance = 0
        self._desde = time.monotonic()

    def fileno(self):
        return self.serie.fileno()

    def leer(self, hay_datos):
        tramas = []
        if hay_datos:
            tramas = self.analizador.meter(self.serie.read(4096))
        ahora = time.monotonic()
        a = self.analizador
        if not a.bufer or a.avance != self._avance:
            self._avance = a.avance
            self._desde = ahora
        elif ahora - self._desde > CADUCA_S:
            tramas += a.caducar()
        return tramas

    def enviar(self, tipo, datos=b""):
        self.serie.write(montar(tipo, datos))

    def orden(self, mensaje):
        self.enviar("C", json.dumps(mensaje, ensure_ascii=False,
                                    separators=(",", ":")).encode())

    def cerrar(self):
        self.serie.close()
