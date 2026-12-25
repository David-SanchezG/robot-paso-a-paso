"""Ejecuta `cerebro` contra la ESP32 simulada."""
import json
import os
import signal
import subprocess
import sys
import tempfile
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
PI = os.path.dirname(AQUI)
sys.path[:0] = [PI, AQUI]
from esp32_simulada import EspSimulada  # noqa: E402

fallos = 0


def comprobar(bien, que):
    global fallos
    print("  OK " if bien else "  MAL", que)
    fallos += not bien


def orden(sock, mensaje):
    r = subprocess.run(
        [sys.executable, "-m", "cerebro.orden", "--socket", sock,
         json.dumps(mensaje)],
        cwd=PI, capture_output=True, text=True, timeout=10)
    return json.loads(r.stdout)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        sock = os.path.join(tmp, "ordenes.sock")
        temp = os.path.join(tmp, "temp")
        with open(temp, "w") as f:
            f.write("48250\n")
        # Un vcgencmd y un "poweroff" de mentira
        vcgencmd = os.path.join(tmp, "vcgencmd")
        with open(vcgencmd, "w") as f:
            f.write("#!/bin/sh\necho throttled=0x50000\n")
        os.chmod(vcgencmd, 0o755)
        marca = os.path.join(tmp, "apagado")
        esp = EspSimulada()
        cerebro = subprocess.Popen(
            [sys.executable, "-m", "cerebro", "--puerto", esp.puerto,
             "--socket", sock, "--web", "0"], cwd=PI,
            env=dict(os.environ, CEREBRO_TEMP=temp,
                     CEREBRO_CAMARA="falsa", CEREBRO_OJOS="falsos",
                     CEREBRO_VCGENCMD=vcgencmd,
                     CEREBRO_APAGAR=f"touch {marca}"))
        try:
            time.sleep(2)
            huecos = [b - a for a, b in zip(esp.latidos, esp.latidos[1:])]
            comprobar(len(huecos) >= 6 and max(huecos) < 0.3
                      and 0.18 < sum(huecos) / len(huecos) < 0.23,
                      "latido cada 200 ms")
            t = orden(sock, {"o": "estado"})
            comprobar(t and t["bat"] == 7.4, "telemetría recibida")
            comprobar(esp.latido.get("thr") == 0x50000,
                      "get_throttled viaja en el latido")
            comprobar(not os.path.exists(marca) and not esp.confirmado,
                      "sin petición no se apaga")
            esp.basura = b"\x00\xa5\x5a\x54\x05\x00abc"
            time.sleep(0.5)
            esp.info = 1                       # botón mantenido
            time.sleep(0.5)
            comprobar(any(o["o"] == "texto" and o["s"] == "Pi 48.2 C 0x50000"
                          for o in esp.ordenes),
                      "temperatura en la pantalla, tras una trama rota")
            comprobar(not orden(sock, {"o": "volar"})["ok"],
                      "orden fuera de la lista: rechazada")
            comprobar(orden(sock, {"o": "avanzar", "cm": 100})["ok"],
                      "avanzar aceptado")
            time.sleep(1.5)
            comprobar(esp.moviendo, "sigue andando mientras hay latido")
            esp.apagar = True
            time.sleep(0.5)
            comprobar(os.path.exists(marca) and esp.confirmado,
                      "apaga al pedírselo y lo confirma")
            corte = time.monotonic()
            cerebro.send_signal(signal.SIGTERM)    # como systemctl stop
            cerebro.wait(timeout=5)
            time.sleep(1)
            tarda = (esp.parada_en or 1e9) - corte
            comprobar(not esp.moviendo and 0.2 < tarda <= 0.55,
                      f"parada {tarda * 1000:.0f} ms después de parar")
            comprobar(not any(o["o"] == "parar" for o in esp.ordenes),
                      "se para sola, sin orden de parar")
        finally:
            cerebro.kill()
            esp.cerrar()
    print(f"Enlace: {fallos} fallos")
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
