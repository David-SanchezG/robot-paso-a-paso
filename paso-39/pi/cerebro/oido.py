"""Del audio de la ESP32 a texto, sin internet (paso 36).

Segmentador: detector de voz por energía, corta el audio en frases.
Oido: transcribe cada frase con faster-whisper en la CPU, en un hilo
aparte para no dejar de latir. El audio solo vive en memoria y se borra
al transcribirlo.
"""
import os
import queue
import threading
import time
from collections import deque

import numpy as np

from .reglas import normalizar

HZ = 16000
BLOQUE = 320               # 20 ms
ARRANQUE = 3               # bloques fuertes seguidos para empezar
PREVIOS = 15               # 300 ms que se guardan de antes
SILENCIO = 30              # 600 ms callado: fin de la frase
MINIMO = 8                 # menos de 160 ms de voz: un golpe
MAXIMO = 8 * 50            # 8 s y se corta
CORTE_S = 0.5              # sin audio este tiempo: la frase ha acabado
# Cuánto sobre el ruido de fondo para ser voz. Con un micrófono real puede
# hacer falta tocar el mínimo (en unidades de 16 bits)
FACTOR = 2.0
MINIMO_RMS = float(os.environ.get("CEREBRO_MINIMO_RMS", 25))
MODELO = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(
    __file__))), "modelos", "small")


class Segmentador:
    def __init__(self):
        # Volumen de los últimos 3 s: el fondo es lo más flojo de ellos.
        # Se conserva aunque se tire una frase a medias
        self.historia = deque(maxlen=150)
        self.vaciar()

    def vaciar(self):
        self.resto = b""
        self.previos = deque(maxlen=PREVIOS)
        self.frase = []
        self.fuertes = self.callados = self.voz = 0
        self.hablando = False

    def meter(self, datos):
        """Devuelve las frases que se han completado (arrays int16)."""
        datos = self.resto + datos
        n = len(datos) // (2 * BLOQUE)
        self.resto = datos[n * 2 * BLOQUE:]
        frases = []
        for i in range(n):
            b = np.frombuffer(datos, "<i2", BLOQUE, i * 2 * BLOQUE)
            rms = float(np.std(b.astype(np.float32)))
            self.historia.append(rms)
            fondo = float(np.percentile(self.historia, 10))
            fuerte = rms > max(fondo * FACTOR, MINIMO_RMS)
            if not self.hablando:
                self.previos.append(b)
                if fuerte:
                    self.fuertes += 1
                    if self.fuertes >= ARRANQUE:
                        self.hablando = True
                        self.frase = list(self.previos)
                        self.voz, self.callados = self.fuertes, 0
                else:
                    self.fuertes = 0
                continue
            self.frase.append(b)
            self.voz += fuerte
            self.callados = 0 if fuerte else self.callados + 1
            if self.callados >= SILENCIO or len(self.frase) >= MAXIMO:
                frase = self.terminar()
                if frase is not None:
                    frases.append(frase)
        return frases

    def terminar(self):
        """Cierra la frase a medias. Devuelve None si no la había."""
        frase = None
        if self.hablando and self.voz >= MINIMO:
            frase = np.concatenate(self.frase)
        resto = self.resto
        self.vaciar()
        self.resto = resto
        return frase


class Whisper:
    def __init__(self, ruta=None):
        ruta = ruta or os.environ.get("CEREBRO_WHISPER", MODELO)
        if not os.path.isdir(ruta):
            raise FileNotFoundError(f"falta el modelo en {ruta} (ver README)")
        from faster_whisper import WhisperModel
        # local_files_only: nunca se descarga nada sobre la marcha
        self.modelo = WhisperModel(
            ruta, device="cpu",
            compute_type="int8", cpu_threads=4, local_files_only=True)

    def texto(self, audio, nombre):
        """audio: int16 a 16 kHz. nombre: ayuda a escribirlo bien."""
        x = audio.astype(np.float32)
        x -= x.mean()
        pico = float(np.abs(x).max())
        if pico == 0:
            return ""
        x *= 0.9 / pico              # el micrófono llega muy bajo
        pista = f"Órdenes para {nombre}." if nombre else None
        trozos, _ = self.modelo.transcribe(
            x, language="es", beam_size=5, vad_filter=True,
            condition_on_previous_text=False, without_timestamps=True,
            initial_prompt=pista)
        buenos = [t.text for t in trozos
                  if not (t.no_speech_prob > 0.6 and t.avg_logprob < -1)]
        x.fill(0)
        texto = " ".join(buenos).strip()
        # Con ruido, a veces repite la pista: no vale
        if pista and normalizar(texto) == normalizar(pista):
            return ""
        return texto


class OidoFalso:
    """Para las pruebas: el "audio" es el texto en UTF-8."""

    def texto(self, audio, nombre):
        return audio.tobytes().rstrip(b"\0").decode("utf-8", "ignore")


class Oido:
    def __init__(self, motor, falso=False):
        self.motor = motor
        self.falso = falso
        self.segmentador = Segmentador()
        self.pendientes = queue.Queue(maxsize=2)
        self.hechas = queue.Queue()
        self.ultimo = 0.0
        self.despierto = False
        self.nombre = ""
        self.tanda = 0                  # cambia al vaciar: lo viejo no vale
        threading.Thread(target=self._trabajar, daemon=True).start()

    def meter(self, datos, despierto=False, nombre="", ahora=None):
        self.ultimo = time.monotonic() if ahora is None else ahora
        self.despierto |= despierto
        self.nombre = nombre
        if self.falso:
            self._encolar(np.frombuffer(datos[:len(datos) & ~1], "<i2").copy())
            return
        for frase in self.segmentador.meter(datos):
            self._encolar(frase)

    def atender(self, ahora=None):
        """Si la ESP32 deja de mandar, la frase ha terminado."""
        ahora = time.monotonic() if ahora is None else ahora
        if self.segmentador.hablando and ahora - self.ultimo > CORTE_S:
            frase = self.segmentador.terminar()
            if frase is not None:
                self._encolar(frase)

    def vaciar(self):
        """Lo que estuviera a medias se tira (el robot va a hablar)."""
        self.tanda += 1
        self.despierto = False
        self.segmentador.vaciar()

    def _encolar(self, frase):
        trabajo = (frase, self.despierto, self.nombre, self.tanda)
        self.despierto = False
        while True:
            try:
                return self.pendientes.put_nowait(trabajo)
            except queue.Full:          # va atrasado: se pierde la más vieja
                try:
                    self.pendientes.get_nowait()[0].fill(0)
                except queue.Empty:
                    pass

    def _trabajar(self):
        while True:
            frase, despierto, nombre, tanda = self.pendientes.get()
            try:
                texto = self.motor.texto(frase, nombre)
            except Exception as e:
                print("No puedo transcribir:", e)
                texto = ""
            if frase.flags.writeable:
                frase.fill(0)           # el audio se borra ya
            del frase
            if texto and tanda == self.tanda:
                self.hechas.put((texto, despierto))

    def frases(self):
        """Las transcritas desde la última vez: (texto, despierto)."""
        salida = []
        while not self.hechas.empty():
            salida.append(self.hechas.get())
        return salida


def crear_oido():
    """Devuelve None si no se puede: el robot sigue sin entender."""
    try:
        if os.environ.get("CEREBRO_OIDO") == "falso":
            return Oido(OidoFalso(), falso=True)
        return Oido(Whisper())
    except Exception as e:
        print("Sin oído:", e)
        return None
