// Las reglas de seguimiento de la ESP32, en el ordenador
#include <cstdio>
#include "../../seguir.h"

static int fallos = 0;
static void comprobar(bool bien, const char *que) {
  if (!bien) {
    printf("  MAL %s\n", que);
    fallos++;
  }
}

int main() {
  EstadoSeguir e;
  empezar(e, 0xFFFFFF00u);                // el reloj da la vuelta
  uint32_t t0 = 0xFFFFFF00u;
  comprobar(!caducado(e, t0 + SEGUIR_MAXIMO_MS - 1)
            && caducado(e, t0 + SEGUIR_MAXIMO_MS), "cinco minutos");
  comprobar(!ordenVieja(e, t0 + 499) && ordenVieja(e, t0 + 500),
            "medio segundo sin orden");
  comprobar(avanceSeguro(150, 2000, 2000, 2000) == 150, "libre");
  comprobar(avanceSeguro(150, 599, 2000, 2000) == 0
            && avanceSeguro(150, 2000, 599, 2000) == 0
            && avanceSeguro(150, 2000, 2000, 599) == 0, "cerca: no avanza");
  printf("Seguir (placa): %d fallos\n", fallos);
  return fallos != 0;
}
