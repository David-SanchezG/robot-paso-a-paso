"""Qué hace el robot con lo que ve: sorpresa y nombre de lo nuevo."""
import unicodedata

VECES = 3            # miradas seguidas para creérselo
OLVIDO_S = 5         # sin verlo este tiempo, vuelve a ser nuevo
SORPRESA_S = 1.5     # cara antes del texto (el texto tapa los ojos)
TEXTO_S = 3          # lo que la ESP32 lo deja en la pantalla
LARGO = 20           # letras que admite la orden "texto"


def sin_tildes(texto):
    """La pantalla solo tiene letras sencillas."""
    return unicodedata.normalize("NFKD", texto).encode(
        "ascii", "ignore").decode()


def frase(nombres):
    """Los que quepan, separados por comas."""
    texto = ""
    for nombre in map(sin_tildes, nombres):
        junto = f"{texto}, {nombre}" if texto else nombre
        if len(junto) > LARGO:
            break
        texto = junto
    return texto


class Narrador:
    def __init__(self):
        self.rachas = {}       # nombre -> miradas seguidas
        self.conocidas = {}    # nombre -> última vez visto
        self.nuevas = []
        self.paso = None       # None, "sorpresa" o "texto"
        self.desde = 0.0

    def ver(self, ahora, cosas):
        """Devuelve las órdenes para la ESP32."""
        vistas = list(dict.fromkeys(c["nombre"] for c in cosas))
        self.rachas = {n: self.rachas.get(n, 0) + 1 for n in vistas}
        for n in [n for n, t in self.conocidas.items()
                  if ahora - t > OLVIDO_S]:
            del self.conocidas[n]
        for n in vistas:
            if n in self.conocidas:
                self.conocidas[n] = ahora
            elif self.rachas[n] >= VECES:
                self.conocidas[n] = ahora
                self.nuevas.append(n)
                print("Veo:", ", ".join(
                    f"{c['nombre']} {c['confianza']:.2f}" for c in cosas))
        if self.paso is None and self.nuevas:
            self.paso, self.desde = "sorpresa", ahora
            return [{"o": "cara", "v": "sorpresa"}]
        if self.paso == "sorpresa" and ahora - self.desde >= SORPRESA_S:
            self.paso, self.desde = "texto", ahora
            texto, self.nuevas = frase(self.nuevas), []
            return [{"o": "texto", "s": texto}]
        if self.paso == "texto" and ahora - self.desde >= TEXTO_S:
            self.paso = None
            if not self.nuevas:
                return [{"o": "cara", "v": "normal"}]
        return []

    def olvidar(self):
        """Cámara apagada: empieza de cero y quita la cara de sorpresa."""
        ordenes = [{"o": "cara", "v": "normal"}] if self.paso else []
        self.__init__()
        return ordenes
