"""Un robot de dos ruedas y una persona, en un plano. Es un modelo
sencillo: sirve para probar el control, no dice cómo irá el robot real.

Supuestos del modelo (no son medidas): cámara a 26 cm de alto con 55 x 41
grados de visión, persona de 1,7 m y 20 cm de radio, sensores a +-15
grados con 27 de apertura y 1,3 m de alcance.
"""
import math
import random

from cerebro.seguir import INCLINA, Seguidor

DT = 0.01
CADA = 10              # pasos entre miradas: 10 por segundo
RETRASO = 15           # la imagen llega 150 ms tarde
ALTO_CAM, ALTO_P, RADIO_P = 0.26, 1.7, 0.2
MEDIO_H, MEDIO_V = math.radians(27.5), math.radians(20.5)
ALTO_A_3M = ALTO_P / 3 / (2 * math.tan(MEDIO_V))     # "calibrado"
SEPARACION_MM, ACELERACION_MM = 124.0, 300.0
MORRO = 0.05           # del centro del robot a los sensores


def angulo(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


def acercar(v, objetivo, cambio):
    return v + max(-cambio, min(cambio, objetivo - v))


class Mundo:
    def __init__(self, persona, semilla=0, fallos=0.15, pared=None,
                 calibre=1.0, corte_placa=True):
        self.persona = persona          # función: t -> (x, y)
        self.azar = random.Random(semilla)
        self.fallos, self.pared = fallos, pared
        self.corte_placa = corte_placa  # la regla de 60 cm de la ESP32
        self.x = self.y = self.rumbo = 0.0     # rumbo: positivo a la izquierda
        self.cabeza = self.vcab = 0.0          # grados
        self.pedida = 0.0
        self.v = self.w = self.vm = self.wm = 0.0
        self.seguidor = Seguidor(0.0, ALTO_A_3M * calibre)
        self.t = 0.0
        self.n = 0                 # pasos dados
        self.historia = []
        self.traza = []   # (t, hueco, hueco_antes_de_mover, v real, error)

    def hueco(self):
        px, py = self.persona(self.t)
        return math.hypot(px - self.x, py - self.y) - RADIO_P - MORRO

    def rumbo_a_persona(self, mira):
        px, py = self.persona(self.t)
        return angulo(math.atan2(py - self.y, px - self.x) - mira)

    def caja(self):
        """La persona en la imagen, o nada."""
        mira = self.rumbo + math.radians(self.cabeza)
        a = self.rumbo_a_persona(mira)             # positivo: izquierda
        if abs(a) > math.radians(80):
            return None
        d = max(0.1, self.hueco() + MORRO)
        medio = math.atan(RADIO_P / d)
        if abs(a) - medio > MEDIO_H:
            return None

        def x(ang):
            return 0.5 - math.tan(ang) / (2 * math.tan(MEDIO_H))

        def y(altura):
            e = math.atan((altura - ALTO_CAM) / d) - math.radians(INCLINA)
            return 0.5 - math.tan(e) / (2 * math.tan(MEDIO_V))

        ruido = self.azar.gauss(0, 0.015)
        k = 1 + self.azar.gauss(0, 0.04)
        y0, y1 = y(ALTO_P), y(0)
        y0, y1 = (y0 + y1) / 2 - (y1 - y0) * k / 2, (y0 + y1) / 2 + (y1 - y0) * k / 2
        c = [x(a + medio) + ruido, y0, x(a - medio) + ruido, y1]
        c = [min(1.0, max(0.0, v)) for v in c]
        return c if c[2] - c[0] > 0.03 else None

    def sensor(self, mira):
        """Milímetros que marca un sensor apuntando hacia 'mira'."""
        lectura, apertura = 2000, math.radians(13.5)
        d = self.hueco()
        a = self.rumbo_a_persona(mira)
        if abs(a) < apertura + math.atan(RADIO_P / (d + MORRO)) and d < 1.3:
            lectura = d * 1000 + self.azar.gauss(0, 10)
        if self.pared:                       # pasillo: paredes en y = +-pared
            for borde in (-apertura, apertura):
                s = math.sin(mira + borde)
                if abs(s) > 0.05:
                    m = (math.copysign(self.pared, s) - self.y) / s
                    if 0 < m < 1.3:
                        lectura = min(lectura, m * 1000)
        return int(max(30, lectura))

    def telemetria(self):
        mira = self.rumbo + math.radians(self.cabeza)
        return {"cabeza": self.cabeza,
                "dist": {"izq": self.sensor(mira + math.radians(15)),
                         "der": self.sensor(mira - math.radians(15)),
                         "bajo": self.sensor(self.rumbo)}}

    def correr(self, segundos):
        """Devuelve False si el seguidor abandona."""
        for _ in range(int(segundos / DT)):
            i, self.n = self.n, self.n + 1
            caja = self.caja() if i % CADA == 0 else None
            if i % CADA == 0:
                if self.azar.random() < self.fallos:
                    caja = None
                self.historia.append((i + RETRASO, caja))
            if self.historia and i >= self.historia[0][0]:
                _, c = self.historia.pop(0)
                t = self.telemetria()
                cosas = [{"nombre": "persona", "caja": c}] if c else []
                orden = self.seguidor.paso(self.t, cosas, t)
                if orden is None:
                    self.v = self.w = 0
                    return False
                self.v, self.w, self.pedida = orden
            v = self.v
            if self.corte_placa and i % 5 == 0:
                d = self.telemetria()["dist"]
                if min(d.values()) < 600:
                    self.v = v = 0
            self.mover(v)
        return True

    def mover(self, v):
        antes = self.hueco()
        # Rampas como las de la ESP32: velocidad de cada rueda
        self.vm = acercar(self.vm, v, ACELERACION_MM * DT)
        w_mm = math.radians(self.w) * SEPARACION_MM / 2
        self.wm = acercar(self.wm, w_mm, ACELERACION_MM * DT)
        self.rumbo -= self.wm / (SEPARACION_MM / 2) * DT
        self.x += self.vm / 1000 * math.cos(self.rumbo) * DT
        self.y += self.vm / 1000 * math.sin(self.rumbo) * DT
        # Cuánto ha cambiado el hueco solo porque se ha movido el robot
        por_robot = self.hueco() - antes
        # Servo: acelera y frena, 90 grados por segundo como mucho
        falta = self.pedida - self.cabeza
        deseada = math.copysign(min(90, math.sqrt(480 * abs(falta))), falta)
        self.vcab = acercar(self.vcab, deseada, 240 * DT)
        if abs(falta) < 0.5:
            self.cabeza, self.vcab = self.pedida, 0.0
        else:
            self.cabeza += self.vcab * DT
        self.t += DT
        mira = self.rumbo + math.radians(self.cabeza)
        self.traza.append((self.t, self.hueco(), por_robot, self.vm,
                           math.degrees(self.rumbo_a_persona(mira))))
