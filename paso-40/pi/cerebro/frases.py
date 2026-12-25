"""Lo que dice el robot, con variantes para no repetirse."""
import random

FRASES = {
    "baila": ["Mira cómo bailo.", "Allá voy con mi baile.",
              "Música no tengo, pero ganas sí."],
    "saluda": ["¡Hola! Encantado.", "Hola, ¿qué tal?", "¡Muy buenas!"],
    "dormir": ["Vale, me echo un sueño.", "Buenas noches.",
               "Cierro los ojos un rato."],
    "hora": ["Son las {}.", "Ahora mismo son las {}.", "El reloj dice las {}."],
    "hora_una": ["Es la {}.", "Ahora mismo es la {}."],
    "sin_hora": ["No sé qué hora es.", "Aún no tengo la hora puesta."],
    "temperatura": ["Hace {} grados.", "Aquí estamos a {} grados.",
                    "Mi sensor marca {} grados."],
    "sin_temperatura": ["No tengo sensor de temperatura.",
                        "No puedo medir la temperatura."],
    "nombre": ["Me llamo {}.", "Soy {}, tu robot.", "Mi nombre es {}."],
    "veo": ["Veo {}.", "Delante tengo {}.", "Me parece que veo {}."],
    "nada": ["No veo nada que conozca.", "Ahora no reconozco nada."],
    "a_oscuras": ["Tengo la cámara apagada.",
                  "Con la cámara apagada no veo."],
    "volumen": ["Volumen {}.", "Vale, volumen {}.", "Ahora en el {}."],
    "maximo": ["Ya estoy al máximo.", "Más alto no puedo."],
    "minimo": ["Ya estoy al mínimo.", "Más bajo no puedo."],
    "sin_respuesta": ["Ahora no se me ocurre nada.",
                      "No he podido pensarlo. Prueba otra vez."],
    "no_puedo": ["No puedo. {}.", "Ahora no puedo. {}.",
                 "Imposible ahora. {}."],
}
# Cosas de COCO que en español llevan "una"
FEMENINAS = {"persona", "bicicleta", "moto", "boca de incendio", "señal de stop",
             "oveja", "vaca", "cebra", "jirafa", "mochila", "corbata", "maleta",
             "tabla de nieve", "pelota", "cometa", "tabla de surf", "raqueta",
             "botella", "copa", "taza", "cuchara", "manzana", "naranja",
             "zanahoria", "pizza", "rosquilla", "tarta", "silla", "planta",
             "cama", "mesa", "nevera", "tostadora"}

_ultima = {}


def frase(clave, *valores):
    """Una al azar, distinta de la anterior de la misma clase."""
    posibles = [f for f in FRASES[clave] if f != _ultima.get(clave)]
    elegida = random.choice(posibles or FRASES[clave])
    _ultima[clave] = elegida
    return elegida.format(*valores)


def lista(nombres):
    """"una persona, una taza y un teclado"."""
    con = [("una " if n in FEMENINAS else "un ") + n for n in nombres]
    return con[0] if len(con) == 1 else ", ".join(con[:-1]) + " y " + con[-1]


def hora(hhmm):
    """De "13:05" a la frase."""
    h, m = map(int, hhmm.split(":"))
    h = h % 12 or 12
    texto = "una" if h == 1 else str(h)
    if m:
        texto += f" y {m}"
    return frase("hora_una" if h == 1 else "hora", texto)
