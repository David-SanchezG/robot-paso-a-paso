"""El programa entero: encender y apagar "decide solo" desde la página."""
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__))
PI = os.path.dirname(AQUI)
sys.path[:0] = [PI, AQUI]
from esp32_simulada import EspSimulada  # noqa: E402
from mundo import mapa_de_la_casa  # noqa: E402
from radar_falso import RadarFalso  # noqa: E402

fallos = 0


def comprobar(bien, que):
    global fallos
    print("  OK " if bien else "  MAL", que)
    fallos += not bien


with tempfile.TemporaryDirectory() as tmp:
    sock, mapa = os.path.join(tmp, "s"), os.path.join(tmp, "casa.npz")
    mapa_de_la_casa().guardar(mapa)
    esp, lidar = EspSimulada(), RadarFalso()
    p = subprocess.Popen(
        [sys.executable, "-m", "cerebro", "--puerto", esp.puerto, "--socket",
         sock, "--web", "0"], cwd=PI, stdout=subprocess.PIPE, text=True,
        env=dict(os.environ, CEREBRO_RADAR=lidar.puerto, CEREBRO_MAPA=mapa,
                 CEREBRO_CAMARA="falsa", CEREBRO_OJOS="falsos",
                 CEREBRO_OLLAMA="http://127.0.0.1:1",
                 CEREBRO_VCGENCMD="false", CEREBRO_APAGAR="true"))
    try:
        web = None
        while web is None:
            linea = p.stdout.readline()
            if "puerto " in linea and "Página" in linea:
                web = f"http://127.0.0.1:{linea.split()[-1]}"

        def pedir(ruta):
            return urllib.request.urlopen(web + ruta, timeout=5).read()

        def estado():
            return json.loads(pedir("/solo/estado?c=4821"))

        time.sleep(1.5)
        comprobar(b"registro" in pedir("/solo"), "la página del registro")
        comprobar(not estado()["activo"] and not esp.ordenes,
                  "apagado de fábrica: no manda nada")
        pedir("/solo/poner?c=4821&v=si")
        time.sleep(8)
        d = estado()
        comprobar(esp.solo and d["activo"], "se enciende desde el móvil")
        comprobar(len(d["registro"]) >= 2 and all(
            f["motivo"] for f in d["registro"]),
            "cada decisión, con su motivo: " + ", ".join(
                f"{f['accion']} ({f['quien']})" for f in d["registro"][-3:]))
        comprobar(lidar.escaneando, "radar encendido")
        esp.solo = False                  # el botón, en la placa
        time.sleep(1)
        antes = len([o for o in esp.ordenes if o["o"] != "volumen"])
        time.sleep(6)
        despues = [o for o in esp.ordenes if o["o"] != "volumen"]
        comprobar(not estado()["activo"] and len(despues) == antes
                  and not lidar.escaneando,
                  "apagado en la placa: no vuelve a pedir nada")
    finally:
        p.kill()
        esp.cerrar()
        lidar.cerrar()
print(f"Solo: {fallos} fallos")
sys.exit(1 if fallos else 0)
