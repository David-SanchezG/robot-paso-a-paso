"""Casa de dos habitaciones con ruido, deriva y resbalones.

1) El mismo recorrido, con y sin corrección. 2) Explorar solo, con el
programa de verdad (explorar.py). No sustituye a probarlo en un robot."""
import math
import os
import sys
import tempfile
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(AQUI), AQUI]
import numpy as np  # noqa: E402
from cerebro.explorar import Cartografo  # noqa: E402
from cerebro.mapa import CASILLA, N, Mapa, casilla, envolver  # noqa: E402
from mundo import ANCHO, FONDO, INICIO, Mundo, nota  # noqa: E402

fallos = 0
DT = 0.1
PERIODO = 4                  # se procesa una vuelta de cada cuatro (2,5 Hz)
RECORRIDO = [(2.6, 1.0), (2.6, 1.8), (3.9, 1.8), (5.2, 1.6), (5.4, 0.6),
             (4.7, 0.5), (3.7, 1.7), (3.7, 2.4), (4.0, 3.6), (5.6, 3.6),
             (5.6, 2.1), (3.9, 1.9), (2.6, 1.8), (1.6, 2.6), (1.6, 3.6),
             (1.8, 2.4), (0.6, 2.0), (0.7, 0.8), (1.0, 1.0)]


def comprobar(bien, que):
    global fallos
    print("  OK " if bien else "  MAL", que)
    fallos += not bien


def hacia(pose, p):
    error = envolver(math.atan2(p[1] - pose[1], p[0] - pose[0]) - pose[2])
    w = max(-0.6, min(0.6, 1.5 * error))
    return (0.15 if abs(error) < 0.35 else 0.0), w


def medidas(mapa):
    """Ancho y fondo de la casa medidos en el mapa (m)."""
    occ = mapa.ocupadas()

    def pared(valor, eje, desde, hasta):
        i = 0 if eje == "x" else 1
        c = int(round((valor - INICIO[i]) / CASILLA)) + N // 2
        a, b = (int((v - INICIO[1 - i]) / CASILLA) + N // 2
                for v in (desde, hasta))
        franja = occ[a:b, c - 4:c + 5] if eje == "x" else occ[c - 4:c + 5, a:b].T
        cuenta = franja.sum(0).astype(float)
        if not cuenta.sum():
            return float("nan")
        k = (cuenta * np.arange(9)).sum() / cuenta.sum() - 4
        return (c + k - N // 2 + 0.5) * CASILLA + INICIO[i]

    return (pared(ANCHO, "x", 0.5, 2.5) - pared(0, "x", 0.5, 2.5),
            pared(FONDO, "y", 1.6, 3.0) - pared(0, "y", 0.5, 1.8))


def recorrido(semilla):
    mundo = Mundo(semilla)
    mapas = {"con": Mapa(True), "sin": Mapa(False)}
    errores = {k: [] for k in mapas}
    antes = (0.0, 0.0, 0.0)
    pendientes = list(RECORRIDO)
    tiempos, paso = [], 0
    while pendientes and paso < 8000:
        if math.dist(mundo.pose[:2], pendientes[0]) < 0.1:
            pendientes.pop(0)
            continue
        mundo.andar(*hacia(mundo.pose, pendientes[0]), DT)
        paso += 1
        d = (mundo.odo[0] + mundo.odo[1]) / 2
        g = -math.radians(mundo.rumbo)
        dd, dg, da = d - antes[0], g - antes[1], antes
        antes = (d, g, 0.0)
        vuelta = mundo.vuelta()
        for k, m in mapas.items():
            m.mover(dd, dg)
            if paso % PERIODO == 1:
                t = time.perf_counter()
                m.procesar(vuelta, dd, dg)     # dd: lo movido en la vuelta
                if k == "con":
                    tiempos.append(time.perf_counter() - t)
            verdad = mundo.pose[:2] - INICIO
            errores[k].append((np.linalg.norm(m.pose[:2] - verdad),
                               abs(envolver(m.pose[2] - mundo.pose[2]))))
    return mundo, mapas, errores, tiempos


print("1) Mismo recorrido: ruido ±30 mm, deriva 5 % y resbalones")
resumen = {"con": [], "sin": []}
for semilla in (1, 2, 3):
    mundo, mapas, errores, tiempos = recorrido(semilla)
    for k, m in mapas.items():
        e = np.array(errores[k])
        n = nota(m, mundo)
        a, f = medidas(m)
        resumen[k].append((e[:, 0].mean(), e[:, 0].max(), n["estricto"],
                           n["holgura"], a - ANCHO, f - FONDO))
        print(f"     semilla {semilla} {k} corrección: error medio "
              f"{100 * e[:, 0].mean():.1f} cm, máximo {100 * e[:, 0].max():.1f},"
              f" rumbo {math.degrees(e[:, 1].max()):.1f}° | casillas "
              f"{n['estricto']:.1f} % ({n['holgura']:.1f} % con 1 de holgura),"
              f" paredes bien {n['paredes']:.0f} % | medidas "
              f"{100 * (a - ANCHO):+.1f} y {100 * (f - FONDO):+.1f} cm")
    print(f"     resbalones: {mundo.cuantos}; {len(tiempos)} barridos, "
          f"{1000 * np.mean(tiempos):.0f} ms de media y "
          f"{1000 * max(tiempos):.0f} máximo en este ordenador")
    comprobar(mundo.holgura > 0.08, "el recorrido de prueba no choca")
con, sin = np.array(resumen["con"]), np.array(resumen["sin"])
comprobar(con[:, 0].max() < 0.05, "error medio menor de 5 cm con corrección")
comprobar(np.abs(con[:, 4:6]).max() < 0.10, "medidas a menos de 10 cm")
comprobar(con[:, 0].mean() < sin[:, 0].mean() / 3, "corregir mejora mucho")


class Cerebro:
    """Lo que Cartografo usa del programa, y detrás la placa de mentira."""

    class pensador:
        ocupado = False

    def __init__(self, mundo):
        self.mundo = mundo
        self.hablando = self.apagando = False
        self.guia, self.v, self.w = False, 0.0, 0.0
        self.telemetria = {}
        self.ultima = None
        self.fallo = None

    def mandar(self, o):
        if o["o"] == "explorar":
            self.guia, self.v, self.w = o["v"], 0.0, 0.0
        elif o["o"] == "marcha" and self.guia and o.get("explora"):
            assert 0 <= o["v"] <= 150 and abs(o["w"]) <= 70
            self.v, self.w = o["v"] / 1000, -math.radians(o["w"])

    def cerrar(self):
        pass


print("2) Explorar solo, con explorar.py")
for semilla in (1, 2, 3):
    mundo = Mundo(semilla)
    c = Cerebro(mundo)
    with tempfile.TemporaryDirectory() as tmp:
        carto = Cartografo(c, os.path.join(tmp, "m.npz"), lambda p: c)
        carto.pedir("radar")
        ahora, errores, pedido = 100.0, [], False
        for paso in range(7000):
            ahora += DT
            if c.guia:
                mundo.andar(c.v, c.w, DT)
            c.telemetria = {
                "mov": "marcha" if c.v or c.w else "quieto", "guia": c.guia,
                "odo": [1000 * mundo.odo[0], 1000 * mundo.odo[1]],
                "rumbo": mundo.rumbo, "suelo": {"ok": True, "falta": 0}}
            carto.telemetria(c.telemetria, ahora)
            if carto.radar:
                c.ultima = (ahora, mundo.vuelta())
            carto.atender(ahora)
            if carto.mapa.barridos >= 5 and not pedido:
                pedido = True
                carto.pedir("explorar")
            if carto.mapa.barridos:
                errores.append(np.linalg.norm(carto.mapa.pose[:2]
                                              - (mundo.pose[:2] - INICIO)))
            if pedido and not carto.fase and carto.pedidos.empty():
                break
        n = nota(carto.mapa, mundo)
        print(f"     semilla {semilla}: {paso * DT:.0f} s, visto "
              f"{n['visto']:.0f} %, casillas {n['holgura']:.1f} % (holgura),"
              f" error máximo {100 * max(errores):.1f} cm, holgura mínima "
              f"{100 * mundo.holgura:.1f} cm; «{carto.mensaje}»")
        comprobar(n["visto"] > 85 and mundo.holgura > 0.08,
                  "ve casi toda la casa sin tocar nada")
        otra = mundo.pose[0] - INICIO[0] > 2.2
        carto.pedir("guardar")
        carto.pedir("cargar")
        carto.atender(ahora)
        comprobar(carto.mapa.libres().sum() > 3000, "guardar y cargar")
print(f"Mapa: {fallos} fallos")
sys.exit(1 if fallos else 0)
