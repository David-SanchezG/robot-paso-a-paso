"""El programa de la Pi entero con la ESP32 simulada y un oído de mentira
(el "audio" es el texto). Comprueba el camino, no el reconocimiento."""
import os
import signal
import subprocess
import sys
import tempfile
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
PI = os.path.dirname(AQUI)
sys.path[:0] = [PI, AQUI]
from cerebro.oido import Segmentador  # noqa: E402
from esp32_simulada import EspSimulada  # noqa: E402

fallos = 0


def comprobar(bien, que):
    global fallos
    print("  OK " if bien else "  MAL", que)
    fallos += not bien


def segmentos():
    """El detector de voz con tonos: silencio, tono, silencio."""
    import numpy as np
    hz = 16000
    ruido = np.random.default_rng(1).normal(0, 20, hz * 4)
    t = np.arange(hz)
    ruido[hz:2 * hz] += 2000 * np.sin(2 * np.pi * 300 * t / hz)
    datos = ruido.astype("<i2").tobytes()
    s, frases = Segmentador(), []
    for i in range(0, len(datos), 960):
        frases += s.meter(datos[i:i + 960])
    comprobar(len(frases) == 1 and 1.2 < frases[0].size / hz < 2.0,
              "un tono de 1 s: una frase de entre 1,2 y 2 s")
    golpe = np.zeros(hz, "<i2")
    golpe[8000:8900] = 9000
    golpe[8000:8900:2] = -9000
    comprobar(not Segmentador().meter(golpe.tobytes() + bytes(hz * 2)),
              "un golpe corto no es una frase")


def ordenes(e, desde):
    return [o for o in e.ordenes[desde:]]


def decir(e, texto, espera=1.8):
    n = len(e.ordenes)
    datos = texto.encode()
    e.audio.append(datos + bytes(len(datos) % 2))
    time.sleep(espera)
    return [{k: v for k, v in o.items() if k != "id"} for o in ordenes(e, n)]


def camino():
    e = EspSimulada()
    with tempfile.TemporaryDirectory() as d:
        entorno = dict(os.environ, CEREBRO_OIDO="falso",
                       CEREBRO_OJOS="falsos", CEREBRO_CAMARA="falsa",
                       CEREBRO_VOZ="falsa",
                       PYTHONDONTWRITEBYTECODE="1")
        registro = os.path.join(d, "registro")
        with open(registro, "w") as f:
            p = subprocess.Popen(
                [sys.executable, "-u", "-m", "cerebro", "--puerto", e.puerto,
                 "--socket", os.path.join(d, "s"), "--web", "0"],
                cwd=PI, env=entorno, stdout=f, stderr=f)
        try:
            time.sleep(1.5)
            comprobar(e.latido.get("oye") is True, "la Pi dice que oye")
            comprobar(decir(e, "Robot, baila") == [],
                      "sin activar la escucha no llega audio")
            e.audio.clear()
            e.escucha = True
            time.sleep(0.3)
            comprobar(decir(e, "Robot, baila")
                      == [{"o": "gesto", "v": "baile"}], "nombre y orden")
            comprobar(e.frases_oidas == 1, "y lo dice")
            comprobar(decir(e, "Robot, ven")
                      == [{"o": "avanzar", "cm": 30}], "ven: 30 cm")
            comprobar(decir(e, "Para") == [{"o": "parar"}], "para sin nombre")
            comprobar(decir(e, "secreto de la familia") == [], "ajena: nada")
            n = e.frases_oidas
            comprobar(decir(e, "Robot, qué hora es") == []
                      and e.frases_oidas == n + 1 and len(e.voz) > 3200,
                      "la hora, en voz alta")
            comprobar(decir(e, "Robot, más alto")[0]
                      == {"o": "volumen", "n": 6}, "más alto")
            e.despierto = True
            time.sleep(0.3)
            comprobar(decir(e, "saluda") == [{"o": "gesto", "v": "saludo"}],
                      "tras Hi ESP, sin nombre")
        finally:
            p.send_signal(signal.SIGTERM)
            p.wait(5)
            e.cerrar()
        with open(registro) as f:
            salida = f.read()
        comprobar("secreto" not in salida, "lo ajeno no queda en el registro")
        if fallos:
            print(salida)


segmentos()
camino()
sys.exit(1 if fallos else 0)
