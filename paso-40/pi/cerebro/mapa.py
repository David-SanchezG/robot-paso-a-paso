"""Mapa de ocupación y posición del robot. Solo numpy.

Cada casilla mide 5 cm y guarda una probabilidad en "log-odds": más de cero,
ocupada; menos, libre; cero, sin ver. La posición sale de las ruedas y el
giroscopio, y se corrige casando cada barrido del radar con el mapa.
Ejes: x hacia delante al empezar, y a la izquierda, ángulo antihorario.
"""
import math
import os

import numpy as np

from .radar import (MAXIMO_M, MINIMO_MM, RADAR_GIRO_GRADOS, RADAR_X_MM,
                    RADAR_Y_MM, franjas)

CASILLA = 0.05
N = 240                      # 240 casillas = 12 m de lado
L_LIBRE, L_OCUPADA, L_TOPE = -0.35, 0.9, 4.0
OCUPADA, LIBRE = 0.6, -0.3   # umbrales para decidir
PUNTOS_CASAR = 220
MINIMO_APOYO = 0.25          # menos, no se corrige


def envolver(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


def barrido(vuelta, dist=0.0, giro=0.0):
    """De una vuelta del radar [(grados, mm)] a puntos en el robot.

    dist y giro: lo que se ha movido durante la vuelta (m, rad). Cada punto
    se midió en un momento distinto y aquí se endereza.
    Devuelve (puntos Nx2, origen del rayo de cada punto Nx2), en metros."""
    vacio = np.zeros((0, 2))
    if not vuelta:
        return vacio, vacio
    v = np.asarray(vuelta, dtype=float)
    fraccion = np.arange(len(v)) / len(v)
    a = -np.radians(v[:, 0]) + math.radians(RADAR_GIRO_GRADOS)
    a = (a + math.pi) % (2 * math.pi) - math.pi
    r = v[:, 1] / 1000.0
    vale = (r > 0.05) & (r <= MAXIMO_M)
    for centro, medio in franjas():       # columnas y cables
        vale &= np.abs((a - centro + math.pi) % (2 * math.pi) - math.pi) > medio
    ox, oy = RADAR_X_MM / 1000, RADAR_Y_MM / 1000
    px, py = ox + r * np.cos(a), oy + r * np.sin(a)
    vale &= np.hypot(px, py) > MINIMO_MM / 1000
    falta = fraccion[vale] - 1.0          # de -1 (primero) a 0 (último)
    c, s = np.cos(falta * giro), np.sin(falta * giro)
    px, py = px[vale], py[vale]
    puntos = np.stack([c * px - s * py + falta * dist, s * px + c * py], 1)
    origen = np.stack([c * ox - s * oy + falta * dist, s * ox + c * oy], 1)
    return puntos, origen


def al_mapa(pose, p):
    c, s = math.cos(pose[2]), math.sin(pose[2])
    return np.stack([pose[0] + c * p[:, 0] - s * p[:, 1],
                     pose[1] + s * p[:, 0] + c * p[:, 1]], 1)


def casilla(x, y):
    return int(math.floor(x / CASILLA)) + N // 2, \
        int(math.floor(y / CASILLA)) + N // 2


def centro(ix, iy):
    return (ix - N // 2 + 0.5) * CASILLA, (iy - N // 2 + 0.5) * CASILLA


class Mapa:
    def __init__(self, corregir=True):
        self.L = np.zeros((N, N), np.float32)       # [fila y, columna x]
        self.pose = np.zeros(3)
        self.corregir = corregir
        self.barridos = 0
        self.apoyo = 0.0             # cuánto casa el último barrido (0 a 1)
        self.base = None             # pose del robot puesto en la base
        self.fijo = False            # solo situarse, sin cambiar el mapa

    # ---- odometría ----
    def mover(self, dist, giro):
        a = self.pose[2] + giro / 2
        self.pose[0] += dist * math.cos(a)
        self.pose[1] += dist * math.sin(a)
        self.pose[2] = envolver(self.pose[2] + giro)

    # ---- casar ----
    def campo(self):
        """Paredes del mapa algo emborronadas, para que el ajuste resbale
        hacia ellas."""
        f = np.clip(self.L / 1.8, 0, 1)
        b = f.copy()
        for eje in (0, 1):
            b = np.maximum(b, 0.6 * np.maximum(np.roll(b, 1, eje),
                                               np.roll(b, -1, eje)))
        b = (2 * b + np.roll(b, 1, 0) + np.roll(b, -1, 0)
             + np.roll(b, 1, 1) + np.roll(b, -1, 1)) / 6
        return b

    @staticmethod
    def mirar(campo, x, y):
        """Valor del campo entre casillas (bilineal)."""
        gx = x / CASILLA + N // 2 - 0.5
        gy = y / CASILLA + N // 2 - 0.5
        ix = np.clip(np.floor(gx).astype(np.int32), 0, N - 2)
        iy = np.clip(np.floor(gy).astype(np.int32), 0, N - 2)
        fx, fy = np.clip(gx - ix, 0, 1), np.clip(gy - iy, 0, 1)
        return ((campo[iy, ix] * (1 - fx) + campo[iy, ix + 1] * fx) * (1 - fy)
                + (campo[iy + 1, ix] * (1 - fx)
                   + campo[iy + 1, ix + 1] * fx) * fy)

    def _buscar(self, campo, p, base, paso_xy, n_xy, paso_a, n_a, previa):
        d = np.arange(-n_xy, n_xy + 1) * paso_xy
        angulos = base[2] + np.arange(-n_a, n_a + 1) * paso_a
        c, s = np.cos(angulos)[:, None], np.sin(angulos)[:, None]
        rx = c * p[:, 0] - s * p[:, 1]                  # (ángulos, puntos)
        ry = s * p[:, 0] + c * p[:, 1]
        X = base[0] + d[None, :, None] + rx[:, None, :]   # (a, dx, puntos)
        Y = base[1] + d[None, :, None] + ry[:, None, :]   # (a, dy, puntos)
        puntuacion = self.mirar(campo, X[:, None, :, :],
                                Y[:, :, None, :]).mean(axis=3)   # (a, y, x)
        # Ante la duda, donde dice la odometría
        dx = base[0] + d - previa[0]
        dy = base[1] + d - previa[1]
        da = angulos - previa[2]
        castigo = (0.8 * (dx[None, None, :] ** 2 + dy[None, :, None] ** 2)
                   + 0.5 * da[:, None, None] ** 2)
        total = puntuacion - castigo
        ia, iy, ix = np.unravel_index(np.argmax(total), total.shape)
        return (np.array([base[0] + d[ix], base[1] + d[iy], angulos[ia]]),
                float(puntuacion[ia, iy, ix]))

    def casar(self, puntos):
        """Busca cerca de la odometría la pose que mejor encaja."""
        if self.barridos < 3 or len(puntos) < 40:
            return
        p = puntos[::max(1, len(puntos) // PUNTOS_CASAR)]
        campo = self.campo()
        previa = self.pose.copy()
        pose, _ = self._buscar(campo, p, previa, 0.05, 3,
                               math.radians(1.5), 4, previa)
        pose, self.apoyo = self._buscar(campo, p, pose, 0.0125, 3,
                                        math.radians(0.35), 3, previa)
        if self.apoyo >= MINIMO_APOYO:
            pose[2] = envolver(pose[2])
            self.pose = pose

    # ---- situarse desde cero ----
    def situar(self, vuelta):
        """Busca en todo el mapa dónde encaja este barrido (lo han movido o
        acaba de encenderse). False si no está claro."""
        puntos, _ = barrido(vuelta)
        if len(puntos) < 80:
            return False
        p = puntos[::max(1, len(puntos) // 90)]
        campo = self.campo()
        iy, ix = np.nonzero(self.libres())
        rejilla = (ix % 3 == 0) & (iy % 3 == 0)
        x, y = centro(ix[rejilla], iy[rejilla])
        if not len(x):
            return False
        angulos = np.radians(np.arange(-180, 180, 4))
        notas = np.empty((len(angulos), len(x)), np.float32)
        for k, a in enumerate(angulos):
            c, s = math.cos(a), math.sin(a)
            rx = c * p[:, 0] - s * p[:, 1]
            ry = s * p[:, 0] + c * p[:, 1]
            notas[k] = self.mirar(campo, x[:, None] + rx,
                                  y[:, None] + ry).mean(1)
        # Afinar los mejores candidatos que sean distintos entre sí
        finos = []
        for plano in np.argsort(notas, axis=None)[::-1]:
            k, j = np.unravel_index(plano, notas.shape)
            pose = np.array([x[j], y[j], angulos[k]])
            if any(self._parecidas(pose, q) for _, q in finos):
                continue
            a, _ = self._buscar(campo, p, pose, 0.035, 3,
                                math.radians(1.0), 3, pose)
            a, n = self._buscar(campo, p, a, 0.01, 3,
                                math.radians(0.35), 3, a)
            finos.append((n, a))
            if len(finos) >= 8:
                break
        finos.sort(key=lambda f: -f[0])
        nota, mejor = finos[0]
        otras = [n for n, q in finos[1:] if not self._parecidas(mejor, q)]
        # Dos sitios casi iguales: mejor no adivinar
        if nota < 0.45 or (otras and max(otras) > 0.92 * nota):
            return False
        mejor[2] = envolver(mejor[2])
        self.pose, self.apoyo = mejor, nota
        return True

    @staticmethod
    def _parecidas(a, b):
        return (math.hypot(a[0] - b[0], a[1] - b[1]) < 0.4
                and abs(envolver(a[2] - b[2])) < 0.4)

    # ---- apuntar ----
    def apuntar(self, puntos, origenes):
        """Libre a lo largo de cada rayo; ocupada donde acaba."""
        if not len(puntos):
            return
        fin, ini = al_mapa(self.pose, puntos), al_mapa(self.pose, origenes)
        v = fin - ini
        largo = np.hypot(v[:, 0], v[:, 1])
        paso = CASILLA / 2
        cuantos = np.maximum(((largo - CASILLA) / paso).astype(int), 0)
        rayo = np.repeat(np.arange(len(fin)), cuantos)
        k = np.arange(cuantos.sum()) - np.repeat(np.cumsum(cuantos) - cuantos,
                                                 cuantos)
        pts = ini[rayo] + v[rayo] * (k * paso / largo[rayo])[:, None]
        libre, ocupada = np.zeros((N, N), bool), np.zeros((N, N), bool)
        for destino, q in ((libre, pts), (ocupada, fin)):
            i = np.floor(q / CASILLA).astype(int) + N // 2
            i = i[((i >= 0) & (i < N)).all(1)]
            destino[i[:, 1], i[:, 0]] = True
        self.L[libre & ~ocupada] += L_LIBRE
        self.L[ocupada] += L_OCUPADA
        np.clip(self.L, -L_TOPE, L_TOPE, out=self.L)

    def procesar(self, vuelta, dist=0.0, giro=0.0):
        """Un barrido: enderezar, casar y apuntar."""
        puntos, origenes = barrido(vuelta, dist, giro)
        if self.corregir:
            self.casar(puntos)
        if not self.fijo:
            self.apuntar(puntos, origenes)
        self.barridos += 1
        return puntos

    # ---- consultar ----
    def ocupadas(self):
        return self.L > OCUPADA

    def libres(self):
        return self.L < LIBRE

    def dibujo(self):
        """Un byte por casilla: 0 sin ver, 1 libre, 2 ocupada."""
        d = np.zeros((N, N), np.uint8)
        d[self.libres()] = 1
        d[self.ocupadas()] = 2
        return d.tobytes()

    # ---- guardar ----
    def guardar(self, ruta):
        os.makedirs(os.path.dirname(os.path.abspath(ruta)), exist_ok=True)
        temporal = ruta + ".nuevo"
        with open(temporal, "wb") as f:
            base = np.full(3, np.nan) if self.base is None else self.base
            np.savez_compressed(f, L=self.L, casilla=CASILLA, base=base)
        os.replace(temporal, ruta)

    def cargar(self, ruta):
        """El robot tiene que estar donde empezó el mapa, mirando igual."""
        with np.load(ruta) as d:
            if d["L"].shape != (N, N) or float(d["casilla"]) != CASILLA:
                raise ValueError("ese mapa es de otro tamaño")
            self.L = d["L"].astype(np.float32)
            base = d["base"] if "base" in d else None
        self.base = None if base is None or np.isnan(base).any() else base
        self.pose = np.zeros(3)
        self.barridos = 3
