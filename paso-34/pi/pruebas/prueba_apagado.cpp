// La decisión de apagado de la ESP32, en el ordenador
#include <cstdio>
#include "../../apagado.h"

static int fallos = 0;
static void comprobar(bool bien, const char *que) {
  if (!bien) {
    printf("  MAL %s\n", que);
    fallos++;
  }
}

int main() {
  EstadoApagado e;
  pedir(e, 1000);
  comprobar(segundosRestantes(e, 1000) == 20, "la cuenta sale al pedirlo: 20");
  avanzar(e, 2000, true, 100, true);
  comprobar(e.fase == PIDIENDO && segundosRestantes(e, 2000) == 19, "cuenta");
  avanzar(e, 6000, true, PI_SILENCIO_MS, true);
  comprobar(e.fase == ESPERANDO && segundosRestantes(e, 6000) == 15,
            "callar no reinicia la cuenta");
  avanzar(e, 1000 + CUENTA_APAGAR_MS - 1, true, 9000, true);
  comprobar(e.fase == ESPERANDO
            && segundosRestantes(e, 1000 + CUENTA_APAGAR_MS - 1) == 1, "uno");
  avanzar(e, 1000 + CUENTA_APAGAR_MS, true, 9000, true);
  comprobar(e.fase == YA_PUEDES
            && segundosRestantes(e, 1000 + CUENTA_APAGAR_MS) == 0,
            "a cero: ya se puede cortar");
  avanzar(e, 40000, true, 100, false);
  comprobar(e.fase == ENCENDIDO, "vuelve a latir");

  e = EstadoApagado();
  pedir(e, 0);
  avanzar(e, CUENTA_APAGAR_MS, true, 100, false);
  comprobar(e.fase == NO_RESPONDE, "sigue latiendo a cero: no cortar");
  avanzar(e, 30000, true, 4000, true);
  comprobar(e.fase == ESPERANDO && segundosRestantes(e, 30000) == 20,
            "se calla tarde: cuenta otra vez");

  e = EstadoApagado();
  pedir(e, 0);
  avanzar(e, 5000, true, 4000, false);
  comprobar(e.fase == MIRA_LA_PI, "calla sin confirmar");

  e = EstadoApagado();
  pedir(e, 0);
  avanzar(e, 100, false, 0, false);
  comprobar(e.fase == MIRA_LA_PI, "nunca latió: no asegura nada");

  e = EstadoApagado();                    // el reloj de la placa da la vuelta
  pedir(e, 0xFFFFF000u);
  avanzar(e, 0xFFFFF000u + CUENTA_APAGAR_MS, true, 5000, true);
  comprobar(e.fase == YA_PUEDES, "desbordamiento de millis");

  comprobar(subtensionAhora(0x50005) && huboSubtension(0x50000)
            && !subtensionAhora(0x50000) && !huboSubtension(0),
            "bits de get_throttled");
  printf("Apagado: %d fallos\n", fallos);
  return fallos != 0;
}
