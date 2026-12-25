"""Decide solo (paso 40): junta el estado, pregunta qué hacer y lo hace.

El interruptor vive en la ESP32 (telemetría "solo"): apagado de fábrica.
Todo lo que mueve va marcado "auto" y la placa lo rechaza si se ha apagado.
"""
import math
import random
import threading
import time
from collections import deque

import numpy as np

from . import planificador as plan
from .frases import lista
from .mapa import al_mapa, casilla, centro
from .ruta import inflar

CADA_S = 5.0
CADUCA_MODELO_S = 15.0
DURA_S = {"pasear": 90, "buscar": 90, "seguir": 60, "volver": 120,
          "saludar": 6, "charlar": 6, "contar": 6, "descansar": 20}
ORDEN_DUENO_S = 600          # lo que dura un "para" o un "a casa"
PAUSA_ORDEN_S = 120          # tras otra orden suya, no se mete
CARICIA_S = 30               # quieto mientras lo acarician
DELANTE_BASE_M = 0.6
INTENTOS_BASE = 3
CHARLAS = ["¿Qué tal va todo?", "Aquí estoy, por si me quieres.",
           "Hace un rato que no hablamos.", "¿Damos luego una vuelta?"]


class Autonomo:
    def __init__(self, cerebro, carto, planificador, en_hilo=True,
                 azar=None):
        self.cerebro = cerebro
        self.carto = carto
        self.plan = planificador
        self.en_hilo = en_hilo
        self.azar = azar or random.Random()
        self.activo = False
        self.pensando = False
        self.registro = deque(maxlen=30)     # solo en RAM
        self.accion = None
        self.respuesta = None
        self.paseos = deque()                # (momento, segundos) movido
        self.ahora = 0.0
        self.volumen = None                  # el de antes de la noche
        self.oido = ""
        self._reiniciar(0.0)

    def _reiniciar(self, ahora):
        self.hasta = 0.0
        self.siguiente = ahora
        self.visto = ahora                   # última vez que hubo alguien
        self.hizo = ahora
        self.saludo = self.charla = -1e9
        self.orden, self.orden_hasta = None, 0.0
        self.pausa = 0.0
        self.caricias = self.cogido = None
        self.alzado = False
        self.intentos = 0
        self.fase_base = None
        self.paso_en = ahora
        self.cogido_hasta = self.ayuda = 0.0

    def apuntar(self, accion, motivo, quien):
        t = self.cerebro.telemetria or {}
        self.registro.append({"hora": t.get("hora") or "--:--",
                              "accion": accion, "motivo": motivo,
                              "quien": quien})
        print(f"Decido: {accion} ({motivo}; {quien})")

    # ---- entradas ----
    def orden_dueno(self, orden):
        """Una orden de voz. True si ya me encargo yo."""
        if not self.activo:
            return False
        self.cortar()
        if orden in ("parar", "casa"):
            self.orden = orden
            self.orden_hasta = self.ahora + ORDEN_DUENO_S
            self.siguiente = self.ahora
            return orden == "casa"
        self.pausa = self.ahora + PAUSA_ORDEN_S
        return False

    def ha_oido(self, frase):
        self.oido = frase[:60]

    def paseo_s(self):
        while self.paseos and self.ahora - self.paseos[0][0] > 3600:
            self.paseos.popleft()
        return sum(s for _, s in self.paseos)

    def estado(self):
        t = self.cerebro.telemetria
        ve = list(dict.fromkeys(x["nombre"] for x in self.cerebro.cosas))
        return {"bat": t.get("bat", 0), "hora": t.get("hora"),
                "lux": t.get("lux", -1) if t.get("lux", -1) >= 0 else 100,
                "alguien": self.ahora - self.visto < 15, "ve": ve,
                "oido": self.oido, "sin_nadie_s": self.ahora - self.visto,
                "sin_hacer_s": self.ahora - self.hizo,
                "en_base": bool(t.get("base")), "cogido": self.alzado,
                "orden": self.orden, "paseo_s": self.paseo_s(),
                "localizado": bool(self.carto.localizado()),
                "desde_saludo_s": self.ahora - self.saludo,
                "desde_charla_s": self.ahora - self.charla}

    # ---- el bucle ----
    def atender(self, ahora=None):
        ahora = time.monotonic() if ahora is None else ahora
        self.ahora = ahora
        t = self.cerebro.telemetria or {}
        solo = t.get("solo") is True and not self.cerebro.apagando
        if solo != self.activo:
            self.encender(ahora) if solo else self.apagar()
        if not self.activo:
            return
        self.sentir(ahora, t)
        self.contar_paseo(ahora, t)
        e = self.estado()
        vale, motivo = plan.permitidas(e)
        # Una regla que aparece a media acción la corta
        llega = ((self.accion == "buscar" and e["alguien"])
                 or (self.accion == "volver" and e["en_base"]))
        # Las esperas entre saludos o charlas no cortan nada; moverse, sí
        prohibida = self.accion not in vale and (
            self.accion in (*plan.MUEVEN, "volver")
            or (motivo and self.accion != "descansar"))
        if self.accion and prohibida and not llega:
            self.cortar()
            self.siguiente = ahora
        self.callar_de_noche(t, e)
        self.radar(e)
        self.pedir_ayuda(ahora, e)
        if self.accion:
            self.continuar(ahora, t, e)
        elif self.respuesta:
            (accion, motivo, quien), pedida = self.respuesta
            self.respuesta, self.pensando = None, False
            # Lo decidido hace rato, o ya prohibido, no vale
            if accion in vale and ahora - pedida < CADUCA_MODELO_S \
                    and ahora >= self.pausa:
                self.empezar(ahora, accion, motivo, quien)
        elif (not self.pensando and ahora >= self.siguiente
              and ahora >= self.pausa and not self.cerebro.hablando
              and not self.cerebro.pensador.ocupado):
            self.siguiente = ahora + CADA_S
            self.pensar(e, ahora)

    def pensar(self, e, ahora):
        self.pensando = True

        def trabajar():
            self.respuesta = (self.plan.elegir(e), ahora)

        if self.en_hilo:
            threading.Thread(target=trabajar, daemon=True).start()
        else:
            trabajar()

    def encender(self, ahora):
        self.activo = True
        self._reiniciar(ahora)
        self.carto.fijar(True)
        self.apuntar("descansar", "modo encendido", "regla")

    def apagar(self):
        self.cortar()
        self.activo = False
        self.respuesta, self.pensando = None, False
        self.carto.fijar(False)
        self.carto.apagar_radar()
        self.poner_volumen()
        self.apuntar("descansar", "modo apagado", "regla")

    def sentir(self, ahora, t):
        if t.get("alguien") and t.get("mov") == "quieto":
            self.visto = ahora          # andando, el radar ve de más
        if any(x["nombre"] == "persona" for x in self.cerebro.cosas):
            self.visto = ahora
        suelo = t.get("suelo", {})
        en_aire = bool(suelo.get("ok") and suelo.get("falta")
                       and t.get("mov") == "quieto")
        if self.cogido is not None and t.get("cogido") != self.cogido:
            self.cogido_hasta = ahora + 30
            self.carto.perder()
            self.visto = ahora
        self.cogido = t.get("cogido")
        if en_aire and not self.alzado:
            self.carto.perder()
        self.alzado = en_aire or ahora < self.cogido_hasta
        if self.caricias is not None and t.get("caricias") != self.caricias:
            self.cortar()
            self.pausa = ahora + CARICIA_S
            self.visto = ahora
            self.apuntar("descansar", "me acarician", "regla")
        self.caricias = t.get("caricias")
        if self.orden and ahora >= self.orden_hasta:
            self.orden = None

    def contar_paseo(self, ahora, t):
        dt, self.paso_en = min(ahora - self.paso_en, 1.0), ahora
        if t.get("mov") == "marcha" and self.accion in plan.MUEVEN:
            self.paseos.append((ahora, dt))

    def callar_de_noche(self, t, e):
        if plan.es_noche(e["hora"]):
            if self.volumen is None and "vol" in t:
                self.volumen = t["vol"]
                self.cerebro.mandar({"o": "volumen", "n": 0})
        else:
            self.poner_volumen()

    def poner_volumen(self):
        if self.volumen is not None:
            self.cerebro.mandar({"o": "volumen", "n": self.volumen})
            self.volumen = None

    def radar(self, e):
        """Encendido siempre, menos de noche en la base: sin él no sabe
        dónde está. El cartógrafo espera a que todo esté quieto."""
        if e["en_base"] and plan.es_noche(e["hora"]) and not self.accion:
            self.carto.apagar_radar()
        else:
            self.carto.encender()

    def pedir_ayuda(self, ahora, e):
        """Poca batería y no puede volver solo: lo dice, de día."""
        if (e["bat"] and e["bat"] <= plan.VOLVER_V and not e["en_base"]
                and not e["localizado"] and not plan.es_noche(e["hora"])
                and ahora >= self.ayuda):
            self.ayuda = ahora + 300
            self.apuntar("descansar", "llévame a la base", "regla")
            self.cerebro.decir("Me queda poca batería. Llévame a la base.")

    # ---- las ocho acciones ----
    def empezar(self, ahora, accion, motivo, quien):
        if accion != "descansar" or self.registro[-1]["accion"] != accion \
                or self.registro[-1]["motivo"] != motivo:
            self.apuntar(accion, motivo, quien)
        self.accion, self.hasta = accion, ahora + DURA_S[accion]
        if accion != "descansar":
            self.hizo = ahora
        c = self.cerebro
        if accion == "saludar":
            self.saludo = ahora
            c.mandar({"o": "gesto", "v": "saludo"})
            c.decir("¡Hola!")
        elif accion == "charlar":
            self.charla = ahora
            c.decir(self.azar.choice(CHARLAS))
        elif accion == "contar":
            self.charla = ahora
            nombres = [x["nombre"] for x in c.cosas][:3]
            c.decir(f"He visto {lista(list(dict.fromkeys(nombres)))}."
                    if nombres else "Ahora no veo nada.")
        elif accion in ("pasear", "buscar"):
            self.hasta = ahora + min(DURA_S[accion],
                                     plan.PASEO_HORA_S - self.paseo_s())
            if not self.otro_sitio():
                self.acabar("no encuentro por dónde")
        elif accion == "seguir":
            self.carto.parar()
            if c.acompanante.pedir():
                self.acabar("no puedo seguir")
        elif accion == "volver":
            self.intentos, self.fase_base = 0, "ir"
            if not self.ir_a_la_base():
                self.acabar("no sé dónde está la base")

    def otro_sitio(self):
        """Un punto libre y despejado del mapa, a más de medio metro."""
        m = self.carto.mapa
        sitios = m.libres() & ~inflar(m.ocupadas(), 0.25)
        ys, xs = np.nonzero(sitios)
        if not len(xs):
            return False
        for _ in range(10):
            k = self.azar.randrange(len(xs))
            x, y = centro(int(xs[k]), int(ys[k]))
            if math.hypot(x - m.pose[0], y - m.pose[1]) > 0.5:
                return self.carto.ir(x, y)
        return False

    def ir_a_la_base(self):
        base = self.carto.mapa.base
        if base is None:
            return False
        delante = al_mapa(base, np.array([[-DELANTE_BASE_M, 0.0]]))[0]
        return self.carto.ir(float(delante[0]), float(delante[1]),
                             float(base[2]))

    def en_zona(self):
        """¿Sigue dentro de lo que el mapa conoce como libre?"""
        m = self.carto.mapa
        ix, iy = casilla(*m.pose[:2])
        return bool(m.libres()[iy - 2:iy + 3, ix - 2:ix + 3].any())

    def continuar(self, ahora, t, e):
        a = self.accion
        if ahora >= self.hasta:
            return self.acabar("se acabó el tiempo")
        if a in ("pasear", "buscar"):
            if a == "buscar" and e["alguien"]:
                return self.acabar("ya he encontrado a alguien")
            if not self.carto.fase and not self.otro_sitio():
                return self.acabar("no encuentro por dónde")
        elif a == "seguir":
            if not self.cerebro.acompanante.fase:
                return self.acabar("he dejado de seguir")
            if not self.en_zona():
                return self.acabar("se sale del mapa")
        elif a == "volver":
            self.volviendo(ahora, t)

    def volviendo(self, ahora, t):
        if t.get("base"):
            return self.acabar("ya estoy en la base")
        if self.fase_base == "ir" and not self.carto.fase:
            if not self.carto.llegado:
                return self.acabar("no puedo llegar a la base")
            self.fase_base, self.desde_base = "casa", ahora
        elif self.fase_base == "casa" and ahora - self.desde_base > 1.0 \
                and not t.get("guia"):
            self.cerebro.mandar({"o": "casa"})
            self.fase_base, self.desde_base = "entrando", ahora
        elif self.fase_base == "entrando" and t.get("mov") == "quieto" \
                and ahora - self.desde_base > 30:
            self.intentos += 1
            if self.intentos >= INTENTOS_BASE or not self.ir_a_la_base():
                if not plan.es_noche(t.get("hora")):
                    self.cerebro.decir("No encuentro la base. ¿Me ayudas?")
                self.siguiente = ahora + 300
                return self.acabar("no acierto con la base")
            self.fase_base = "ir"

    def acabar(self, porque):
        print("Termino:", self.accion, porque)
        descanso = self.accion == "descansar"
        self.cortar()
        self.siguiente = max(self.siguiente, self.ahora + CADA_S)
        if not descanso:
            self.hizo = self.ahora

    def cortar(self):
        a, self.accion = self.accion, None
        if a == "seguir":
            self.cerebro.acompanante.terminar("decide solo")
        if a in ("pasear", "buscar", "volver"):
            self.carto.parar("Quieto")
        if a == "volver" and self.fase_base == "entrando":
            self.cerebro.mandar({"o": "parar"})
        self.fase_base = None
