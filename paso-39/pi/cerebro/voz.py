"""La voz (paso 37): Piper en la Pi y envío a la ESP32 sin adelantarse.

La ESP32 dice cuántas muestras ha usado (tramas 'P') y la Pi nunca tiene
más de 300 ms mandados y sin usar.
"""
import os
import queue
import struct
import threading
import time

import numpy as np

HZ = 16000
TROZO = 320              # 20 ms por trama
VENTANA = 4800           # 300 ms de adelanto como mucho
SIN_NOTICIAS_S = 2.0
ULTIMA, PRIMERA = 1, 2
HABLANDO, TERMINADO, CORTADO = 0, 1, 2
VOZ = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(
    __file__))), "voces", "es_ES-davefx-medium.onnx")


def a_16k(x, hz):
    """De la frecuencia de la voz a 16 kHz, quitando antes lo que no cabe."""
    x = np.asarray(x, np.float64)
    if hz != HZ and x.size:
        n = np.arange(-63, 64)
        corte = 7500 / hz
        filtro = 2 * corte * np.sinc(2 * corte * n) * np.hamming(n.size)
        x = np.convolve(x, filtro)[63:63 + x.size]
        x = np.interp(np.arange(0, x.size, hz / HZ), np.arange(x.size), x)
    return np.clip(np.round(x), -32768, 32767).astype("<i2")


class Piper:
    def __init__(self, ruta=None):
        ruta = ruta or os.environ.get("CEREBRO_VOZ", VOZ)
        if not os.path.isfile(ruta):
            raise FileNotFoundError(f"falta la voz en {ruta} (ver README)")
        try:
            from piper_tts import PiperVoice      # nombre nuevo del módulo
        except ImportError:
            from piper import PiperVoice
        self.voz = PiperVoice.load(ruta)

    def pcm(self, texto):
        trozos = list(self.voz.synthesize(texto))
        if not trozos:
            return np.zeros(0, "<i2")
        x = np.concatenate([t.audio_int16_array for t in trozos])
        return a_16k(x, trozos[0].sample_rate)


class VozFalsa:
    """Para las pruebas: un pitido tan largo como el texto."""

    def pcm(self, texto):
        print("Digo:", texto)
        t = np.arange(len(texto) * 320)
        return (3000 * np.sin(t * 0.2)).astype("<i2")


class Emisor:
    """El control de flujo, sin hilos ni puertos."""

    def __init__(self):
        self.turno = 0
        self.datos = None
        self.enviadas = self.consumidas = 0
        self.noticias = 0.0

    @property
    def activo(self):
        return self.datos is not None

    def empezar(self, pcm, ahora):
        self.turno = self.turno % 255 + 1
        self.datos = pcm if pcm.size else None
        self.enviadas = self.consumidas = 0
        self.noticias = ahora

    def pendientes(self, ahora):
        """Los datos de las tramas 'S' que ya se pueden mandar."""
        salida = []
        if not self.activo:
            return salida
        if ahora - self.noticias > SIN_NOTICIAS_S:
            self.datos = None
            return salida
        total = self.datos.size
        while self.enviadas < total:
            fin = min(total, self.enviadas + TROZO)
            if fin - self.consumidas > VENTANA:
                break
            banderas = ((PRIMERA if self.enviadas == 0 else 0)
                        | (ULTIMA if fin == total else 0))
            salida.append(bytes((self.turno, banderas))
                          + self.datos[self.enviadas:fin].tobytes())
            self.enviadas = fin
        return salida

    def recibir(self, datos, ahora):
        """Una trama 'P'. Devuelve el estado si es de esta frase."""
        if len(datos) != 6:
            return None
        turno, estado, consumidas = struct.unpack("<BBI", datos)
        if turno != self.turno or not self.activo:
            return None
        self.noticias = ahora
        self.consumidas = consumidas
        if estado != HABLANDO:
            self.datos = None
        return estado


class Voz:
    """Sintetiza en un hilo aparte para no dejar de latir."""

    def __init__(self, motor, enlace):
        self.motor = motor
        self.enlace = enlace
        self.emisor = Emisor()
        self.textos = queue.Queue()
        self.audios = queue.Queue()
        self.pedida = 0           # número de la última frase pedida
        self.lista = 0            # la última que ya ha salido del hilo
        threading.Thread(target=self._trabajar, daemon=True).start()

    @property
    def hablando(self):
        return self.pedida != self.lista or self.emisor.activo

    def decir(self, texto):
        self.pedida += 1
        self.textos.put((self.pedida, texto))

    def callar(self):
        self.lista = self.pedida
        self.emisor.datos = None

    def _trabajar(self):
        while True:
            numero, texto = self.textos.get()
            try:
                pcm = self.motor.pcm(texto)
            except Exception as e:
                print("No puedo hablar:", e)
                pcm = np.zeros(0, "<i2")
            self.audios.put((numero, pcm))

    def atender(self, ahora=None):
        ahora = time.monotonic() if ahora is None else ahora
        while not self.audios.empty():
            numero, pcm = self.audios.get()
            if numero == self.pedida and numero != self.lista:
                self.lista = numero           # vale la última
                self.emisor.empezar(pcm, ahora)
        for datos in self.emisor.pendientes(ahora):
            self.enlace.enviar("S", datos)

    def recibir(self, datos):
        if self.emisor.recibir(datos, time.monotonic()) == CORTADO:
            self.callar()         # caricia o botón


def crear_voz(enlace):
    """Devuelve None si no se puede: el robot contesta por la pantalla."""
    try:
        if os.environ.get("CEREBRO_VOZ") == "falsa":
            return Voz(VozFalsa(), enlace)
        return Voz(Piper(), enlace)
    except Exception as e:
        print("Sin voz:", e)
        return None
