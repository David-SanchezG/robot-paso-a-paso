"""Un RPLIDAR C1 de mentira detrás de un pseudoterminal."""
import os
import select
import struct
import threading
import time
import tty


def nodo(grados, mm, inicio=False, calidad=40):
    q = int(grados * 64) % (360 * 64)
    return bytes(((calidad << 2) | (1 if inicio else 2), ((q & 0x7F) << 1) | 1,
                  q >> 7)) + struct.pack("<H", int(mm * 4))


class RadarFalso:
    def __init__(self, salud=0, basura=b""):
        self.amo, self.esclavo = os.openpty()
        tty.setraw(self.esclavo)
        self.puerto = os.ttyname(self.esclavo)
        self.salud, self.basura = salud, basura
        self.ordenes = []
        self.escaneando = False
        self._fin = threading.Event()
        self._hilo = threading.Thread(target=self._bucle, daemon=True)
        self._hilo.start()

    def _bucle(self):
        resto = b""
        while not self._fin.is_set():
            if select.select([self.amo], [], [], 0.02)[0]:
                resto += os.read(self.amo, 256)
            while len(resto) >= 2:
                if resto[0] != 0xA5:
                    resto = resto[1:]
                    continue
                self._orden(resto[1])
                resto = resto[2:]
            if self.escaneando:
                vuelta = b"".join(nodo(i * 3.6, 1000 + i, i == 0)
                                  for i in range(100))
                os.write(self.amo, self.basura + vuelta)
                self.basura = b""
                time.sleep(0.03)

    def _orden(self, c):
        self.ordenes.append(c)
        if c == 0x25:
            self.escaneando = False
        elif c == 0x40:
            self.salud = 0
        elif c == 0x50:
            os.write(self.amo, b"\xa5\x5a\x14\x00\x00\x00\x04"
                     + bytes((0x41, 1, 1, 18)) + bytes(range(16)))
        elif c == 0x52:
            os.write(self.amo, b"\xa5\x5a\x03\x00\x00\x00\x06"
                     + struct.pack("<BH", self.salud, 0))
        elif c == 0x20:
            os.write(self.amo, b"\xa5\x5a\x05\x00\x00\x40\x81")
            self.escaneando = True

    def cerrar(self):
        self._fin.set()
        self._hilo.join()
        os.close(self.amo)
        os.close(self.esclavo)
