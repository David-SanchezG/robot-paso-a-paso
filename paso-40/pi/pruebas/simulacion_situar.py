"""¿Sabe dónde está si lo dejan en cualquier sitio de la casa?"""
import math
import os
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(AQUI), AQUI]
import numpy as np  # noqa: E402
from cerebro.mapa import Mapa, envolver  # noqa: E402
from mundo import INICIO, Mundo, holgura, mapa_de_la_casa  # noqa: E402

azar = np.random.default_rng(5)
mapa = mapa_de_la_casa()
bien = mal = duda = 0
tiempos = []
while bien + mal + duda < 40:
    p = azar.uniform((0.2, 0.2), (5.8, 3.8))
    if holgura(p) < 0.15:
        continue
    mundo = Mundo(int(azar.integers(1000)))
    mundo.pose = np.array([p[0], p[1], azar.uniform(-math.pi, math.pi)])
    mundo.antes = mundo.pose.copy()
    t = time.perf_counter()
    si = mapa.situar(mundo.vuelta())
    tiempos.append(time.perf_counter() - t)
    if not si:
        duda += 1
    elif (np.linalg.norm(mapa.pose[:2] - (p - INICIO)) < 0.15
          and abs(envolver(mapa.pose[2] - mundo.pose[2])) < 0.15):
        bien += 1
    else:
        mal += 1
print(f"Situarse, 40 sitios: {bien} bien, {duda} sin decidir, {mal} mal; "
      f"{np.mean(tiempos):.2f} s de media en este ordenador")
sys.exit(1 if mal > 1 or bien < 30 else 0)
