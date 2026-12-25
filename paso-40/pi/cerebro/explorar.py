"""Hacer el mapa y explorar (paso 39). La Pi pide; la ESP32 decide.

El radar solo se enciende con el robot quieto, porque su arranque pide un
pico de corriente al USB de la Pi.
"""
import math
import os
import queue
import time

import numpy as np

from . import ruta
from .mapa import Mapa, al_mapa, casilla, envolver
from .radar import HiloRadar

MAPA = os.path.join(os.path.dirname(__file__), "..", "mapas", "casa.npz")
QUIETO_S = 2.0               # antes de encender el radar
PROCESAR_S = 0.4             # dos o tres barridos por segundo
MANDAR_S = 0.2
RUTA_S = 1.5
VIEJO_S = 1.0                # sin barridos, quieto
ATASCO_S = 8.0
ARRANQUE_S = 3.0             # lo que tarda el motor en coger velocidad
PLAZO_S = 3.0                # para que la ESP32 acepte explorar


class Cartografo:
    def __init__(self, cerebro, ruta_mapa=None, crear_radar=HiloRadar):
        self.cerebro = cerebro
        self.ruta_mapa = ruta_mapa or os.environ.get("CEREBRO_MAPA", MAPA)
        self.crear_radar = crear_radar
        self.mapa = Mapa()
        self.pedidos = queue.Queue()     # desde la página, otro hilo
        self.radar = None
        self.quiere_radar = False
        self.quieto_desde = None
        self.encendido_en = -1e9
        self.reintento = 0.0
        self.fase = None                 # None, "pidiendo" o "andando"
        self.mensaje = "Radar apagado"
        self.camino = []
        self.meta = None
        self.vetadas = []
        self.puntos = np.zeros((0, 2))   # el último barrido, en el mapa
        self.visto = 0.0                 # momento del último barrido usado
        self.procesado = self.mandado = self.planeado = 0.0
        self.odo = None                  # última lectura de ruedas y rumbo
        self.dist = self.giro = 0.0      # movido desde el último barrido
        self.velocidad = (0.0, 0.0)      # (m/s, rad/s) recientes
        self.perdido = False
        self.destino = None              # (x, y, rumbo o None); si no, explorar
        self.llegado = False
        self.avance = None               # (momento, x, y, th)

    # ---- entradas ----
    def pedir(self, que):
        if que in ("radar", "explorar", "parar", "guardar", "cargar", "nuevo"):
            self.pedidos.put(que)

    def telemetria(self, t, ahora=None):
        ahora = time.monotonic() if ahora is None else ahora
        if "odo" not in t:
            return
        nuevo = (ahora, t["odo"][0], t["odo"][1], t["rumbo"])
        antes, self.odo = self.odo, nuevo
        if antes is None:
            return
        d = ((nuevo[1] - antes[1]) + (nuevo[2] - antes[2])) / 2000.0
        g = -math.radians(nuevo[3] - antes[3])       # rumbo: horario
        if abs(d) > 0.3:                             # la placa ha reiniciado
            return
        # Sin suelo y quieto: lo tienen en la mano
        suelo = t.get("suelo", {})
        if t.get("base") and self.mapa.barridos:
            if self.perdido and self.mapa.base is not None:
                self.mapa.pose = self.mapa.base.copy()     # sé dónde está
                self.perdido = False
            elif not self.perdido and not self.mapa.fijo:
                self.mapa.base = self.mapa.pose.copy()
        if t.get("mov") == "quieto" and suelo.get("ok") and suelo.get("falta"):
            if not self.perdido and self.mapa.barridos:
                self.perdido = True
                self.parar("me han levantado: la posición ya no vale")
            return
        if self.radar:
            self.dist += d
            self.giro += g
            self.mapa.mover(d, g)
        dt = max(ahora - antes[0], 0.02)
        self.velocidad = (d / dt, g / dt)

    # ---- lo que usa "decide solo" (paso 40) ----
    def fijar(self, si):
        """Con `si`, carga el mapa guardado y ya no lo cambia."""
        if si:
            if not self.mapa.barridos:
                self.cumplir("cargar")
                self.perdido = self.mapa.barridos > 0    # ¿dónde estoy?
            self.mapa.fijo = True
        else:
            self.parar()
            self.mapa.fijo = False

    def encender(self):
        self.quiere_radar = True

    def perder(self):
        if self.mapa.barridos:
            self.perdido = True
            self.parar("me han cogido")

    def localizado(self):
        return (self.mapa.barridos and not self.perdido
                and self.radar is not None)

    # ---- radar ----
    def puede_encender(self):
        c = self.cerebro
        t = c.telemetria or {}
        return (t.get("mov") == "quieto" and not c.hablando
                and not c.pensador.ocupado and not c.apagando)

    def arrancando(self, ahora):
        """Mientras arranca el motor, la Pi no reconoce nada: menos consumo."""
        return ((self.quiere_radar and not self.radar
                 and self.quieto_desde is not None)
                or ahora - self.encendido_en < ARRANQUE_S)

    def apagar_radar(self):
        if self.radar:
            self.radar.cerrar()
        if self.radar and self.mapa.barridos:
            self.perdido = True      # apagado no se entera si lo mueven
        self.radar, self.quiere_radar = None, False
        self.quieto_desde = None

    def parar(self, motivo="parado"):
        if self.fase:
            self.cerebro.mandar({"o": "explorar", "v": False})
        self.fase, self.camino, self.meta = None, [], None
        self.mensaje = motivo

    def ir(self, x, y, rumbo=None):
        """Ir a un punto del mapa conocido. True si se pone a ello."""
        if self.perdido or not self.radar or not self.mapa.barridos:
            return False
        if not self.fase:
            self.cerebro.mandar({"o": "explorar", "v": True})
            self.fase, self.pidiendo_desde = "pidiendo", None
        self.destino, self.llegado = (x, y, rumbo), False
        self.camino, self.vetadas, self.planeado = [], [], 0.0
        self.mensaje = "Yendo a un sitio"
        return True

    def explorar(self):
        self.destino = None
        if self.mapa.fijo:
            self.mensaje = "Decidiendo solo no salgo del mapa"
            return
        self._explorar()

    def _explorar(self):
        if self.perdido:
            self.mensaje = "He perdido la posición: mapa nuevo o cargar"
        elif not self.radar or not self.mapa.barridos:
            self.mensaje = "Primero enciende el radar"
        elif not self.fase:
            self.cerebro.mandar({"o": "explorar", "v": True})
            self.fase, self.pidiendo_desde = "pidiendo", None
            self.vetadas, self.mensaje = [], "Pidiendo permiso a la placa"

    def cumplir(self, que):
        if que == "radar":
            self.quiere_radar = True
            self.mensaje = "Espero a estar quieto"
        elif que == "explorar":
            self.explorar()
        elif que == "parar":
            self.parar()
        elif que == "guardar":
            if self.mapa.barridos and not self.perdido:
                self.mapa.guardar(self.ruta_mapa)
                self.mensaje = "Mapa guardado en la Pi"
        elif que in ("cargar", "nuevo"):
            self.parar()
            try:
                mapa = Mapa()
                if que == "cargar":
                    mapa.cargar(self.ruta_mapa)
                    mapa.fijo = self.mapa.fijo
                self.mapa, self.perdido = mapa, False
                self.dist = self.giro = 0.0
                self.mensaje = ("Mapa cargado: ponme donde empecé"
                                if que == "cargar" else "Mapa nuevo")
            except (OSError, ValueError, KeyError) as e:
                self.mensaje = f"No puedo cargar el mapa: {e}"

    # ---- en cada vuelta del programa ----
    def atender(self, ahora=None):
        ahora = time.monotonic() if ahora is None else ahora
        while not self.pedidos.empty():
            self.cumplir(self.pedidos.get())
        if self.quiere_radar and not self.radar and ahora >= self.reintento:
            if not self.puede_encender():
                self.quieto_desde = None
            elif self.quieto_desde is None:
                self.quieto_desde = ahora
            elif ahora - self.quieto_desde >= QUIETO_S:
                self.radar = self.crear_radar(os.environ.get("CEREBRO_RADAR"))
                self.encendido_en = ahora
                self.mensaje = "Radar encendido"
        if not self.radar:
            return
        if self.radar.fallo:
            motivo = self.radar.fallo
            self.reintento = ahora + 30
            self.apagar_radar()
            self.parar(f"Radar: {motivo}")
            return
        self.barrer(ahora)
        if self.fase:
            self.andar(ahora)

    def barrer(self, ahora):
        ultima = self.radar.ultima
        if (ultima is None or ultima[0] <= self.visto
                or ahora - self.procesado < PROCESAR_S):
            return
        if self.perdido:
            self.recolocar(ahora, ultima)
            return
        self.visto, vuelta = ultima
        self.procesado = ahora
        # Lo movido durante la vuelta (dura una décima) para enderezarla
        v, w = self.velocidad
        self.dist = self.giro = 0.0
        puntos = self.mapa.procesar(vuelta, v * 0.1, w * 0.1)
        self.puntos = al_mapa(self.mapa.pose, puntos)

    def recolocar(self, ahora, ultima):
        """Quieto y en el suelo, busca dónde está en el mapa."""
        t = self.cerebro.telemetria or {}
        suelo = t.get("suelo", {})
        if (not self.mapa.fijo or t.get("mov") != "quieto"
                or suelo.get("falta") or ahora - self.procesado < 5.0):
            return
        self.visto, vuelta = ultima
        self.procesado = ahora
        if self.mapa.situar(vuelta):
            self.perdido = False
            self.dist = self.giro = 0.0
            self.mensaje = "Ya sé dónde estoy"

    def _yendo(self, pose, ahora):
        """El camino al destino, o el final: girar hasta mirar donde toca."""
        x, y, rumbo = self.destino
        if math.hypot(x - pose[0], y - pose[1]) < 0.10:
            error = 0 if rumbo is None else envolver(rumbo - pose[2])
            if abs(error) < 0.12:
                self.llegado = True
                self.parar("He llegado")
            else:
                self.marcha(0, -25 if error > 0 else 25)
            return
        if ahora - self.planeado >= RUTA_S or not self.camino:
            self.planeado = ahora
            libre = ruta.pasables(self.mapa, pose, self.puntos)
            self.camino = ruta.a_estrella(libre, casilla(*pose[:2]),
                                          casilla(x, y), llega=1.5)
            if not self.camino:
                self.parar("No encuentro camino")
                return
        self.seguir_camino(pose)

    def seguir_camino(self, pose):
        v, w = ruta.conducir(pose, self.camino)
        # lo que ve ahora y lo apuntado (cubre lo que tapan las columnas)
        if v and ruta.estorba(pose, ruta.cerca(self.mapa, pose, self.puntos)):
            v = 0                            # algo pegado delante
            w = w or 25
        self.marcha(v, w)

    def andar(self, ahora):
        c = self.cerebro
        acepta = (c.telemetria or {}).get("guia") is True
        if self.fase == "pidiendo":
            if self.pidiendo_desde is None:
                self.pidiendo_desde = ahora
            if acepta:
                self.fase = "andando"
                self.planeado = 0.0
                self.avance = (ahora, *self.mapa.pose)
                self.mensaje = "Explorando"
            elif ahora - self.pidiendo_desde > PLAZO_S:
                self.fase, self.mensaje = None, "La placa dice que no"
            return
        if not acepta:
            self.fase, self.camino = None, []
            self.mensaje = "Parado en el robot"
            return
        if ahora - self.mandado < MANDAR_S:
            return
        self.mandado = ahora
        if ahora - self.visto > VIEJO_S:
            self.marcha(0, 0)
            return
        pose = self.mapa.pose
        t0, x, y, th = self.avance
        if (math.hypot(pose[0] - x, pose[1] - y) > 0.08
                or abs(envolver(pose[2] - th)) > 0.5):
            self.avance = (ahora, *pose)
        elif ahora - t0 > ATASCO_S:          # la placa no deja pasar
            if self.destino:
                self.parar("No puedo llegar")
                return
            if self.meta:
                self.vetadas.append(self.meta)
            self.avance, self.camino = (ahora, *pose), []
            self.planeado = 0.0
        if self.destino:
            self._yendo(pose, ahora)
            return
        if ahora - self.planeado >= RUTA_S or not self.camino:
            self.planeado = ahora
            self.camino, self.meta = ruta.hacia_lo_desconocido(
                self.mapa, pose, self.puntos, self.vetadas)
            if not self.camino:
                self.parar("No queda nada por ver")
                return
        self.seguir_camino(pose)

    def marcha(self, v, w):
        self.cerebro.mandar({"o": "marcha", "v": v, "w": w, "explora": True})

    def estado(self):
        p = self.mapa.pose
        return {"mensaje": self.mensaje, "radar": self.radar is not None,
                "explorando": self.fase is not None,
                "robot": [*casilla(p[0], p[1]), round(float(p[2]), 2)],
                "camino": [list(c) for c in list(self.camino or [])],
                "apoyo": round(self.mapa.apoyo, 2)}
