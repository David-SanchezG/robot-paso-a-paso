"""Qué hacer ahora (paso 40). Sin aparatos: entra el estado, sale una acción.

Primero, reglas que no se discuten. Entre lo que quede permitido, el modelo
de lenguaje elige por su nombre; si dice otra cosa, tarda o falla, decide
una regla. El modelo nunca ve ni manda velocidades.
"""
import re
import unicodedata

ACCIONES = {
    "descansar": "quedarte quieto",
    "saludar": "saludar a quien está",
    "pasear": "dar una vuelta por la zona del mapa",
    "buscar": "buscar a alguien",
    "seguir": "seguir a la persona que ves",
    "charlar": "decir algo",
    "contar": "contar algo que has visto",
    "volver": "volver a la base",
}
MUEVEN = ("pasear", "buscar", "seguir")
VOLVER_V = 7.2            # muy por encima de los 6,6 V del apagado
NOCHE, DIA = 22, 8
PASEO_HORA_S = 600        # diez minutos de paseo por hora
MINIMO_PASEO_S = 20
NADIE_S = 600             # sin ver a nadie, no se mueve
OSCURO_LUX = 5
CADA_SALUDO_S = 600
CADA_CHARLA_S = 300


def es_noche(hora):
    """Sin hora conocida, se calla como si fuera de noche."""
    try:
        h = int(hora.split(":")[0])
    except (AttributeError, ValueError):
        return True
    return h >= NOCHE or h < DIA


def permitidas(e):
    """(lista de acciones permitidas, motivo si manda una regla)."""
    puede_volver = not e["en_base"] and e["localizado"]
    a_casa = (["volver"] if puede_volver else ["descansar"])
    if e["cogido"]:
        return ["descansar"], "me han cogido"
    bat = e["bat"]
    if not bat:
        return ["descansar"], "no sé cuánta batería queda"
    if bat <= VOLVER_V and not e["en_base"]:
        return a_casa, "poca batería"
    if e["orden"] == "parar":
        return ["descansar"], "me lo han pedido"
    if e["orden"] == "casa":
        return a_casa, "me lo han pedido"
    if es_noche(e["hora"]):
        return a_casa, "es de noche"
    if e["sin_nadie_s"] >= NADIE_S:
        return a_casa, "no veo a nadie"
    queda = PASEO_HORA_S - e["paseo_s"]
    if queda < MINIMO_PASEO_S and puede_volver:
        return ["volver"], "diez minutos de paseo en esta hora"

    vale = ["descansar"]
    quieto = (e["en_base"] or not e["localizado"] or bat <= VOLVER_V + 0.2
              or e["lux"] < OSCURO_LUX or queda < MINIMO_PASEO_S)
    if e["alguien"]:
        if e["desde_saludo_s"] >= CADA_SALUDO_S:
            vale.append("saludar")
        if e["desde_charla_s"] >= CADA_CHARLA_S:
            vale.append("charlar")
            if e["ve"]:
                vale.append("contar")
        if not quieto:
            vale.append("pasear")
            if "persona" in e["ve"]:
                vale.append("seguir")
    elif not quieto:
        vale.append("buscar")
    if puede_volver:
        vale.append("volver")
    return vale, None


def regla(e, vale):
    """Cuando no decide el modelo."""
    if "saludar" in vale:
        return "saludar", "hay alguien"
    if "pasear" in vale and e["sin_hacer_s"] >= 300:
        return "pasear", "llevo un rato sin moverme"
    if "buscar" in vale and e["sin_hacer_s"] >= 120:
        return "buscar", "no veo a nadie"
    return "descansar", "nada que hacer"


def mensajes(e, vale):
    estado = (f"hora {e['hora']}; batería {e['bat']:.1f} V; "
              f"{'hay alguien' if e['alguien'] else 'no hay nadie'}; "
              f"ves {', '.join(e['ve']) or 'nada'}; "
              f"has oído «{e['oido'] or 'nada'}»; llevas "
              f"{int(e['sin_hacer_s'] // 60)} minutos sin hacer nada")
    opciones = "; ".join(f"{n} ({ACCIONES[n]})" for n in vale)
    return [{"role": "system", "content":
             "Eres un robot de mesa. Elige UNA opción de la lista y contesta "
             "en una sola línea, así: nombre: motivo corto. Sin nada más."},
            {"role": "user",
             "content": f"Estado: {estado}. Opciones: {opciones}."}]


def interpretar(texto, vale):
    """(acción, motivo) solo si la respuesta es limpia; si no, None."""
    if not isinstance(texto, str):
        return None
    lineas = [t.strip() for t in texto.strip().splitlines() if t.strip()]
    if len(lineas) != 1:
        return None
    m = re.fullmatch(r"([^\W\d_]+)\s*(?:[:\-,.]\s*(.*))?", lineas[0])
    if not m:
        return None
    nombre = unicodedata.normalize("NFKD", m.group(1).lower())
    nombre = "".join(c for c in nombre if not unicodedata.combining(c))
    if nombre not in vale:
        return None
    motivo = re.sub(r"[^\w\s.,;:¿?¡!%'-]", " ", m.group(2) or "")
    return nombre, " ".join(motivo.split())[:80] or "sin motivo"


class Planificador:
    """elegir() puede tardar: se llama en un hilo aparte."""

    def __init__(self, completar, limite=8.0):
        self.completar = completar          # (mensajes, límite) -> texto
        self.limite = limite

    def elegir(self, e):
        """(acción, motivo, quién)."""
        vale, motivo = permitidas(e)
        if motivo or len(vale) == 1:
            return vale[0], motivo or "no puedo otra cosa", "regla"
        try:
            r = interpretar(self.completar(mensajes(e, vale), self.limite),
                            vale)
        except Exception as error:      # nada del modelo puede tumbar esto
            print("El modelo falla:", type(error).__name__, error)
            r = None
        if r:
            return (*r, "modelo")
        return (*regla(e, vale), "reserva")
