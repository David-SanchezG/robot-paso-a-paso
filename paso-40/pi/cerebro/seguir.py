"""Seguir a una persona: decide velocidad, giro y cabeza. Sin aparatos.

Control proporcional. No sabe quién es: solo que hay una persona, y se
queda con la misma mientras la va viendo. Signos: la cabeza es positiva a
la izquierda del robot; "w" es positiva a la derecha.
"""
import math

# Distancias
DISTANCIA_M = 0.8        # aquí se para
MARGEN_M = 0.05
ALTO_A_3M = 0.6          # alto de la caja (0 a 1) de una persona a 3 m: MÍDELO
BORDE = 0.02             # caja pegada al borde: la persona no cabe
SIN_OBJETO_MM = 2000     # lo que manda la ESP32 si no ve nada
# Ganancias. Si oscila, bájalas
GANANCIA_AVANCE = 0.5    # m/s por cada metro de más
GANANCIA_CABEZA = 25.0   # grados por cada ancho de imagen de error
GANANCIA_GIRO = 1.0      # grados por segundo por cada grado de cabeza
ZONA_MUERTA = 0.04
SIGNO_CAMARA = 1         # -1 si la cabeza huye de la persona
# Límites
V_MAXIMA = 150           # mm/s
W_MAXIMA = 30            # grados por segundo
CABEZA_LIMITE = 60
INCLINA = 12             # mira un poco hacia arriba
GIRA_DESDE, GIRA_HASTA = 25, 10
# Tiempos, en segundos
PERDIDA_S = 2.0          # perdida: a buscar
BUSCAR_S = 10.0
BARRIDO = 50             # grados a cada lado al buscar
BARRIDO_S = 5.0          # una ida y vuelta


def centro(caja):
    return (caja[0] + caja[2]) / 2


def area(caja):
    return (caja[2] - caja[0]) * (caja[3] - caja[1])


def limitar(v, tope):
    return max(-tope, min(tope, v))


def distancia(caja, sensores, alto_a_3m=ALTO_A_3M):
    """Metros, o None si no se puede saber. Ante la duda, la menor."""
    medidas = [mm / 1000 for mm in sensores.values() if mm < SIN_OBJETO_MM]
    alto = caja[3] - caja[1]
    # Cortada por arriba y por abajo, su alto ya no dice nada
    if alto > 0 and not (caja[1] <= BORDE and caja[3] >= 1 - BORDE):
        medidas.append(3 * alto_a_3m / alto)
    return min(medidas) if medidas else None


class Seguidor:
    def __init__(self, ahora, alto_a_3m=ALTO_A_3M):
        self.alto_a_3m = alto_a_3m
        self.objetivo = None          # la caja de la persona elegida
        self.vista = ahora
        self.buscando = ahora         # empieza buscando
        self.girando = False

    def elegir(self, personas):
        """La más grande; y después, la que esté donde estaba."""
        if self.objetivo is None:
            return max(personas, key=area, default=None)
        antes = self.objetivo
        cerca = [p for p in personas
                 if abs(centro(p) - centro(antes)) < 0.35
                 and 0.4 < area(p) / max(area(antes), 1e-6) < 2.5]
        return min(cerca, key=lambda p: abs(centro(p) - centro(antes)),
                   default=None)

    def paso(self, ahora, cosas, telemetria):
        """Devuelve (v, w, giro) o None si hay que dejarlo."""
        cabeza = telemetria.get("cabeza", 0.0)
        caja = self.elegir([c["caja"] for c in cosas
                            if c["nombre"] == "persona"])
        if caja is None:
            return self.sin_persona(ahora, cabeza)
        self.objetivo, self.vista, self.buscando = caja, ahora, None
        error = centro(caja) - 0.5             # positivo: a la derecha
        giro = cabeza
        if abs(error) > ZONA_MUERTA:
            giro -= SIGNO_CAMARA * GANANCIA_CABEZA * error
        giro = limitar(giro, CABEZA_LIMITE)
        if abs(cabeza) > GIRA_DESDE:
            self.girando = True
        elif abs(cabeza) < GIRA_HASTA:
            self.girando = False
        w = limitar(-GANANCIA_GIRO * cabeza, W_MAXIMA) if self.girando else 0
        d = distancia(caja, telemetria.get("dist", {}), self.alto_a_3m)
        v = 0
        if (d is not None and d > DISTANCIA_M + MARGEN_M
                and abs(cabeza) <= 35 and abs(error) < 0.3):
            v = min(V_MAXIMA, 1000 * GANANCIA_AVANCE * (d - DISTANCIA_M))
        return round(v), round(w), round(giro, 1)

    def sin_persona(self, ahora, cabeza):
        self.girando = False          # sin verla, las ruedas quietas
        if self.buscando is None:
            if ahora - self.vista < PERDIDA_S:
                return 0, 0, cabeza
            self.buscando, self.objetivo = ahora, None
        t = ahora - self.buscando
        if t >= BUSCAR_S:
            return None
        self.objetivo = None
        return 0, 0, round(BARRIDO * math.sin(2 * math.pi * t / BARRIDO_S), 1)
