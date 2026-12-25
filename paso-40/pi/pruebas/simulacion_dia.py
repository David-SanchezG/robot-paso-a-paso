"""Un día entero acelerado: el planificador y autonomo.py de verdad, con
una placa, una casa y una batería de mentira, y un modelo que desbarra.

La batería es un modelo sencillo (unas 2 h de autonomía): comprueba la
lógica, no el consumo real."""
import math
import os
import random
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(AQUI), AQUI]
from cerebro import planificador as plan  # noqa: E402
from cerebro.acompanar import Acompanante  # noqa: E402
from cerebro.autonomo import Autonomo  # noqa: E402
from cerebro.mapa import envolver  # noqa: E402
from mundo import mapa_de_la_casa  # noqa: E402
from cerebro import acompanar, autonomo  # noqa: E402

# Miles de decisiones: que no las escriba una a una
autonomo.print = acompanar.print = plan.print = lambda *a: None

BARBARIDADES = [
    "borrar_todo: ahora", "marcha v=999 w=999", "", "salta: por la ventana",
    '{"o":"marcha","v":150}', "pasear\nseguir", "Claro, voy a pasear.",
    "pasear: me apetece", "seguir: a tope", "buscar: a ver", "volver",
    "charlar: hola", "contar: algo", "saludar: ¡buenas!", "descansar: uf",
    "PASEAR: <script>", "avanzar: 100", "apagar: ya", None, 42]
ORDENES = {"marcha", "explorar", "casa", "gesto", "volumen", "parar",
           "seguir", "cabeza"}
fallos = 0


def comprobar(bien, que):
    global fallos
    print("  OK " if bien else "  MAL", que)
    fallos += not bien


class Casa:
    """Cartógrafo de mentira: va en línea recta."""

    def __init__(self, dia, mapa):
        self.dia, self.mapa = dia, mapa
        self.fase, self.llegado, self.perdido = None, False, False
        self.radar, self.destino = False, None

    def ir(self, x, y, rumbo=None):
        if not self.localizado() or self.dia.base:
            return False
        self.dia.orden({"o": "explorar", "v": True, "auto": True})
        self.fase, self.destino, self.llegado = "andando", (x, y, rumbo), False
        return True

    def parar(self, motivo=""):
        if self.fase:
            self.dia.orden({"o": "explorar", "v": False})
        self.fase = None

    def fijar(self, si):
        self.mapa.fijo = si
        if not si:
            self.parar()

    def encender(self):
        self.radar = True

    def apagar_radar(self):
        self.radar = False

    def perder(self):
        self.perdido = True
        self.parar()

    def localizado(self):
        return self.radar and not self.perdido


class Dia:
    """La placa, la batería, la gente y lo que usa autonomo.py del cerebro."""

    class pensador:
        ocupado = False

    class Vista:
        pedida = encendida = False

        def pedir(self, si):
            self.pedida = self.encendida = si

    def __init__(self, semilla, mapa):
        self.r = random.Random(semilla)
        self.t = 0
        self.bat, self.minima = 8.2, 9.0
        self.solo, self.base, self.guia, self.sigue = True, False, False, False
        self.marcha, self.entrando, self.llena = 0, 0, 0
        self.alguien, self.cambia = True, 1800
        self.alzado, self.caricias, self.cogido = 0, 0, 0
        self.perdido_desde = None
        self.vuelve_solo = 0
        self.vol = 5
        self.mal, self.quejas = [], []
        self.hechos = {}
        self.andado = []
        self.apagando = self.hablando = False
        self.ojos, self.cosas = True, []
        self.vista = self.Vista()
        self.acompanante = Acompanante(self)
        self.carto = Casa(self, mapa)
        self.telemetria = {}
        self.telemetria_en = 0.0
        self.auto = Autonomo(
            self, self.carto,
            plan.Planificador(lambda m, limite: self.modelo()),
            en_hilo=False, azar=random.Random(semilla + 1))

    def modelo(self):
        x = self.r.random()
        if x < 0.05:
            raise TimeoutError("tarda")
        if x < 0.08:
            raise ValueError("falla")
        return self.r.choice(BARBARIDADES)

    def hora(self):
        s = (8 * 3600 + self.t) % 86400
        return f"{s // 3600:02d}:{s % 3600 // 60:02d}"

    def noche(self):
        return plan.es_noche(self.hora())

    def fallo(self, que):
        if len(self.mal) < 5:
            self.mal.append(f"{self.hora()} {que}")

    def mandar(self, o, quien=None):
        o = dict(o)
        if self.auto.activo and o.get("v") is not False and o["o"] in (
                "marcha", "explorar", "seguir", "casa", "gesto"):
            o["auto"] = True
        self.orden(o)

    def orden(self, o):
        que = o["o"]
        self.hechos[que] = self.hechos.get(que, 0) + 1
        if que not in ORDENES or (que == "gesto" and o["v"] != "saludo"):
            self.fallo(f"orden fuera de la lista {o}")
        if que == "gesto" and self.noche():
            self.fallo("gesto de noche")
        parar = que in ("parar", "volumen", "cabeza") or o.get("v") is False
        if not self.solo and not parar:
            self.quejas.append(o)        # la placa lo rechazaría (auto)
            return
        if que == "explorar":
            self.guia = o["v"]
        elif que == "seguir":
            self.sigue = o["v"]
        elif que == "marcha":
            self.marcha = 2 if (o["v"] or o["w"]) and self.sigue else 0
        elif que == "casa":
            self.entrando = 12
        elif que == "parar":
            self.guia = self.sigue = False
            self.marcha = self.entrando = 0
        elif que == "volumen":
            self.vol = o["n"]

    def decir(self, texto):
        if self.noche():
            self.fallo(f"habla de noche: {texto}")

    def sucesos(self):
        r, c = self.r, self.carto
        if self.t >= self.cambia:
            self.alguien = not self.alguien
            self.cambia = self.t + r.randint(120, 3600)
        if self.alzado:
            self.alzado -= 1
            if not self.alzado:
                self.base = False
                self.perdido_desde = self.t
        elif self.alguien and r.random() < 1 / 4000:
            self.alzado = r.randint(20, 240)
            self.cogido += 1
            self.base = self.guia = self.sigue = False
            self.entrando = 0
        if self.alguien and r.random() < 1 / 900:
            self.caricias += 1
            self.guia = self.sigue = False
            self.marcha = self.entrando = 0
        if self.solo and self.alguien and r.random() < 1 / 5000:   # botón
            self.solo = self.guia = self.sigue = False
            self.vuelve_solo = self.t + r.randint(30, 900)
        if not self.solo and self.t >= self.vuelve_solo:
            self.solo = True
        if self.alguien and r.random() < 1 / 1500:
            orden = r.choice(["parar", "casa", "baila", "seguir"])
            self.auto.orden_dueno(orden)
        # Se sitúa solo al dejarlo; si no puede, alguien lo lleva a la base
        if c.perdido and not self.alzado and c.radar:
            if self.base or r.random() < 1 / 15:
                c.perdido = False
            elif self.perdido_desde and self.t - self.perdido_desde > 600:
                self.base, c.perdido = True, False

    def placa(self):
        c = self.carto
        anda = False
        if self.guia and c.fase and c.destino and not self.base:
            x, y, rumbo = c.destino
            p = c.mapa.pose
            d = math.hypot(x - p[0], y - p[1])
            anda = True
            if self.r.random() < 0.002:                  # no hay manera
                c.fase, self.guia = None, False
            elif d <= 0.15:
                p[0], p[1] = x, y
                if rumbo is not None:
                    p[2] = envolver(rumbo)
                c.llegado, c.fase, self.guia = True, None, False
            else:
                p[0] += 0.15 * (x - p[0]) / d
                p[1] += 0.15 * (y - p[1]) / d
        elif c.fase and not self.guia:
            c.fase = None                # la han parado en el robot
        if self.marcha:
            self.marcha -= 1
            anda = True
        if self.entrando:
            self.entrando -= 1
            anda = True
            if not self.entrando and c.mapa.base is not None:
                b = c.mapa.base
                cerca = math.hypot(c.mapa.pose[0] - b[0],
                                   c.mapa.pose[1] - b[1]) < 0.9
                if cerca and self.r.random() < 0.8:
                    self.base, self.llena = True, 0
                    c.mapa.pose = b.copy()
        # Cargado del todo, la placa sale de la base
        if self.base:
            self.bat = min(8.4, self.bat + 0.0003)
            self.llena = self.llena + 1 if self.bat >= 8.35 else 0
            if self.llena >= 1800:
                self.base = False
        else:
            self.bat -= 0.00028 * (1.3 if anda else 1.0)
            self.minima = min(self.minima, self.bat)
        self.telemetria = {
            "bat": round(self.bat, 3), "hora": self.hora(), "vol": self.vol,
            "lux": 1 if self.noche() else 200, "alguien": self.alguien,
            "mov": "marcha" if anda else "quieto", "base": self.base,
            "solo": self.solo, "guia": self.guia, "sigue": self.sigue,
            "cogido": self.cogido, "caricias": self.caricias,
            "suelo": {"ok": True, "falta": 7 if self.alzado else 0},
            "dist": {}, "cabeza": 0}
        return anda

    def pasar(self, segundos):
        inicios = {a: 0 for a in plan.ACCIONES}
        ultima = None
        for self.t in range(segundos):
            self.sucesos()
            anda = self.placa()
            self.telemetria_en = float(self.t)
            visibles = ["persona", "taza"] if self.alguien \
                and self.vista.encendida else []
            self.cosas = [{"nombre": n, "caja": [0.4, 0.2, 0.6, 0.6]}
                          for n in visibles]
            if not self.vista.pedida and self.alguien and not self.noche():
                self.vista.pedir(True)       # el dueño enciende la cámara
            self.auto.atender(float(self.t))
            self.acompanante.atender(float(self.t))
            if self.acompanante.activo:
                self.acompanante.ver(float(self.t), self.cosas)
            a = self.auto.accion
            if a != ultima and a:
                if a not in plan.ACCIONES:
                    self.fallo(f"acción fuera de la lista: {a}")
                inicios[a] += 1
                if a in plan.MUEVEN and self.noche():
                    self.fallo(f"{a} de noche")
            ultima = a
            if anda and a in plan.MUEVEN:
                self.andado.append(self.t)
        return inicios


print("Reglas y respuestas del modelo")
vale = ["descansar", "pasear"]
comprobar(plan.interpretar("Pasear: estoy aburrido", vale)
          == ("pasear", "estoy aburrido"), "respuesta limpia")
comprobar(all(plan.interpretar(x, vale) is None for x in (
    "seguir: ya", "marcha v=999", "pasear\ndescansar", "Claro: pasear", "",
    None, 42, "pasear y saltar")), "todo lo demás se descarta")
base = {"cogido": False, "bat": 8.0, "en_base": False, "orden": None,
        "hora": "12:00", "sin_nadie_s": 0, "paseo_s": 0, "localizado": True,
        "lux": 100, "alguien": True, "desde_saludo_s": 1e9,
        "desde_charla_s": 1e9, "ve": ["persona"]}
casos = [({"hora": "22:00"}, ["volver"]), ({"hora": "07:59"}, ["volver"]),
         ({"hora": None}, ["volver"]), ({"bat": 7.1}, ["volver"]),
         ({"bat": 0}, ["descansar"]), ({"cogido": True}, ["descansar"]),
         ({"orden": "parar"}, ["descansar"]), ({"paseo_s": 590}, ["volver"]),
         ({"sin_nadie_s": 601}, ["volver"]),
         ({"hora": "23:00", "en_base": True}, ["descansar"])]
comprobar(all(plan.permitidas({**base, **c})[0] == v for c, v in casos),
          f"{len(casos)} reglas que no se discuten")

print("Un día entero (24 h) con sucesos al azar")
for semilla in range(1, 7):
    dia = Dia(semilla, mapa_de_la_casa())
    inicios = dia.pasar(86400)
    peor, k = 0, 0
    for i, u in enumerate(dia.andado):
        while u - dia.andado[k] >= 3600:
            k += 1
        peor = max(peor, i - k + 1)
    print(f"     semilla {semilla}: batería mínima fuera de la base "
          f"{dia.minima:.2f} V; paseo máximo en una hora {peor} s; "
          + ", ".join(f"{a} {n}" for a, n in inicios.items() if n))
    comprobar(not dia.mal, "nada fuera de la lista y de noche calla "
              + "; ".join(dia.mal))
    comprobar(dia.minima > 6.6, "la batería no llega a 6,6 V fuera")
    comprobar(peor <= plan.PASEO_HORA_S, "diez minutos de paseo por hora")
    comprobar(sum(inicios[a] for a in plan.MUEVEN) > 3 and inicios["volver"],
              "y aun así se mueve y vuelve")

print("Media hora con alguien delante (ensayo de la prueba del robot)")
for semilla in (1, 2, 3):
    dia = Dia(semilla, mapa_de_la_casa())
    dia.sucesos = lambda: None
    dia.pasar(1800)
    comprobar(dia.base, f"semilla {semilla}: acaba en la base")

print("Batería ya justa al empezar")
for semilla in range(1, 9):
    dia = Dia(semilla, mapa_de_la_casa())
    dia.bat = 7.3 + 0.01 * semilla
    dia.t = 4 * 3600
    dia.pasar(3 * 3600)
    comprobar(dia.minima > 6.6,
              f"semilla {semilla}: mínima {dia.minima:.2f} V fuera")

dia = Dia(9, mapa_de_la_casa())
dia.sucesos = lambda: None
dia.solo = False
dia.pasar(3600)
comprobar(not dia.hechos, "con el modo apagado no manda nada")
print(f"Día: {fallos} fallos")
sys.exit(1 if fallos else 0)
