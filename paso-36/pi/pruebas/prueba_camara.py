"""Cámara falsa y ESP32 simulada: privacidad, código y página."""
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__))
PI = os.path.dirname(AQUI)
sys.path[:0] = [PI, AQUI]
from cerebro.vista import Vista  # noqa: E402
from cerebro.web import Puerta, de_la_red  # noqa: E402
from esp32_simulada import EspSimulada  # noqa: E402

fallos = 0


def comprobar(bien, que):
    global fallos
    print("  OK " if bien else "  MAL", que)
    fallos += not bien


class Apunta:
    """Cerebro y cámara de mentira que apuntan en qué orden pasa todo."""

    def __init__(self):
        self.pasos = []
        self.telemetria = {"camara": False}
        self.telemetria_en = 0.0
        self.apagando = False
        self.vista = Vista(self, self)

    def latir(self):
        self.pasos.append("punto" if self.vista.indicador else "sin punto")

    def encender(self):
        self.pasos.append("camara")

    def apagar(self):
        self.pasos.append("camara fuera")

    def vuelta(self, t, eco=None):
        if eco is not None:
            self.telemetria, self.telemetria_en = {"camara": eco}, t
        self.vista.atender(t)


def reglas():
    c = Apunta()
    c.vista.pedir(True)
    c.vuelta(0.0, False)
    c.vuelta(0.1, False)
    comprobar(c.pasos == ["punto"], "sin confirmación no hay cámara")
    c.vuelta(0.2, True)
    comprobar(c.pasos == ["punto", "camara"], "primero el punto, luego ver")
    c.vista.pedir(False)
    c.vuelta(0.3, True)
    comprobar(c.pasos[-2:] == ["camara fuera", "sin punto"],
              "primero deja de ver, luego quita el punto")

    c = Apunta()
    c.vista.pedir(True)
    c.vuelta(0.0, False)
    c.vuelta(2.5, False)
    comprobar("camara" not in c.pasos and not c.vista.indicador,
              "si no confirma en 2 s, se rinde")

    for que, cambio in (("sin telemetría", None), ("apagando", "apagando")):
        c = Apunta()
        c.vista.pedir(True)
        c.vuelta(0.0, False)
        c.vuelta(0.1, True)
        if cambio:
            c.apagando = True
        c.vuelta(3.0)
        comprobar(not c.vista.encendida, f"{que}: se apaga")

    p = Puerta()
    comprobar(p.probar("1", None) is not None, "sin robot no entra nadie")
    for _ in range(5):
        p.probar("0000", 4821)
    comprobar(p.probar("4821", 4821) == "Espera medio minuto",
              "cinco fallos: cerrada")
    comprobar(de_la_red("192.168.1.30") and not de_la_red("8.8.8.8"),
              "solo direcciones de casa")


def puerto_libre():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def ficheros(raiz):
    return {os.path.join(r, f) for r, _, fs in os.walk(raiz) for f in fs}


def entera():
    with tempfile.TemporaryDirectory() as tmp:
        sock = os.path.join(tmp, "ordenes.sock")
        web = puerto_libre()
        base = f"http://127.0.0.1:{web}"

        def pedir(ruta):
            try:
                with urllib.request.urlopen(base + ruta, timeout=5) as r:
                    return r.status, r.read()
            except urllib.error.HTTPError as e:
                return e.code, e.read()

        antes = ficheros(PI)
        esp = EspSimulada()
        cerebro = subprocess.Popen(
            [sys.executable, "-m", "cerebro", "--puerto", esp.puerto,
             "--socket", sock, "--web", str(web)], cwd=PI,
            env=dict(os.environ, CEREBRO_CAMARA="falsa", CEREBRO_OJOS="falsos", TMPDIR=tmp,
                     PYTHONDONTWRITEBYTECODE="1"))
        try:
            time.sleep(1.5)
            comprobar(not esp.camara, "al arrancar, cámara apagada")
            comprobar(pedir("/")[0] == 200, "la página carga")
            comprobar(pedir("/cam?c=0000&v=1")[0] == 403
                      and pedir("/video?c=0000")[0] == 403,
                      "sin el código, ni encender ni ver")
            comprobar(pedir("/cam?c=4821&v=1")[0] == 200, "con código")
            time.sleep(1)
            comprobar(esp.camara, "punto rojo encendido")
            video = urllib.request.urlopen(base + "/video?c=4821", timeout=5)
            visto, inicio = b"", time.monotonic()
            while time.monotonic() - inicio < 3:
                visto += video.read1(65536)
            fotos = visto.count(b"--foto") / (time.monotonic() - inicio)
            comprobar(fotos >= 15, f"{fotos:.1f} imágenes por segundo "
                      "(cámara falsa a 20)")
            r = subprocess.run(
                [sys.executable, "-m", "cerebro.orden", "--socket", sock,
                 '{"o":"camara","v":false}'],
                cwd=PI, capture_output=True, text=True, timeout=10)
            comprobar(json.loads(r.stdout)["ok"], "orden de apagar")
            inicio = time.monotonic()
            while video.read1(65536) and time.monotonic() - inicio < 5:
                pass
            comprobar(time.monotonic() - inicio < 3, "el vídeo se corta")
            time.sleep(0.5)
            comprobar(not esp.camara, "punto rojo apagado")
            comprobar(not [f for f in ficheros(tmp) if f != sock],
                      "no ha escrito ningún archivo temporal")
        finally:
            cerebro.kill()
            cerebro.wait()
            esp.cerrar()
        nuevos = {f for f in ficheros(PI) - antes if "__pycache__" not in f}
        comprobar(not nuevos, "ni ninguno en la carpeta del programa")


reglas()
entera()
print(f"Cámara: {fallos} fallos")
sys.exit(1 if fallos else 0)
