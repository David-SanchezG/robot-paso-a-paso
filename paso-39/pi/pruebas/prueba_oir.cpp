// Cuándo sale el audio y cómo se empaqueta, en el ordenador
#include <cstdio>
#include <vector>
#include "../../oido.h"

int main() {
  int fallos = 0;
  auto comprobar = [&](bool bien, const char *que) {
    printf("  %s %s\n", bien ? "OK " : "MAL", que);
    fallos += !bien;
  };
  comprobar(puedeOir(true, true, true, false, 1000, 150), "todo en orden: oye");
  comprobar(!puedeOir(false, true, true, false, 1000, 150), "sin activar, nada");
  comprobar(!puedeOir(true, false, true, false, 1000, 150), "sin Pi, nada");
  comprobar(!puedeOir(true, true, false, false, 1000, 150), "Pi no lista, nada");
  comprobar(!puedeOir(true, true, true, true, 1000, 150), "sonando, nada");
  comprobar(!puedeOir(true, true, true, false, 100, 150), "ni con el eco");

  Empaquetador e;
  std::vector<int16_t> fuera;
  size_t tramas = 0;
  auto enviar = [&](const uint8_t *d, size_t n) {
    tramas++;
    const int16_t *m = (const int16_t *)d;
    fuera.insert(fuera.end(), m, m + n / 2);
  };
  int16_t bloque[160];
  int v = 0;
  for (int b = 0; b < 100; b++) {
    for (int i = 0; i < 160; i++) bloque[i] = v++;
    e.meter(bloque, 160, enviar);
  }
  bool igual = fuera.size() == 15840;
  for (size_t i = 0; i < fuera.size(); i++) igual &= fuera[i] == (int16_t)i;
  comprobar(tramas == 33 && igual, "33 tramas de 960 bytes, sin huecos");
  return fallos != 0;
}
