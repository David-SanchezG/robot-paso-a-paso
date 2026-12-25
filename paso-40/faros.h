// Distingue los dos faros de la base (paso 29). Sin nada de Arduino,
// para poder probarlo en el ordenador.
#pragma once
#include <stdint.h>

// El izquierdo repite cada 1200 us y el derecho cada 1800 us
const uint32_t FARO_I_MIN_US = 950, FARO_I_MAX_US = 1450;
const uint32_t FARO_D_MIN_US = 1550, FARO_D_MAX_US = 2050;
const uint32_t FARO_REBOTE_US = 400;     // un flanco tan seguido es ruido

enum { FARO_NINGUNO = 0, FARO_IZQUIERDO = 1, FARO_DERECHO = 2 };

struct Receptor {
  uint32_t anterior;     // hora del último flanco de bajada
  uint8_t previo;        // lo que parecía el intervalo anterior
};

// Se llama en cada flanco de bajada. Solo da un faro cuando coinciden
// dos intervalos seguidos. Siempre dentro de quien lo llama (interrupción)
__attribute__((always_inline))
inline int flancoFaro(Receptor &r, uint32_t us) {
  uint32_t dt = us - r.anterior;
  if (dt < FARO_REBOTE_US) return FARO_NINGUNO;
  r.anterior = us;
  int faro = FARO_NINGUNO;
  if (dt >= FARO_I_MIN_US && dt <= FARO_I_MAX_US) faro = FARO_IZQUIERDO;
  else if (dt >= FARO_D_MIN_US && dt <= FARO_D_MAX_US) faro = FARO_DERECHO;
  int visto = (faro == r.previo) ? faro : FARO_NINGUNO;
  r.previo = faro;
  return visto;
}
