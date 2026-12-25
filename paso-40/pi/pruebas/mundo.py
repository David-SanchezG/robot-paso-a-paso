"""Una casa de dos habitaciones de mentira: robot, radar y odometría."""
import math

import numpy as np

from cerebro import radar
from cerebro.mapa import CASILLA, N, Mapa

ANCHO, FONDO = 6.0, 4.0
INICIO = np.array([1.0, 1.0])
ROBOT_M = 0.08


def caja(x, y, a, b):
    return [((x, y), (x + a, y)), ((x + a, y), (x + a, y + b)),
            ((x + a, y + b), (x, y + b)), ((x, y + b), (x, y))]


PAREDES = (caja(0, 0, ANCHO, FONDO)
           + [((3.2, 0), (3.2, 1.3)), ((3.2, 2.3), (3.2, FONDO))]   # puerta
           + caja(0.0, 3.2, 1.2, 0.8) + caja(2.2, 0.0, 0.5, 0.35)   # muebles
           + caja(4.6, 2.7, 0.9, 0.6) + caja(4.0, 0.8, 0.3, 0.3))
S = np.array(PAREDES, float)
A, E = S[:, 0], S[:, 1] - S[:, 0]


def rayos(origen, angulo):
    """Distancia al primer obstáculo desde cada origen en cada dirección."""
    dx, dy = np.cos(angulo)[:, None], np.sin(angulo)[:, None]
    wx = A[:, 0] - origen[:, 0:1]
    wy = A[:, 1] - origen[:, 1:2]
    den = dx * E[:, 1] - dy * E[:, 0]
    den[np.abs(den) < 1e-9] = 1e-9
    t = (wx * E[:, 1] - wy * E[:, 0]) / den
    u = (wx * dy - wy * dx) / den
    t[(t <= 0) | (u < 0) | (u > 1)] = 99.0
    return t.min(1)


def holgura(p):
    """Del centro del robot a la pared más cercana."""
    t = np.clip(((p - A) * E).sum(1) / (E * E).sum(1), 0, 1)
    return float(np.linalg.norm(A + E * t[:, None] - p, axis=1).min())


class Mundo:
    def __init__(self, semilla=1, ruido=0.03, deriva=0.05, resbalones=True):
        self.azar = np.random.default_rng(semilla)
        self.ruido, self.deriva, self.resbalones = ruido, deriva, resbalones
        self.pose = np.array([INICIO[0], INICIO[1], 0.0])
        self.antes = self.pose.copy()     # hace una vuelta del radar
        self.odo = [0.0, 0.0]
        self.rumbo = 0.0
        self.resbala = 0.0
        self.cuantos = 0
        self.holgura = 9.0

    def andar(self, v, w, dt):
        """v en m/s, w en rad/s antihorario. Como la placa: si lo de delante
        está a menos de 10 cm, solo gira."""
        x, y, th = self.pose
        frente = rayos(np.array([[x, y]] * 3),
                       np.array([th - 0.35, th, th + 0.35])).min()
        if frente < ROBOT_M + 0.06:
            v = 0.0
        if self.resbalones and v and self.resbala <= 0 \
                and self.azar.random() < 0.2 * dt:
            self.resbala, self.cuantos = 0.25, self.cuantos + 1
        real = v
        if self.resbala > 0:              # las ruedas cuentan, él no anda
            real, self.resbala = 0.0, self.resbala - dt
        a = th + w * dt / 2
        self.pose = np.array([x + real * math.cos(a) * dt,
                              y + real * math.sin(a) * dt, th + w * dt])
        medido = v * dt * (1 + self.deriva)
        self.odo = [self.odo[0] + medido, self.odo[1] + medido]
        self.rumbo -= math.degrees(w * dt) * (1 + self.deriva)
        self.holgura = min(self.holgura, holgura(self.pose[:2]))

    def vuelta(self, puntos=500):
        """Una vuelta del radar, medida mientras el robot se mueve."""
        grados = np.arange(puntos) * 360.0 / puntos
        a = -np.radians(grados) + math.radians(radar.RADAR_GIRO_GRADOS)
        f = np.arange(puntos)[:, None] / puntos
        poses = self.antes + (self.pose - self.antes) * f
        th = poses[:, 2]
        ox, oy = radar.RADAR_X_MM / 1000, radar.RADAR_Y_MM / 1000
        origen = poses[:, :2] + np.stack(
            [np.cos(th) * ox - np.sin(th) * oy,
             np.sin(th) * ox + np.cos(th) * oy], 1)
        d = rayos(origen, th + a)
        d += self.azar.uniform(-self.ruido, self.ruido, puntos)
        for centro, medio in radar.franjas():       # sus propias columnas
            tapa = np.abs((a - centro + math.pi) % (2 * math.pi)
                          - math.pi) < medio - math.radians(1.5)
            d[tapa] = 0.07
        d[(d > 12) | (d < 0.05)] = 0
        self.antes = self.pose.copy()
        return list(zip(grados, d * 1000))

    def verdad(self):
        """Casillas (en los ejes del mapa): paredes e interior."""
        pared = np.zeros((N, N), bool)
        for a, b in PAREDES:
            n = int(math.dist(a, b) / 0.005) + 1
            p = np.linspace(a, b, n) - INICIO
            # el borde de fuera cae en la casilla de la propia pared
            i = np.floor(p / CASILLA + 1e-6).astype(int) + N // 2
            pared[i[:, 1], i[:, 0]] = True
        ejes = (np.arange(N) - N // 2 + 0.5) * CASILLA
        x, y = np.meshgrid(ejes + INICIO[0], ejes + INICIO[1])
        dentro = (x > -0.05) & (x < ANCHO + 0.05) \
            & (y > -0.05) & (y < FONDO + 0.05)
        return pared, dentro


def nota(mapa, mundo):
    """% de casillas vistas que aciertan: estricto y con una de holgura."""
    pared, dentro = mundo.verdad()
    cerca = pared.copy()
    for eje in (0, 1):
        cerca |= np.roll(cerca, 1, eje) | np.roll(cerca, -1, eje)
    occ, lib = mapa.ocupadas(), mapa.libres()
    vistas = (occ | lib) & dentro
    bien = (occ & pared) | (lib & ~pared)
    holgado = (occ & cerca) | (lib & ~pared)
    fuera = int(((occ | lib) & ~dentro).sum())
    total = max(int(vistas.sum()), 1)
    paredes = max(int((occ & dentro).sum()), 1)
    return {"estricto": 100 * (bien & vistas).sum() / total,
            "holgura": 100 * (holgado & vistas).sum() / total,
            "paredes": 100 * (occ & cerca & dentro).sum() / paredes,
            "visto": 100 * vistas.sum() / dentro.sum(), "fuera": fuera}


def mapa_de_la_casa():
    """El mapa perfecto de esta casa, con la base junto al tabique."""
    m = Mapa()
    pared, dentro = Mundo().verdad()
    m.L[dentro] = -2.0
    m.L[pared] = 2.0
    m.barridos = 10
    m.base = np.array([4.0 - INICIO[0], 1.6 - INICIO[1], 0.0])
    return m
