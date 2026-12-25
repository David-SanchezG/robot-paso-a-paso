"""La cámara. La de verdad (Picamera2) y una falsa para las pruebas.

Las imágenes solo viven en memoria: nada se escribe en el disco.
"""
import io
import os
import threading
import time
from collections import deque

TAMANO = (640, 480)        # poca resolución: va ligero por el wifi
IMAGENES_S = 20            # las que se le piden a la cámara


class Buzon(io.BufferedIOBase):
    """Guarda solo la última foto JPEG y avisa a quien la espera."""

    def __init__(self):
        super().__init__()
        self.condicion = threading.Condition()
        self.foto = None
        self.numero = 0
        self.momentos = deque(maxlen=40)

    def writable(self):
        return True

    def write(self, foto):
        with self.condicion:
            self.foto = bytes(foto)
            self.numero += 1
            self.momentos.append(time.monotonic())
            self.condicion.notify_all()
        return len(foto)

    def vaciar(self):
        with self.condicion:
            self.foto = None
            self.momentos.clear()
            self.condicion.notify_all()

    def esperar(self, visto, plazo=1.0):
        with self.condicion:
            self.condicion.wait_for(lambda: self.numero != visto, plazo)
            return self.numero, self.foto

    def por_segundo(self):
        with self.condicion:
            m = list(self.momentos)
        if len(m) < 2 or time.monotonic() - m[-1] > 1:
            return 0.0
        return (len(m) - 1) / (m[-1] - m[0])


class CamaraPi:
    """Raspberry Pi Camera Module 3 con Picamera2."""

    def __init__(self, buzon):
        self.buzon = buzon
        self.camara = None

    def encender(self):
        from libcamera import controls
        from picamera2 import Picamera2
        from picamera2.encoders import JpegEncoder
        from picamera2.outputs import FileOutput

        camara = Picamera2()
        try:
            camara.configure(camara.create_video_configuration(
                main={"size": TAMANO}, controls={"FrameRate": IMAGENES_S}))
            camara.start_recording(JpegEncoder(), FileOutput(self.buzon))
            camara.set_controls({"AfMode": controls.AfModeEnum.Continuous})
        except Exception:
            camara.close()
            raise
        self.camara = camara

    def apagar(self):
        if self.camara:
            try:
                self.camara.stop_recording()
            finally:
                self.camara.close()
                self.camara = None
        self.buzon.vaciar()


class CamaraFalsa:
    """Sin cámara: unos bytes con forma de JPEG a ritmo fijo."""

    FOTO = b"\xff\xd8" + b"falsa" * 200 + b"\xff\xd9"

    def __init__(self, buzon):
        self.buzon = buzon
        self.encendida = False
        self._hilo = None

    def encender(self):
        self.encendida = True
        self._hilo = threading.Thread(target=self._bucle, daemon=True)
        self._hilo.start()

    def _bucle(self):
        while self.encendida:
            self.buzon.write(self.FOTO)
            time.sleep(1 / IMAGENES_S)

    def apagar(self):
        self.encendida = False
        if self._hilo:
            self._hilo.join()
        self.buzon.vaciar()


def crear_camara(buzon):
    falsa = os.environ.get("CEREBRO_CAMARA") == "falsa"
    return (CamaraFalsa if falsa else CamaraPi)(buzon)
