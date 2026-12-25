"""Reconocimiento con un modelo falso: traducción, elección y conducta."""
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__))
PI = os.path.dirname(AQUI)
sys.path[:0] = [PI, AQUI]
from cerebro.narrador import Narrador, frase, sin_tildes  # noqa: E402
from cerebro.ojos import NOMBRES, SinModelo, buscar_modelo, extraer  # noqa: E402
from esp32_simulada import EspSimulada  # noqa: E402

fallos = 0


def comprobar(bien, que):
    global fallos
    print("  OK " if bien else "  MAL", que)
    fallos += not bien


def cosa(nombre):
    return {"nombre": nombre, "confianza": 0.9, "caja": [0.2, 0.2, 0.5, 0.8]}


def traducir():
    comprobar(len(NOMBRES) == 80 and len(set(NOMBRES)) == 80
              and all(len(sin_tildes(n)) <= 20 for n in NOMBRES),
              "80 nombres distintos que caben en la pantalla")
    comprobar((NOMBRES[0], NOMBRES[15], NOMBRES[41], NOMBRES[66])
              == ("persona", "gato", "taza", "teclado"), "en su sitio")
    salida = [[] for _ in range(80)]
    salida[41] = [[0.1, 0.2, 0.5, 0.6, 0.8], [0, 0, 1, 1, 0.3]]
    salida[0] = [[-0.1, 0.0, 1.2, 0.5, 0.9]]
    c = extraer(salida)
    comprobar([x["nombre"] for x in c] == ["persona", "taza"],
              "por confianza, y sin lo dudoso")
    comprobar(c[1]["caja"] == (0.2, 0.1, 0.6, 0.5)
              and c[0]["caja"] == (0.0, 0.0, 0.5, 1.0),
              "caja en x, y, de 0 a 1")


def modelo():
    os.environ.pop("CEREBRO_MODELO", None)
    with tempfile.TemporaryDirectory() as tmp:
        patron = os.path.join(tmp, "*yolov8*h10*.hef")
        try:
            buscar_modelo(patron)
            comprobar(False, "sin modelo, avisa")
        except SinModelo as e:
            comprobar("CEREBRO_MODELO" in str(e), "sin modelo, dice qué hacer")
        for n in ("yolov8n_h10", "yolov8s_pose_h10", "yolov8s_h10",
                  "yolov8s_h8", "yolov8m_seg_h10"):
            open(os.path.join(tmp, n + ".hef"), "w").close()
        comprobar(buscar_modelo(patron).endswith("yolov8s_h10.hef"),
                  "elige el de detección para H10")


def conducta():
    n, dicho = Narrador(), []
    for i in range(100):                      # 10 s viendo una taza
        dicho += [(i / 10, o) for o in n.ver(i / 10, [cosa("taza")])]
    comprobar([o.get("v", o.get("s")) for _, o in dicho]
              == ["sorpresa", "taza", "normal"],
              "sorpresa, nombre y cara normal, una sola vez")
    n = Narrador()
    d = []
    for i in range(30):                       # parpadea: una sí, una no
        d += n.ver(i / 10, [cosa("gato")] if i % 2 else [])
    comprobar(not d, "un parpadeo suelto no cuenta")
    comprobar(frase(["persona", "teléfono", "disco volador"])
              == "persona, telefono", "caben 20 letras")


def entera():
    with tempfile.TemporaryDirectory() as tmp:
        guion = os.path.join(tmp, "guion.json")
        with open(guion, "w") as f:
            json.dump([], f)
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            web = s.getsockname()[1]
        esp = EspSimulada()
        cerebro = subprocess.Popen(
            [sys.executable, "-m", "cerebro", "--puerto", esp.puerto,
             "--socket", os.path.join(tmp, "o.sock"), "--web", str(web)],
            cwd=PI, env=dict(os.environ, CEREBRO_CAMARA="falsa",
                             CEREBRO_OJOS="falsos", CEREBRO_OJOS_GUION=guion))
        try:
            time.sleep(1.5)
            urllib.request.urlopen(
                f"http://127.0.0.1:{web}/cam?c=4821&v=1", timeout=5).read()
            time.sleep(1)
            with open(guion, "w") as f:
                json.dump([cosa("teclado")], f)
            time.sleep(6)
            dicho = [o.get("v", o.get("s")) for o in esp.ordenes]
            comprobar(dicho == ["sorpresa", "teclado", "normal"],
                      f"la ESP32 recibe {dicho}")
            comprobar(len(esp.latidos) > 30, "sin dejar de latir")
        finally:
            cerebro.kill()
            cerebro.wait()
            esp.cerrar()


traducir()
modelo()
conducta()
entera()
print(f"Ojos: {fallos} fallos")
sys.exit(1 if fallos else 0)
