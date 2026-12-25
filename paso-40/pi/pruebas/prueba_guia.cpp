// Las reglas de la placa para conducir con el mapa
#include <cstdio>
#include "../../guia.h"

int fallos = 0;
void comprobar(bool bien, const char *que) {
  printf("  %s %s\n", bien ? "OK " : "MAL", que);
  if (!bien) fallos++;
}

int main() {
  Guia g;
  comprobar(!g.activa, "apagada al arrancar");
  empezar(g, 1000);
  comprobar(g.activa && !ordenVieja(g, 1499) && ordenVieja(g, 1500),
            "sin orden en 500 ms, quieto");
  comprobar(!caducada(g, 600999) && caducada(g, 601000), "diez minutos");
  comprobar(valeGuiando("marcha", true) && !valeGuiando("marcha", false),
            "solo marchas con la marca");
  comprobar(valeGuiando("parar", false) && !valeGuiando("avanzar", false)
            && !valeGuiando("gesto", false) && !valeGuiando("par", false),
            "lista cerrada");
  Solo s;
  comprobar(!s.activo && !valeAuto(s, true) && valeAuto(s, false),
            "decide solo: apagado de fábrica y sin órdenes automáticas");
  s.activo = true;
  comprobar(valeAuto(s, true), "encendido, valen");
  printf("Guía: %d fallos\n", fallos);
  return fallos ? 1 : 0;
}
