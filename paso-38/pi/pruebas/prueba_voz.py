"""La voz de la Pi a la ESP32: el Emisor de verdad, las tramas y el búfer
de la placa en C++, con un reloj simulado y retrasos de USB al azar.

Con CEREBRO_VOZ apuntando a la voz de Piper usa frases sintetizadas; sin
ella, ruido. El amplificador se simula gastando 160 muestras cada 10 ms.
"""
import ctypes
import os
import random
import subprocess
import sys
import tempfile
from collections import deque

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
PI = os.path.dirname(AQUI)
sys.path.insert(0, PI)
from cerebro.tramas import Analizador, montar  # noqa: E402
from cerebro.voz import VENTANA, Emisor, Piper, a_16k  # noqa: E402


def biblioteca(carpeta):
    so = os.path.join(carpeta, "altavoz.so")
    subprocess.run(["g++", "-std=c++17", "-Wall", "-Wextra", "-shared",
                    "-fPIC", "-o", so,
                    os.path.join(AQUI, "prueba_altavoz.cpp")], check=True)
    lib = ctypes.CDLL(so)
    lib.sacar.restype = lib.lleno.restype = ctypes.c_size_t
    return lib


def pasar(lib, pcm, retraso_ms, semilla, cortar_en=None, emisor=None):
    """Una frase entera. retraso_ms: el peor de cada sentido."""
    azar = random.Random(semilla)
    emisor = emisor or Emisor()
    lib.reiniciar()
    ida, vuelta = deque(), deque()
    ultima_ida = ultima_vuelta = 0
    a_pi = Analizador()
    salida, adelanto, ms = [], 0, 0
    trozo = (ctypes.c_int16 * 160)()
    emisor.empezar(pcm, 0.0)

    def viajar(cola, datos, antes):
        llega = max(antes, ms + azar.randint(0, retraso_ms))
        # en el USB los bytes pueden llegar partidos
        while datos:
            n = azar.randint(1, 700)
            cola.append((llega, datos[:n]))
            datos = datos[n:]
        return llega

    while emisor.activo and ms < 60000:
        for d in emisor.pendientes(ms / 1000):
            ultima_ida = viajar(ida, montar("S", d), ultima_ida)
        adelanto = max(adelanto, emisor.enviadas - emisor.consumidas)
        while ida and ida[0][0] <= ms:
            b = ida.popleft()[1]
            lib.meter(b, len(b), ms)
        if ms == cortar_en:
            lib.cortar()
        if ms % 10 == 0:                         # la tarea de audio
            k = lib.sacar(trozo, 160, ms)
            if k or (lib.activo() and lib.arrancado()):
                salida.append(np.array(trozo[:k] + [0] * (160 - k), "<i2"))
        if ms % 40 == 0 and ms:                  # la trama 'P'
            p = (ctypes.c_uint8 * 6)()
            lib.informe(p)
            ultima_vuelta = viajar(vuelta, montar("P", bytes(p)),
                                   ultima_vuelta)
        while vuelta and vuelta[0][0] <= ms:
            for _, datos in a_pi.meter(vuelta.popleft()[1]):
                emisor.recibir(datos, ms / 1000)
        ms += 1
    sonado = np.concatenate(salida) if salida else np.zeros(0, "<i2")
    return {"sonado": sonado, "huecos": lib.huecos(),
            "perdidas": lib.perdidas(), "malas": lib.malas(),
            "lleno": lib.lleno(), "adelanto": adelanto, "ms": ms,
            "activo": emisor.activo}


def igual(r, pcm):
    """Idéntico; solo sobra el silencio que rellena el último trozo."""
    s = r["sonado"]
    return (s.size - pcm.size in range(160) and np.array_equal(s[:pcm.size], pcm)
            and not s[pcm.size:].any())


def main():
    if os.environ.get("CEREBRO_VOZ", "falsa") != "falsa":
        motor = Piper()
        audios = [motor.pcm(t) for t in (
            "Sí.", "Son las 12 y 45.", "Aquí estamos a 22 grados.",
            "Me parece que veo una persona, una taza y un teclado. "
            "Y creo que no me dejo nada en la mesa.")]
        que = "voz de Piper"
    else:
        azar = np.random.default_rng(1)
        audios = [azar.integers(-20000, 20000, n).astype("<i2")
                  for n in (100, 2400, 16001, 90000)]
        que = "ruido"
    fallos = 0

    def comprobar(bien, texto):
        nonlocal fallos
        print("  OK " if bien else "  MAL", texto)
        fallos += not bien

    t = np.arange(22050) / 22050
    alto = a_16k(10000 * np.sin(2 * np.pi * 10000 * t), 22050)
    bajo = a_16k(10000 * np.sin(2 * np.pi * 1000 * t), 22050)
    comprobar(bajo.size == 16000 and 6800 < bajo[200:-200].std() < 7300
              and alto[200:-200].std() < 200,
              "22050 a 16000 Hz: pasa 1 kHz, no 10 kHz")

    with tempfile.TemporaryDirectory() as d:
        lib = biblioteca(d)
        for retraso in (0, 20, 50, 80):
            r = [pasar(lib, a, retraso, s)
                 for s in range(25) for a in audios]
            bien = sum(igual(x, audios[i % len(audios)])
                       and not (x["huecos"] or x["perdidas"] or x["malas"])
                       for i, x in enumerate(r))
            comprobar(bien == len(r) and max(x["adelanto"] for x in r)
                      <= VENTANA,
                      f"{que}, retraso hasta {retraso} ms: {bien}/{len(r)} "
                      f"idénticas y sin huecos; adelanto máximo "
                      f"{max(x['adelanto'] for x in r) / 16:.0f} ms, búfer "
                      f"máximo {max(x['lleno'] for x in r) / 16:.0f} ms")
        largo = audios[-1]
        for retraso in (150, 250, 400):          # hasta dónde aguanta
            r = [pasar(lib, largo, retraso, s) for s in range(25)]
            print(f"  --  retraso hasta {retraso} ms: "
                  f"{sum(x['huecos'] > 0 for x in r)}/25 con huecos, "
                  f"{sum(x['perdidas'] > 0 for x in r)}/25 con pérdidas")
        e = Emisor()
        r = pasar(lib, largo, 20, 3, cortar_en=700, emisor=e)
        comprobar(not r["activo"] and r["ms"] < 900
                  and r["sonado"].size < 16000, "cortar: calla y la Pi lo sabe")
        r = pasar(lib, audios[1], 20, 4, emisor=e)
        comprobar(igual(r, audios[1]), "y la frase siguiente suena entera")
    sys.exit(1 if fallos else 0)


if __name__ == "__main__":
    main()
