"""Radar láser RPLIDAR C1 (Slamtec) con su protocolo estándar.

Cada orden son dos bytes: 0xA5 y el código. Las respuestas empiezan por un
descriptor de 7 bytes (0xA5 0x5A, longitud, modo y tipo). Al escanear llegan
paquetes de 5 bytes: calidad y bit de inicio de vuelta, ángulo en 1/64 de
grado (sentido horario visto desde arriba) y distancia en 1/4 de milímetro.
"""
import glob
import math
import struct
import threading
import time

import serial

BAUDIOS = 460800
PARAR, REINICIAR, INFO, SALUD, ESCANEAR = 0x25, 0x40, 0x50, 0x52, 0x20
# Nombre habitual del adaptador USB (chip CP210x). Sin comprobar con el C1:
# si no es así, pon CEREBRO_RADAR con el puerto de verdad
PATRON = "/dev/serial/by-id/*CP210*"

# --- Dónde va el radar, respecto al centro entre las ruedas. MÍDELO ---
RADAR_X_MM = 17.0        # hacia delante: centro de las ranuras de la cubierta
RADAR_Y_MM = 0.0         # hacia la izquierda del robot
RADAR_GIRO_GRADOS = 0.0  # hacia dónde mira su cero; positivo, a la izquierda
# --- Lo que tapa la vista (cad: carcasa.py; x delante, y izquierda) ---
# Columnas: (64·cos a, 64·sin a) con a = 30, 150 y 270, de 14 mm
COLUMNAS_MM = [(32.0, -55.43), (32.0, 55.43), (-64.0, 0.0)]
RADIO_COLUMNA_MM = 7.0
MAZO_MM = (-60.0, -40.0, 13.0)  # paso de cables trasero y su medio ancho
HOLGURA_GRADOS = 2.0
MINIMO_MM = 90.0         # desde el centro: más cerca es el propio robot
MAXIMO_M = 12.0


def franjas(x=RADAR_X_MM, y=RADAR_Y_MM):
    """Sectores tapados: (centro, medio ancho) en radianes, vistos desde el
    radar, con el cero al frente del robot y positivo a la izquierda."""
    tapan = [(cx, cy, RADIO_COLUMNA_MM) for cx, cy in COLUMNAS_MM] + [MAZO_MM]
    lista = []
    for cx, cy, r in tapan:
        d = math.hypot(cx - x, cy - y)
        medio = math.asin(min(1.0, r / d)) + math.radians(HOLGURA_GRADOS)
        lista.append((math.atan2(cy - y, cx - x), medio))
    return lista


def buscar_puerto():
    encontrados = sorted(glob.glob(PATRON))
    return encontrados[0] if encontrados else "/dev/ttyUSB0"


def paquete(b):
    """(inicio, ángulo en grados, distancia en mm, calidad) o None."""
    inicio, no_inicio = b[0] & 1, (b[0] >> 1) & 1
    if inicio == no_inicio or not b[1] & 1:
        return None
    angulo = ((b[2] << 7) | (b[1] >> 1)) / 64.0
    if angulo >= 360:
        return None
    return bool(inicio), angulo, (b[3] | b[4] << 8) / 4.0, b[0] >> 2


class Radar:
    def __init__(self, puerto):
        self.serie = serial.Serial(puerto, BAUDIOS, timeout=0.1,
                                   write_timeout=0.5)
        self.resto = bytearray()
        self.vuelta = []
        self.empezada = False
        self.descartados = 0

    def _orden(self, codigo):
        self.serie.write(bytes((0xA5, codigo)))

    def _leer(self, n, plazo=1.0):
        datos, fin = b"", time.monotonic() + plazo
        while len(datos) < n:
            if time.monotonic() > fin:
                raise OSError("el radar no contesta")
            datos += self.serie.read(n - len(datos))
        return datos

    def _respuesta(self, tipo, largo):
        d = self._leer(7)
        if d[:2] != b"\xa5\x5a" or d[6] != tipo or d[2] != largo:
            raise OSError(f"descriptor inesperado: {d.hex()}")

    def parar(self):
        self._orden(PARAR)
        time.sleep(0.05)
        self.serie.reset_input_buffer()
        self.resto.clear()
        self.vuelta, self.empezada = [], False

    def reiniciar(self):
        self._orden(REINICIAR)
        time.sleep(1.0)
        self.serie.reset_input_buffer()

    def info(self):
        self._orden(INFO)
        self._respuesta(0x04, 20)
        modelo, menor, mayor, placa = struct.unpack("<4B", self._leer(4))
        return {"modelo": modelo, "firmware": f"{mayor}.{menor}",
                "placa": placa, "serie": self._leer(16).hex()}

    def salud(self):
        """(estado, código): 0 bien, 1 aviso, 2 error."""
        self._orden(SALUD)
        self._respuesta(0x06, 3)
        return struct.unpack("<BH", self._leer(3))

    def empezar(self):
        self.parar()
        if self.salud()[0] == 2:
            self.reiniciar()
            if self.salud()[0] == 2:
                raise OSError("el radar dice que tiene un error")
        self._orden(ESCANEAR)
        self._respuesta(0x81, 5)

    def meter(self, datos):
        """Bytes recibidos -> vueltas completas [(ángulo, mm), ...]."""
        self.resto += datos
        hechas, i = [], 0
        while len(self.resto) - i >= 5:
            p = paquete(self.resto[i:i + 5])
            if p is None:           # descolocado: avanzar un byte
                i += 1
                self.descartados += 1
                continue
            i += 5
            inicio, angulo, mm, _ = p
            if inicio:
                if self.empezada and self.vuelta:
                    hechas.append(self.vuelta)
                self.vuelta, self.empezada = [], True
            if self.empezada and len(self.vuelta) < 2000:
                self.vuelta.append((angulo, mm))
        del self.resto[:i]
        return hechas

    def leer(self):
        return self.meter(self.serie.read(max(1, self.serie.in_waiting)))

    def cerrar(self):
        try:
            self.parar()
        finally:
            self.serie.close()


class HiloRadar:
    """Lee sin parar y guarda solo la última vuelta."""

    def __init__(self, puerto=None):
        self.puerto = puerto
        self.fallo = None
        self.ultima = None          # (momento, vuelta)
        self._fin = threading.Event()
        self._hilo = threading.Thread(target=self._bucle, daemon=True)
        self._hilo.start()

    def _bucle(self):
        radar = None
        try:
            radar = Radar(self.puerto or buscar_puerto())
            radar.empezar()
            while not self._fin.is_set():
                for vuelta in radar.leer():
                    self.ultima = (time.monotonic(), vuelta)
        except (OSError, serial.SerialException) as e:
            self.fallo = str(e)
        finally:
            if radar:
                try:
                    radar.cerrar()
                except (OSError, serial.SerialException):
                    pass

    def cerrar(self):
        self._fin.set()
        self._hilo.join(timeout=3)
