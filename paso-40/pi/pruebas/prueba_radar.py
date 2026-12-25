"""El controlador del radar contra un radar simulado por pty."""
import math
import os
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(AQUI), AQUI]
from cerebro import radar  # noqa: E402
from cerebro.mapa import barrido  # noqa: E402
from radar_falso import RadarFalso, nodo  # noqa: E402

fallos = 0


def comprobar(bien, que):
    global fallos
    print("  OK " if bien else "  MAL", que)
    fallos += not bien


f = RadarFalso()
r = radar.Radar(f.puerto)
info = r.info()
comprobar(info["modelo"] == 0x41 and info["firmware"] == "1.1", "información")
comprobar(r.salud() == (0, 0), "salud")
r.empezar()
vueltas, fin = [], time.monotonic() + 3
while len(vueltas) < 3 and time.monotonic() < fin:
    vueltas += r.leer()
comprobar(len(vueltas) >= 3 and len(vueltas[0]) == 100, "vueltas de 100 puntos")
a, mm = vueltas[0][25]
comprobar(abs(a - 90) < 0.02 and mm == 1025, f"ángulo {a:.2f} y {mm:.0f} mm")
r.cerrar()
time.sleep(0.2)
comprobar(f.ordenes[-1] == 0x25 and not f.escaneando, "al cerrar, manda parar")
f.cerrar()

f = RadarFalso(salud=2, basura=b"\x00\x13\x37\xff\xa5")
r = radar.Radar(f.puerto)
r.empezar()
vueltas, fin = [], time.monotonic() + 3
while len(vueltas) < 2 and time.monotonic() < fin:
    vueltas += r.leer()
comprobar(0x40 in f.ordenes, "con error de salud, lo reinicia")
comprobar(len(vueltas) >= 2 and r.descartados > 0,
          f"se recoloca tras basura ({r.descartados} bytes)")
r.cerrar()
f.cerrar()

h = radar.HiloRadar("/dev/no_existe")
time.sleep(0.3)
comprobar(h.fallo is not None, "sin radar, lo dice")
h.cerrar()
comprobar(radar.paquete(bytes(5)) is None and radar.paquete(
    nodo(12.5, 500)) == (False, 12.5, 500.0, 40), "paquete suelto")

# Las franjas tapadas, vistas desde el radar
for c, m in radar.franjas():
    print(f"     franja en {math.degrees(c):7.1f} ± {math.degrees(m):.1f}°")
vuelta = [(g * 0.5, 2000.0) for g in range(720)]
puntos, _ = barrido(vuelta)
quitados = 720 - len(puntos)
comprobar(0.10 < quitados / 720 < 0.22,
          f"se ignoran {quitados / 2:.0f}° de 360")
# Las columnas de este archivo son las de la carcasa
cad = open(os.path.join(AQUI, "..", "..", "..", "v16", "carcasa.py")).read() \
    if os.path.exists(os.path.join(AQUI, "..", "..", "..", "v16")) else ""
if cad:
    comprobar("for a in (30, 150, 270)" in cad and "64.0*cos" in cad,
              "columnas como en carcasa.py")
    ejes = [(64 * math.sin(math.radians(a)), -64 * math.cos(math.radians(a)))
            for a in (30, 150, 270)]
    comprobar(all(math.dist(a, b) < 0.1
                  for a, b in zip(ejes, radar.COLUMNAS_MM)), "mismas cotas")
print(f"Radar: {fallos} fallos")
sys.exit(1 if fallos else 0)
