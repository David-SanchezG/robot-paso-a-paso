"""El seguimiento: reglas sueltas, robot simulado y programa entero."""
import json
import math
import os
import random
import socket
import subprocess
import sys
import tempfile
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
PI = os.path.dirname(AQUI)
sys.path[:0] = [PI, AQUI]
from cerebro.seguir import Seguidor, distancia  # noqa: E402
from esp32_simulada import EspSimulada  # noqa: E402
from simulador import Mundo  # noqa: E402

fallos = 0


def comprobar(bien, que):
    global fallos
    print("  OK " if bien else "  MAL", que)
    fallos += not bien


def persona(*caja):
    return {"nombre": "persona", "caja": list(caja)}


def reglas():
    libre = {"cabeza": 0, "dist": {"izq": 2000, "der": 2000, "bajo": 2000}}
    grande, pequena = persona(.1, .2, .4, .9), persona(.7, .4, .8, .7)
    s = Seguidor(0)
    s.paso(0, [pequena, grande], libre)
    comprobar(s.objetivo == grande["caja"], "elige la más grande")
    s.paso(0.1, [persona(.6, .0, 1, 1), persona(.12, .2, .42, .9)], libre)
    comprobar(s.objetivo[0] == .12, "y no salta a otra mayor")
    comprobar(s.paso(1.0, [], libre)[:2] == (0, 0), "sin verla, quieto")
    comprobar(s.paso(2.2, [], libre) is not None and s.buscando == 2.2,
              "a los 2 s busca con la cabeza")
    comprobar(s.paso(12.3, [], libre) is None, "10 s después lo deja")
    comprobar(distancia([0, 0, 1, 1], libre["dist"]) is None
              and Seguidor(0).paso(0, [persona(.3, 0, .7, 1)], libre)[0] == 0,
              "no cabe y los sensores no ven nada: no avanza")
    s = Seguidor(0)
    v, w, giro = s.paso(0, [persona(.1, .4, .2, .7)], dict(libre, cabeza=30))
    comprobar(w == -30 and giro > 30, "persona a la izquierda: gira allí")


def recta(x0, y0, vx, vy=0, para=1e9):
    return lambda t: (x0 + vx * min(t, para), y0 + vy * min(t, para))


def medidas(m, desde=0.0):
    huecos = [h for t, h, *_ in m.traza if t >= desde]
    error = [abs(e) for t, *_, e in m.traza if t >= desde]
    return min(huecos), sum(huecos) / len(huecos), sum(error) / len(error)


def andar(m):
    """Lo más cerca estando el robot en marcha."""
    return min((h for _, h, _, v, _ in m.traza if v > 1), default=9)


def cambios_de_lado(m, desde):
    """Cuántas veces el error cruza de +3 a -3 grados: mide si oscila."""
    lado, n = 0, 0
    for t, *_, e in m.traza:
        if t >= desde and abs(e) > 3:
            nuevo = 1 if e > 0 else -1
            n += lado == -nuevo
            lado = nuevo
    return n


def escenas():
    m = Mundo(recta(1.5, 0, 0.12), pared=0.6)
    sigue = m.correr(45)
    minimo, medio, error = medidas(m, 5)
    print(f"  Pasillo: avanza {m.x:.2f} m; hueco medio {medio:.2f} m, mínimo "
          f"{minimo:.2f}; error de puntería medio {error:.1f} grados")
    comprobar(sigue and m.x >= 4.5 and minimo >= 0.6, "te sigue el pasillo")

    m = Mundo(recta(1.0, 0.9, 0, 0))
    m.correr(30)
    minimo, medio, error = medidas(m, 15)
    cruces = cambios_de_lado(m, 10)
    print(f"  Persona quieta a 42 grados: hueco final {m.hueco():.2f} m, "
          f"error medio {error:.1f} grados, cambios de lado {cruces}")
    comprobar(andar(m) >= 0.6 and m.hueco() >= 0.75 and cruces <= 2,
              "se encara sin oscilar y no se echa encima")

    m = Mundo(recta(1.2, 0, 0.12, para=12))
    m.correr(40)
    print(f"  Anda y se para: hueco final {m.hueco():.2f} m, mínimo en "
          f"marcha {andar(m):.2f}")
    comprobar(0.75 <= m.hueco() and andar(m) >= 0.6, "frena a tiempo")

    def curva(t):
        a = t * 0.09 / 2.0
        return 1.4 + 2.0 * math.sin(a), 2.0 * (1 - math.cos(a))
    m = Mundo(curva)
    sigue = m.correr(40)
    minimo, medio, error = medidas(m, 5)
    print(f"  Curva: hueco medio {medio:.2f} m, error medio {error:.1f} "
          "grados")
    comprobar(sigue and minimo >= 0.6 and error < 15, "toma la curva")

    m = Mundo(recta(1.0, 0, 0))
    m.correr(8)
    m.persona = lambda t: (-9, 0)          # dobla la esquina y no vuelve
    sigue = m.correr(30)
    comprobar(not sigue and 19 < m.t < 22 and m.v == 0,
              f"se va: lo deja a los {m.t - 8:.0f} s, parado")

    m = Mundo(recta(1.0, 0, 0))
    m.correr(8)
    base = m.persona
    m.persona = lambda t: (-9, 0) if 8 <= t < 14 else base(t)
    sigue = m.correr(12)
    perdido = [v for t, _, _, v, _ in m.traza if 11 < t < 14]
    comprobar(sigue and max(perdido) == 0 and m.seguidor.buscando is None,
              "desaparece 6 s: se para, busca y la recupera")

    m = Mundo(recta(2.0, 0, -0.1))
    m.correr(17)
    cerca = [v for _, h, _, v, _ in m.traza if h < 0.7]
    comprobar(max(cerca, default=0) < 1,
              "si la persona se le acerca, se queda quieto")


def muchas():
    """Recorridos al azar. La persona solo se aleja o se queda."""
    peor = {True: 9.0, False: 9.0}
    n = 100
    for semilla in range(n):
        azar = random.Random(semilla)
        x0, y0 = azar.uniform(0.9, 2.0), azar.uniform(-0.5, 0.5)
        vx, vy = azar.uniform(0, 0.14), azar.uniform(-0.04, 0.04)
        if y0 * vy < 0:
            vy = -vy
        for corte in (True, False):
            m = Mundo(recta(x0, y0, vx, vy, para=azar.uniform(3, 25)),
                      semilla=semilla, fallos=azar.uniform(0, 0.4),
                      calibre=azar.uniform(0.8, 1.1), corte_placa=corte)
            m.correr(30)
            peor[corte] = min(peor[corte], andar(m))
    print(f"  {n} recorridos al azar, con ruido y pérdidas: lo más cerca en "
          f"marcha, {peor[True]:.2f} m con el corte de la placa y "
          f"{peor[False]:.2f} m sin él")
    comprobar(min(peor.values()) >= 0.6, "nunca avanza a menos de 60 cm")


def entera():
    with tempfile.TemporaryDirectory() as tmp:
        guion = os.path.join(tmp, "guion.json")
        sock = os.path.join(tmp, "o.sock")

        def ve(cosas):
            with open(guion + ".tmp", "w") as f:
                json.dump(cosas, f)
            os.replace(guion + ".tmp", guion)

        def orden(v):
            r = subprocess.run(
                [sys.executable, "-m", "cerebro.orden", "--socket", sock,
                 json.dumps({"o": "seguir", "v": v})],
                cwd=PI, capture_output=True, text=True, timeout=10)
            return json.loads(r.stdout)

        ve([persona(.55, .3, .65, .6)])
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            web = s.getsockname()[1]
        esp = EspSimulada()
        cerebro = subprocess.Popen(
            [sys.executable, "-m", "cerebro", "--puerto", esp.puerto,
             "--socket", sock, "--web", str(web)],
            cwd=PI, env=dict(os.environ, CEREBRO_CAMARA="falsa",
                             CEREBRO_OJOS="falsos", CEREBRO_OJOS_GUION=guion))
        try:
            time.sleep(1.5)
            comprobar(orden(True)["ok"], "orden de seguir")
            time.sleep(1.5)
            marchas = [o for o in esp.ordenes if o["o"] == "marcha"]
            comprobar(esp.camara and esp.sigue and len(marchas) > 5
                      and all(o["sigue"] and 0 <= o["v"] <= 150
                              for o in marchas),
                      "enciende la cámara y manda marcha, 150 como mucho")
            esp.sigue = esp.moviendo = False          # una caricia
            time.sleep(1)
            n = len(esp.ordenes)
            time.sleep(0.7)
            comprobar(not [o for o in esp.ordenes[n:] if o["o"] == "marcha"]
                      and not esp.camara,
                      "parado en el robot: la Pi deja de pedir y de mirar")
            orden(True)
            time.sleep(1.5)
            comprobar(esp.sigue, "vuelve a seguir")
            comprobar(orden(False)["ok"], "orden de dejarlo")
            time.sleep(0.5)
            comprobar(not esp.sigue and not esp.camara, "lo deja")
        finally:
            cerebro.kill()
            cerebro.wait()
            esp.cerrar()


reglas()
escenas()
muchas()
entera()
print(f"Seguir: {fallos} fallos")
sys.exit(1 if fallos else 0)
