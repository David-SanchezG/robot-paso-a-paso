"""Por dónde ir: inflar paredes, buscar el borde sin ver y A*."""
import heapq
import math

import numpy as np

from .mapa import CASILLA, N, casilla, centro, envolver

RADIO_ROBOT_M = 0.08
MARGEN_M = 0.10
V_MM_S = 150                 # 0,15 m/s
W_MAXIMA = 35                # grados por segundo
CERCA_M = 0.12               # punto del camino ya alcanzado
VECINOS = [(1, 0, 1), (-1, 0, 1), (0, 1, 1), (0, -1, 1), (1, 1, 1.414),
           (1, -1, 1.414), (-1, 1, 1.414), (-1, -1, 1.414)]


def inflar(ocupadas, radio=RADIO_ROBOT_M + MARGEN_M):
    r = int(math.ceil(radio / CASILLA))
    s = ocupadas.copy()
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            if dx * dx + dy * dy <= (radio / CASILLA) ** 2:
                s |= np.roll(np.roll(ocupadas, dy, 0), dx, 1)
    return s


def fronteras(libres, ocupadas):
    """Casillas libres pegadas a algo sin ver."""
    nada = ~libres & ~ocupadas
    junto = (np.roll(nada, 1, 0) | np.roll(nada, -1, 0)
             | np.roll(nada, 1, 1) | np.roll(nada, -1, 1))
    return libres & junto


def a_estrella(pasable, inicio, fin, llega=0.0):
    """Camino de casillas (ix, iy) hasta quedar a `llega` casillas del fin."""
    def falta(c):
        return math.hypot(c[0] - fin[0], c[1] - fin[1])
    abiertos = [(falta(inicio), 0.0, inicio)]
    coste, padre = {inicio: 0.0}, {inicio: None}
    while abiertos:
        _, g, c = heapq.heappop(abiertos)
        if falta(c) <= llega:
            camino = []
            while c is not None:
                camino.append(c)
                c = padre[c]
            return camino[::-1]
        if g > coste[c]:
            continue
        for dx, dy, paso in VECINOS:
            v = (c[0] + dx, c[1] + dy)
            if not (0 < v[0] < N - 1 and 0 < v[1] < N - 1):
                continue
            if not pasable[v[1], v[0]]:
                continue
            nuevo = g + paso
            if nuevo < coste.get(v, 1e18):
                coste[v], padre[v] = nuevo, c
                heapq.heappush(abiertos, (nuevo + falta(v), nuevo, v))
    return None


def pasables(mapa, pose, extra=None):
    """Libre y lejos de paredes. `extra`: obstáculos que se ven ahora."""
    ocupadas = mapa.ocupadas()
    if extra is not None and len(extra):
        i = np.floor(extra / CASILLA).astype(int) + N // 2
        i = i[((i >= 0) & (i < N)).all(1)]
        ocupadas = ocupadas.copy()
        ocupadas[i[:, 1], i[:, 0]] = True
    libre = mapa.libres() & ~inflar(ocupadas)
    # Donde está ahora puede quedar dentro del margen: se le deja salir
    ix, iy = casilla(pose[0], pose[1])
    r = int((RADIO_ROBOT_M + MARGEN_M) / CASILLA) + 1
    zona = (slice(max(0, iy - r), iy + r + 1), slice(max(0, ix - r), ix + r + 1))
    libre[zona] |= mapa.libres()[zona] & ~inflar(ocupadas, 0.10)[zona]
    libre[iy, ix] = True
    return libre


def hacia_lo_desconocido(mapa, pose, extra=None, vetadas=(), intentos=12):
    """Camino al borde sin ver más cercano, o None si no queda ninguno."""
    libre = pasables(mapa, pose, extra)
    f = fronteras(mapa.libres(), mapa.ocupadas())
    # Bordes de menos de tres casillas juntas no merecen el viaje
    juntas = sum(np.roll(np.roll(f, dy, 0), dx, 1).astype(np.uint8)
                 for dy in (-1, 0, 1) for dx in (-1, 0, 1))
    ys, xs = np.nonzero(f & (juntas >= 3))
    inicio = casilla(pose[0], pose[1])
    orden = np.argsort((xs - inicio[0]) ** 2 + (ys - inicio[1]) ** 2)
    probadas = []
    for k in orden:
        meta = (int(xs[k]), int(ys[k]))
        if math.hypot(meta[0] - inicio[0], meta[1] - inicio[1]) < 8:
            continue
        if any(math.hypot(meta[0] - a, meta[1] - b) < 6
               for a, b in probadas + list(vetadas)):
            continue
        camino = a_estrella(libre, inicio, meta, llega=5)
        if camino and len(camino) > 2:
            return camino, meta
        probadas.append(meta)
        if len(probadas) >= intentos:
            break
    return None, None


def cerca(mapa, pose, puntos):
    """Puntos del último barrido más las casillas ocupadas de alrededor."""
    ix, iy = casilla(pose[0], pose[1])
    ys, xs = np.nonzero(mapa.ocupadas()[max(0, iy - 5):iy + 6,
                                        max(0, ix - 5):ix + 6])
    x, y = centro(xs + max(0, ix - 5), ys + max(0, iy - 5))
    apuntadas = np.stack([x, y], 1)
    return np.concatenate([puntos, apuntadas]) if len(puntos) else apuntadas


def estorba(pose, puntos):
    """¿Hay algo que rozaría si siguiera recto? (puntos del radar, en el mapa)"""
    if not len(puntos):
        return False
    c, s = math.cos(pose[2]), math.sin(pose[2])
    d = puntos - pose[:2]
    delante = d[:, 0] * c + d[:, 1] * s
    lado = d[:, 1] * c - d[:, 0] * s
    return bool(((delante > 0) & (delante < 0.15)
                 & (np.abs(lado) < 0.105)).sum() >= 2)


def conducir(pose, camino):
    """(v en mm/s, w en grados/s positivo a la derecha) para seguirlo.
    Quita del camino los puntos ya pasados."""
    while len(camino) > 1:
        x, y = centro(*camino[0])
        if math.hypot(x - pose[0], y - pose[1]) > CERCA_M:
            break
        camino.pop(0)
    x, y = centro(*camino[min(2, len(camino) - 1)])
    error = math.degrees(envolver(math.atan2(y - pose[1], x - pose[0])
                                  - pose[2]))
    w = max(-W_MAXIMA, min(W_MAXIMA, -1.5 * error))
    v = V_MM_S if abs(error) < 20 else 0
    return v, round(w)
