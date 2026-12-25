# Carcasa del robot de escritorio (pasos 16 a 40). Medidas en milímetros.
# Requiere build123d:  pip install build123d  ->  python carcasa.py
# Ejes: +Y es el frente, X va a los lados, Z hacia arriba. Cada pieza se modela apoyada en Z = 0.
from build123d import *
from math import sin, cos, radians, sqrt
import os, sys

# ---- medidas que puedes cambiar ----
R = 80.0            # radio exterior
PARED = 2.4
SUELO = 3.0
H_BASE = 40.0       # la base queda a 5 mm del suelo cuando lleve ruedas
H_HUECO = 48.0      # hueco del LiDAR
H_CUERPO = 90.0
CAB = (96.0, 70.0, 75.0)       # cabeza: ancho, fondo, alto
PANTALLA = (77.5, 43.0)        # placa de la pantalla: MIDE LA TUYA
VENTANA = (50.0, 38.0)         # zona visible
VENTANA_DX = 0.0               # descentrado de la zona visible
INSERTO = 4.0                  # agujero para inserto roscado M3
TORNILLO3 = 3.4                # paso libre M3
TORNILLO25 = 2.1               # M2,5 roscando en el plástico
SERVO = (23.4, 12.8, 28.0)     # hueco largo, hueco ancho, separación de tornillos (MG90S)
SERVO_EJE = 5.6                # del centro del cuerpo al eje
EJE_RUEDA = 16.0               # altura del eje sobre la base
RUEDA = (42.0, 19.0)
CUELLO = 8.0                   # del cuerpo al plato del cuello
PIVOTE = 47.0                  # del plato al eje de inclinación

RI = R - PARED
POSTES = [(71.0*cos(radians(a)), 71.0*sin(radians(a))) for a in (65, 115, 245, 295)]
COLUMNAS = [(64.0*cos(radians(a)), 64.0*sin(radians(a))) for a in (30, 150, 270)]
Z0 = (Align.CENTER, Align.CENTER, Align.MIN)

def cil(r, h, x=0, y=0, z=0): return Pos(x, y, z) * Cylinder(r, h, align=Z0)
def caja(a, b, c, x=0, y=0, z=0): return Pos(x, y, z) * Box(a, b, c, align=Z0)
def agx(r, l, x, y, z): return Pos(x, y, z) * Rot(0, 90, 0) * Cylinder(r, l)
def agy(r, l, x, y, z): return Pos(x, y, z) * Rot(90, 0, 0) * Cylinder(r, l)

def arco(r0, r1, medio, h=9):
    """Sector de corona centrado en la trasera, medio ángulo en grados."""
    p = cil(r1, h, z=-1) - cil(r0, h + 2, z=-2)
    q = Polyline((0, 0), *[(120 * sin(radians(a)), -120 * cos(radians(a))) for a in range(-medio, medio + 1, 5)], (0, 0))
    return p & Pos(0, 0, -3) * extrude(make_face(q), h + 6)

def servo_hueco(plano, eje, prof=30):
    """Hueco y 2 tornillos. plano: Location con el eje del servo en el origen y largo en X."""
    c = Pos(-SERVO_EJE * eje, 0, 0)
    h = plano * c * Box(SERVO[0], SERVO[1], prof)
    for s in (-1, 1): h += plano * c * Pos(s * SERVO[2] / 2, 0, 0) * Cylinder(0.9, prof)
    return h

def base():
    p = cil(R, H_BASE) - cil(RI, H_BASE, z=SUELO)
    for x, y in POSTES: p += cil(4.6, H_BASE - SUELO, x, y, SUELO)
    for s in (-1, 1):                                           # cunas de los motores
        p += caja(26, 30, 21 - SUELO, s * 37, 0, SUELO)
        p -= caja(30, 12.3, 30, s * 37, 0, EJE_RUEDA - 5.1)
        for y in (-11, 11): p -= cil(TORNILLO25 / 2, 14, s * 37, y, 8)
        p -= caja(22.5, RUEDA[0] + 5, 60, s * 62.2, 0, -1) & cil(RI, 60, z=-1)
    for a, b, x, y in ((75.6, 2, 0, -13.9), (75.6, 2, 0, -54.4), (2, 42.5, 37.8, -34.2), (2, 42.5, -37.8, -34.2)):
        p += caja(a, b, 10, x, y, SUELO)                        # cajón de la batería 72 x 38
    for y in (40, -65):                                         # dos ruedas locas de bola (10 mm de alto)
        p += caja(27, 19, 8, 0, y) & cil(R, 60)
        p -= caja(23, 15, 5, 0, y, -0.01)
        for s in (-1, 1): p -= cil(TORNILLO25 / 2, 12, s * 6.75, y, -1)
    for g in (90, 35, 145): p -= Rot(0, 0, g) * caja(6.2, 10.6, 9, 73 if g != 90 else 72.5, 0, -1)   # sensores de suelo
    p -= Rot(0, 0, 235) * caja(14, 19.4, 13.2, R - 3, 0, 14)    # interruptor KCD1
    p -= Rot(0, 0, 305) * caja(14, 12, 7.5, R - 3, 0, 8)        # USB-C del cargador
    for a in (76, 104): p -= Rot(0, 0, a) * agx(1.6, 14, R - 3, 0, 28)      # contactos de carga: dos tornillos M3 (paso 29)
    for a in (50, 130): p -= Rot(0, 0, a) * agx(3, 14, R - 3, 0, 28)        # receptores infrarrojos (paso 29)
    p -= Rot(0, 0, 90) * agx(4, 14, R - 3, 0, 31)                           # sensor de distancia bajo (paso 26)
    for x, y in POSTES: p -= cil(INSERTO / 2, 8, x, y, H_BASE - 7.99)
    return p

def tapa_motor():
    p = caja(26, 30, 3)
    for y in (-11, 11): p -= cil(TORNILLO25 / 2 + .3, 9, 0, y, -1)
    return p

def cubierta():
    p = cil(R, 3)
    p -= caja(74, 41, 9, 0, -34.2, -1)                          # la batería grande asoma por aquí
    for x, y in POSTES: p -= cil(TORNILLO3 / 2, 9, x, y, -1)
    for x, y in COLUMNAS: p -= cil(TORNILLO3 / 2, 9, x, y, -1)
    p -= caja(26, 12, 9, 40, -60, -1) & cil(RI - 3, 20, z=-2)   # paso de cables
    for x in (-24, 24):
        for y in (0, 34): p -= caja(4, 12, 9, x, y, -1)         # ranuras para sujetar el LiDAR
    return p

def columna():
    return cil(7, H_HUECO) - cil(INSERTO / 2, 8, z=-.01) - cil(INSERTO / 2, 8, z=H_HUECO - 7.99)

def cuerpo():
    p = cil(R, H_CUERPO) - cil(RI, H_CUERPO, z=SUELO)
    for x, y in POSTES: p += cil(4.6, H_CUERPO - SUELO, x, y, SUELO)
    for x in (-57, 57):
        for y in (-37, 37): p += cil(4, 8, x, y, SUELO) - cil(TORNILLO25 / 2, 8, x, y, SUELO + 1)  # placa 120 x 80
    for x, y in COLUMNAS: p -= cil(TORNILLO3 / 2, 9, x, y, -1)
    p -= caja(26, 12, 9, 40, -60, -1) & cil(RI - 3, 20, z=-2)
    p += caja(46, 3, 48, 0, 68.5, SUELO + 13)                    # soporte del altavoz
    for x in (-21.5, 21.5): p += caja(3, 10, 48, x, 72.5, SUELO + 13) & cil(R - .5, 200)
    p -= agy(18.5, 9, 0, 68.5, 40)
    for i in range(-4, 5):
        for k in range(-4, 5):
            if i * i + k * k <= 14: p -= agy(1.6, 30, i * 4.6, 78, 40 + k * 4.6)
    p -= agy(1.5, 20, 34, 71, 74)                                # micrófono
    p -= caja(38, 20, 26, 0, -78, 7)                             # puerta trasera de los USB
    for i in range(-3, 4): p -= caja(3.2, 20, 26, i * 6.4, -78, 52)                                # ventilación
    for s in (-1, 1):                                            # servos de los brazos
        p += caja(3, 26, 40, s * 73.5, 0, 38) & cil(R, 200)
        p += caja(8, 3, 40, s * 76, 11.5, 38) & cil(R, 200)
        p += caja(8, 3, 40, s * 76, -11.5, 38) & cil(R, 200)
        p -= servo_hueco(Pos(s * 73.5, 0, 63.6) * Rot(0, 90, 0), -1, 8)
        p -= agx(11, 8, s * 80, 0, 63.6)
    for x, y in POSTES: p -= cil(INSERTO / 2, 8, x, y, H_CUERPO - 7.99)
    return p

def tapa_cuerpo():
    p = cil(R, 3)
    for x, y in POSTES: p -= cil(TORNILLO3 / 2, 9, x, y, -1)
    p -= servo_hueco(Pos(0, 0, 0), 1, 20)
    p -= arco(23, 37, 50)                             # cables hacia la cabeza
    for x in (-24, 24): p -= cil(TORNILLO3 / 2, 9, x, 14, -1)    # cuello fijo
    return p

def cuello_fijo():                                              # solo hasta el paso 19
    p = caja(60, 12, CUELLO, 0, 14)
    for x in (-24, 24): p -= cil(TORNILLO3 / 2, 20, x, 14, -1)
    return p

def plato_cuello():
    p = cil(36, 3)
    p -= cil(3.6, 9, z=-1)
    for a in (0, 90): p -= Rot(0, 0, a) * (caja(9, 1.7, 9, 11, 0, -1) + caja(9, 1.7, 9, -11, 0, -1))  # brazo del servo
    p += caja(3.5, 18, PIVOTE + 22, 31.25, 0) + caja(3.5, 18, PIVOTE + 8, -31.25, 0)
    p -= arco(21, 45, 25)                             # cables
    for x in (-24, 24): p -= cil(TORNILLO3 / 2, 9, x, 14, -1)
    p -= servo_hueco(Pos(31.25, 0, PIVOTE) * Rot(0, 90, 0), 1, 9)
    p += agx(5, 12.2, -39.0, 0, PIVOTE)
    p -= agx(INSERTO / 2, 40, -40, 0, PIVOTE)
    return p

def tapon_servo():                                              # solo hasta el paso 20
    p = caja(34, 13, 3) + cil(5, 12.3, SERVO_EJE, 0)
    p -= cil(INSERTO / 2, 30, SERVO_EJE, 0, 3)
    for s in (-1, 1): p -= cil(1.2, 9, s * SERVO[2] / 2, 0, -1)
    return p

CY = 9.0                                                        # el eje queda 9 mm por detrás del centro
CZ = 30.0                                                       # altura del eje sobre el fondo de la cabeza
def cabeza():
    A, F, H = CAB
    b = Box(A, F, H, align=Z0); b = fillet(b.edges().filter_by(Axis.Y), 9)
    i = Box(A - 4, F, H - 4, align=Z0); i = fillet(i.edges().filter_by(Axis.Y), 7)
    p = Pos(0, CY, 0) * b - Pos(0, CY - 2, 2) * i
    fr = CY + F / 2                                             # cara exterior del frente
    zp = 4 + PANTALLA[1] / 2 + .5
    v = Pos(VENTANA_DX, fr - 1, zp) * Box(VENTANA[0], 6, VENTANA[1]); p -= v
    for x in (-42.6, 42.6):
        for z in (9, 41): p += (Pos(x, fr - 2 - 4, z) * Rot(90, 0, 0) * Cylinder(3.6, 8)) - (Pos(x, fr - 7, z) * Rot(90, 0, 0) * Cylinder(TORNILLO25 / 2, 8))
    p -= agy(4.6, 9, 0, fr, 60.5)                                # cámara (paso 33)
    for s in (-1, 1): p -= agy(5, 9, s * 32, fr, 60.5)           # sensores de distancia
    p -= cil(3, 9, 26, -8, H - 5)                                # sensor de luz, arriba
    p -= caja(70, 48, 9, 0, 0, -1)                               # hueco del cuello
    p -= agx(3.3, 9, A / 2, 0, CZ)                               # tornillo del brazo del servo
    for a in (0, 90):
        for d in (-11, 11): p -= Pos(A / 2, 0, CZ) * Rot(a, 0, 0) * Pos(0, 0, d) * Box(9, 1.7, 9)
    p -= agx(TORNILLO3 / 2, 9, -A / 2, 0, CZ)
    tr = CY - F / 2
    for x in (-41, 41):
        for z in (7, H - 7): p += (Pos(x, tr + 7, z) * Rot(90, 0, 0) * Cylinder(4.2, 10) & Pos(0, CY, 0) * b) - Pos(x, tr + 6, z) * Rot(90, 0, 0) * Cylinder(TORNILLO25 / 2, 12)
    return p

def tapa_cabeza():
    A, F, H = CAB
    p = Box(A - 4.6, H - 4.6, 2, align=Z0); p = fillet(p.edges().filter_by(Axis.Z), 6.7)
    for x in (-41, 41):
        for y in (-H / 2 + 7, H / 2 - 7): p -= cil(1.45, 9, x, y, -1)
    for i in range(-4, 5): p -= caja(3, 26, 9, i * 7, 6, -1)
    return p

def grapa():                                                    # sujeta la pantalla; imprime 4
    return caja(13, 7, 2.5) - (cil(1.45, 9, -3, 0, -1) + caja(4, 2.9, 9, -1, 0, -1))

def cuna_sensor():                                              # paso 21; imprime 2: abre los sensores 15 grados
    q = make_face(Polyline((0, 0), (14, 0), (14, 1 + 14 * sin(radians(15))), (0, 1), (0, 0)))
    p = Rot(90, 0, 0) * extrude(q, 20)
    return Pos(0, 20, 0) * p - caja(10.5, 11, 20, 7, 10, -1)

def brazo():                                                    # paso 22; imprime 2
    p = cil(10, 5) + caja(13, 46, 5, 0, -23) + cil(6.5, 5, 0, -46)
    p -= cil(3.3, 9, z=-1)
    p -= caja(1.7, 9, 9, 0, -11, -1) + caja(1.7, 5, 9, 0, 6.5, -1)
    return p

def bandeja_pi():                                               # paso 32: sobre 4 separadores M2,5 de 20 mm
    b = Box(123, 83, 2.5, align=Z0); p = fillet(b.edges().filter_by(Axis.Z), 8)
    for x in (-57, 57):
        for y in (-37, 37): p -= cil(1.45, 9, x, y, -1)
    for x in (-39, 19):                                          # Raspberry Pi 5: agujeros a 58 x 49 mm
        for y in (-24.5, 24.5): p -= cil(1.45, 9, x, y, -1)
    for x in (-24, 4): p -= caja(16, 36, 9, x, 0, -1)
    p -= caja(12, 50, 9, 40, 0, -1)                              # paso de cables
    return p

def estacion():                                                 # paso 29: se apoya en la pared, abierta por detrás
    p = caja(130, 46, 56) - caja(125.2, 46, 53.6, 0, -2.4 - 9, -.01)
    c = Pos(0, 23 + 82 - 11, -1)
    p += (Pos(0, 23 - 12, 0) * caja(130, 24, 56)) & (c * cil(84.4, 60, z=1))
    p = p - c * cil(82, 70)
    for a in (-104, -76): p -= c * Rot(0, 0, a) * caja(16, 9, 14, 84, 0, 27)    # ventanas de los contactos
    for x in (-45, 45): p -= agy(2.6, 60, x, 0, 34)                             # LED infrarrojos
    return p

PIEZAS = dict(bandeja_pi=bandeja_pi, estacion=estacion, cuna_sensor=cuna_sensor, base=base, tapa_motor=tapa_motor, cubierta=cubierta, columna=columna, cuerpo=cuerpo, tapa_cuerpo=tapa_cuerpo,
  cuello_fijo=cuello_fijo, plato_cuello=plato_cuello, tapon_servo=tapon_servo, cabeza=cabeza, tapa_cabeza=tapa_cabeza, grapa=grapa, brazo=brazo)

if __name__ == "__main__":
    os.makedirs("stl", exist_ok=True)
    for n, f in PIEZAS.items():
        p = f(); s = p.solids(); b = p.bounding_box().size
        export_stl(p, f"stl/{n}.stl", tolerance=.05, angular_tolerance=.2)
        print(f"{n:13s} solidos={len(s)} valido={p.is_valid} {b.X:.1f}x{b.Y:.1f}x{b.Z:.1f} mm  {p.volume/1000*1.24:.0f} g macizo")
