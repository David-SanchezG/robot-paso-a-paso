"""Medida de verdad del oído: frases sintetizadas con Piper (no son voces
de personas ni un micrófono real) → detector → faster-whisper → reglas.

    CEREBRO_NOMBRE=Pepito CEREBRO_VOZ=voces/es_ES-davefx-medium.onnx \\
    python3 pruebas/prueba_oido.py modelos/base modelos/small

Pasa de 300 MB de memoria.
"""
import os
import sys
import time

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))
from cerebro.oido import Segmentador, Whisper  # noqa: E402
from cerebro.reglas import interpretar  # noqa: E402

NOMBRE = os.environ.get("CEREBRO_NOMBRE", "Robot")
ORDENES = [
    ("para", "parar"), ("ven", "ven"), ("ven aquí", "ven"),
    ("sígueme", "seguir"), ("vete a casa", "casa"), ("baila", "baila"),
    ("saluda", "saluda"), ("¿qué hora es?", "hora"), ("¿qué ves?", "que_ves"),
    ("¿qué temperatura hace?", "temperatura"), ("más alto", "mas_alto"),
    ("más bajo", "mas_bajo"), ("duérmete", "dormir"),
    ("¿cómo te llamas?", "nombre"),
]
FRASES = [(f"{NOMBRE}, {f}".rstrip("?") + ("?" if f.endswith("?") else "."), o)
          for f, o in ORDENES] + [("Para.", "parar")]
AJENAS = [
    "Mañana vamos a comprar pan.", "¿Has visto las llaves del coche?",
    "La película empieza a las diez.", "Ven a ver lo que han dicho.",
    "Hoy hace mucho calor en la calle.", "Me voy a dormir un rato.",
    "¿Qué hora es en Londres?", "Baila muy bien tu hermana.",
]


def sintetizar(voz, texto):
    """La frase de Piper, pasada a 16 kHz quitando antes lo que no cabe."""
    trozos = list(voz.synthesize(texto))
    x = np.concatenate([t.audio_int16_array for t in trozos]).astype(float)
    hz = trozos[0].sample_rate
    n = np.arange(-63, 64)
    corte = 7500 / hz
    filtro = 2 * corte * np.sinc(2 * corte * n) * np.hamming(n.size)
    x = np.convolve(x, filtro, "same")
    t = np.arange(0, x.size, hz / 16000)
    return np.interp(t, np.arange(x.size), x)


def condicion(x, pico, ruido, semilla):
    """Con silencio alrededor, al nivel y con el ruido pedidos (16 bits)."""
    x = np.concatenate([np.zeros(12800), x / np.abs(x).max() * pico,
                        np.zeros(16000)])
    x += np.random.default_rng(semilla).normal(0, ruido, x.size)
    return np.clip(x, -32768, 32767).astype("<i2").tobytes()


def main(modelos):
    from piper import PiperVoice
    voz = PiperVoice.load(os.environ["CEREBRO_VOZ"])
    hechas = [sintetizar(voz, f) for f, _ in FRASES]
    ajenas = [sintetizar(voz, f) for f in AJENAS]
    # (nombre, pico de la voz, desviación del ruido)
    condiciones = [("limpio", 8000, 2), ("flojo y con ruido", 800, 40)]
    for ruta in modelos:
        motor = Whisper(ruta)
        for etiqueta, pico, ruido in condiciones:
            bien = falsas = total_s = audio_s = 0
            for i, ((frase, esperado), x) in enumerate(zip(FRASES, hechas)):
                trozos = Segmentador().meter(condicion(x, pico, ruido, i))
                ordenes, textos = [], []
                for t in trozos:
                    audio_s += t.size / 16000
                    antes = time.monotonic()
                    textos.append(motor.texto(t, NOMBRE))
                    total_s += time.monotonic() - antes
                    ordenes.append(interpretar(textos[-1], NOMBRE)[0])
                if esperado in ordenes:
                    bien += 1
                else:
                    print(f"    fallo: {frase!r} -> {textos}")
            for i, x in enumerate(ajenas):
                for t in Segmentador().meter(condicion(x, pico, ruido, 90 + i)):
                    texto = motor.texto(t, NOMBRE)
                    orden = interpretar(texto, NOMBRE)[0]
                    if orden:
                        falsas += 1
                        print(f"    falsa: {AJENAS[i]!r} -> {texto!r} {orden}")
            solo = np.random.default_rng(5).normal(0, max(ruido, 30),
                                                   160000).astype("<i2")
            for t in Segmentador().meter(solo.tobytes()):
                falsas += bool(interpretar(motor.texto(t, NOMBRE), NOMBRE)[0])
            print(f"{os.path.basename(ruta.rstrip('/'))}, {etiqueta}: "
                  f"{bien}/{len(FRASES)} órdenes, {falsas} falsas de "
                  f"{len(AJENAS)} ajenas, {total_s / len(FRASES):.2f} s por "
                  f"orden, {total_s / max(audio_s, 0.001):.2f} veces la duración")


if __name__ == "__main__":
    main(sys.argv[1:] or [os.path.join(os.path.dirname(AQUI), "modelos",
                                       "small")])
