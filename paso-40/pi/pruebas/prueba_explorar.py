"""El programa entero con la ESP32 y el radar simulados por pty."""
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
from radar_falso import RadarFalso  # noqa: E402

fallos = 0


def comprobar(bien, que):
    global fallos
    print("  OK " if bien else "  MAL", que)
    fallos += not bien


with tempfile.TemporaryDirectory() as tmp:
    sock = os.path.join(tmp, "s")
    mapa = os.path.join(tmp, "mapas", "casa.npz")
    esp, lidar = EspSimulada(), RadarFalso()
    p = subprocess.Popen(
        [sys.executable, "-m", "cerebro", "--puerto", esp.puerto, "--socket",
         sock, "--web", "0"], cwd=PI, stdout=subprocess.PIPE, text=True,
        env=dict(os.environ, CEREBRO_RADAR=lidar.puerto, CEREBRO_MAPA=mapa,
                 CEREBRO_CAMARA="falsa", CEREBRO_OJOS="falsos",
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
            return json.loads(pedir("/mapa/estado?c=4821"))

        time.sleep(1)
        comprobar(b"<canvas" in pedir("/mapa"), "la página del mapa")
        try:
            pedir("/mapa/orden?c=0000&o=radar")
            comprobar(False, "sin el código no entra")
        except urllib.error.HTTPError as e:
            comprobar(e.code == 403, "sin el código no entra")
        comprobar(0x20 not in lidar.ordenes, "el radar empieza apagado")
        esp.moviendo = True
        pedir("/mapa/orden?c=4821&o=radar")
        time.sleep(1.4)
        comprobar(0x20 not in lidar.ordenes, "andando no lo enciende")
        esp.moviendo = False
        time.sleep(4)
        comprobar(lidar.escaneando and estado()["radar"],
                  "quieto, lo enciende")
        casillas = pedir("/mapa/casillas?c=4821")
        comprobar(len(casillas) == 57600 and casillas.count(2) > 20,
                  f"mapa con {casillas.count(2)} casillas ocupadas")
        pedir("/mapa/orden?c=4821&o=explorar")
        time.sleep(2)
        comprobar(esp.guia, "pide explorar y la placa acepta")
        marchas = [o for o in esp.ordenes if o["o"] == "marcha"]
        comprobar(all(o["explora"] and 0 <= o["v"] <= 150 for o in marchas),
                  f"{len(marchas)} marchas, todas marcadas y sin pasarse")
        esp.guia = False                          # una caricia en la placa
        time.sleep(1)
        antes = len(esp.ordenes)
        time.sleep(1)
        comprobar(len(esp.ordenes) == antes and not estado()["explorando"],
                  "si la paran en el robot, la Pi deja de pedir")
        pedir("/mapa/orden?c=4821&o=guardar")
        time.sleep(0.5)
        comprobar(os.path.exists(mapa), "guarda el mapa en la Pi")
    finally:
        p.kill()
        esp.cerrar()
        lidar.cerrar()
print(f"Explorar: {fallos} fallos")
sys.exit(1 if fallos else 0)
