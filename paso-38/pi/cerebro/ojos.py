"""Qué hay en la imagen. Una sola interfaz:

    mirar(imagen) -> [{"nombre": "taza", "confianza": 0.83,
                       "caja": (x0, y0, x1, y1)}, ...]

La caja va de 0 a 1, desde arriba a la izquierda de la imagen. Solo conoce
las 80 cosas del conjunto COCO, y se equivoca.
"""
import glob
import json
import os

MODELOS = "/usr/share/hailo-models/*yolov8*h10*.hef"
UMBRAL = 0.5          # confianza mínima para darlo por visto

# Las 80 clases de COCO, en su orden
NOMBRES = """persona|bicicleta|coche|moto|avión|autobús|tren|camión|barco
semáforo|boca de incendio|señal de stop|parquímetro|banco|pájaro|gato|perro
caballo|oveja|vaca|elefante|oso|cebra|jirafa|mochila|paraguas|bolso|corbata
maleta|disco volador|esquís|tabla de nieve|pelota|cometa|bate
guante de béisbol|monopatín|tabla de surf|raqueta|botella|copa|taza|tenedor
cuchillo|cuchara|cuenco|plátano|manzana|sándwich|naranja|brócoli|zanahoria
perrito caliente|pizza|rosquilla|tarta|silla|sofá|planta|cama|mesa|váter
televisor|portátil|ratón|mando|teclado|móvil|microondas|horno|tostadora
fregadero|nevera|libro|reloj|jarrón|tijeras|peluche|secador
cepillo de dientes""".replace("\n", "|").split("|")


class SinModelo(Exception):
    pass


def buscar_modelo(patron=MODELOS):
    """El nombre exacto cambia con las versiones: se elige por patrón."""
    dado = os.environ.get("CEREBRO_MODELO")
    if dado:
        return dado
    # Los de posturas o siluetas dan otra cosa: fuera
    valen = [m for m in sorted(glob.glob(patron))
             if not any(x in os.path.basename(m)
                        for x in ("pose", "seg", "obb"))]
    if not valen:
        raise SinModelo(
            f"no hay ningún modelo {patron}. Mira con "
            "'ls /usr/share/hailo-models', instala hailo-h10-all o indica "
            "tu archivo .hef para H10 en CEREBRO_MODELO")
    for tipo in ("yolov8s", "yolov8m", "yolov8n"):    # de equilibrado a ligero
        for m in valen:
            if tipo in os.path.basename(m):
                return m
    return valen[0]


def extraer(salida, umbral=UMBRAL):
    """Traduce la salida del modelo: por cada clase, sus detecciones como
    [y0, x0, y1, x1, confianza], de 0 a 1."""
    if len(salida) != len(NOMBRES):
        raise ValueError(f"el modelo da {len(salida)} clases, no 80")
    cosas = []
    for nombre, detecciones in zip(NOMBRES, salida):
        for d in detecciones:
            confianza = float(d[4])
            if confianza < umbral:
                continue
            y0, x0, y1, x1 = (min(1.0, max(0.0, float(v))) for v in d[:4])
            cosas.append({"nombre": nombre, "confianza": confianza,
                          "caja": (x0, y0, x1, y1)})
    return sorted(cosas, key=lambda c: -c["confianza"])


class OjosHailo:
    """El chip Hailo-10H de la AI HAT+ 2, con el módulo de Picamera2."""

    def __init__(self):
        self.ruta = buscar_modelo()
        self.hailo = None
        self._abrir()
        alto, ancho, _ = self.hailo.get_input_shape()
        self.tamano = (ancho, alto)
        print("Modelo:", self.ruta)

    def _abrir(self):
        from picamera2.devices import Hailo
        self.hailo = Hailo(self.ruta)

    def soltar(self):
        """Deja el chip libre (paso 38: mientras piensa el modelo)."""
        if self.hailo:
            self.hailo.close()
            self.hailo = None

    def mirar(self, imagen):
        if self.hailo is None:
            self._abrir()
        return extraer(self.hailo.run(imagen))


class OjosFalsos:
    """Para las pruebas: ve lo que diga un archivo JSON."""

    tamano = (640, 640)

    def soltar(self):
        pass

    def mirar(self, imagen):
        try:
            with open(os.environ.get("CEREBRO_OJOS_GUION", "")) as f:
                return json.load(f)
        except (OSError, ValueError):
            return []


def crear_ojos():
    """Devuelve None si no se puede: el robot sigue sin reconocer."""
    if os.environ.get("CEREBRO_OJOS") == "falsos":
        return OjosFalsos()
    try:
        return OjosHailo()
    except Exception as e:
        print("Sin reconocimiento:", e)
        return None
