// Gestos del paso 23. Un gesto es una lista de posturas con su hora,
// como los dibujos animados. En cada hora se mueven 2 servos como mucho.
#pragma once
#include "servos.h"

struct Fotograma {
  uint16_t ms;          // desde que empieza el gesto
  uint8_t canal;        // CABEZA, INCLINA, BRAZO_IZQ o BRAZO_DER
  int16_t angulo;
};

const Fotograma F_SALUDO[] = {
  {0, BRAZO_IZQ, 110}, {1600, BRAZO_IZQ, 70}, {2500, BRAZO_IZQ, 110},
  {3400, BRAZO_IZQ, 70}, {4300, BRAZO_IZQ, 0}
};
const Fotograma F_SI[] = {
  {0, INCLINA, -15}, {700, INCLINA, 8}, {1400, INCLINA, -15},
  {2100, INCLINA, 8}, {2800, INCLINA, 0}
};
const Fotograma F_NO[] = {
  {0, CABEZA, -25}, {800, CABEZA, 25}, {1800, CABEZA, -25},
  {2800, CABEZA, 25}, {3800, CABEZA, 0}
};
const Fotograma F_BAILE[] = {
  {0, BRAZO_IZQ, 100}, {0, BRAZO_DER, 30},
  {1500, BRAZO_IZQ, 30}, {1500, BRAZO_DER, 100},
  {3000, BRAZO_IZQ, 100}, {3000, BRAZO_DER, 30},
  {4500, BRAZO_IZQ, 0}, {4500, BRAZO_DER, 0},
  {5900, CABEZA, -25}, {5900, INCLINA, 10},
  {6800, CABEZA, 25}, {6800, INCLINA, -10},
  {7800, CABEZA, 0}, {7800, INCLINA, 0}
};
const Fotograma F_SUSTO[] = {
  {0, BRAZO_IZQ, 90}, {0, BRAZO_DER, 90}, {1000, INCLINA, 18},
  {2200, BRAZO_IZQ, 0}, {2200, BRAZO_DER, 0}, {3200, INCLINA, 0}
};

struct Gesto {
  const char *nombre;
  const Fotograma *fotogramas;
  int total;
  uint16_t duracion;    // ms
  int cara;
  int sonido;
  int prioridad;        // solo uno mayor interrumpe
};

#define F(lista) lista, (int)(sizeof(lista) / sizeof(lista[0]))
enum { G_SALUDO, G_SI, G_NO, G_BAILE, G_SUSTO, TOTAL_GESTOS };
const Gesto GESTOS[TOTAL_GESTOS] = {
  { "saludo", F(F_SALUDO), 5500, FELIZ,    SALUDO,  1 },
  { "si",     F(F_SI),     3200, FELIZ,    CARICIA, 2 },
  { "no",     F(F_NO),     4600, ENFADADO, NEGAR,   2 },
  { "baile",  F(F_BAILE),  8800, FELIZ,    BAILE,   1 },
  { "susto",  F(F_SUSTO),  3900, SORPRESA, SUSTO,   3 }
};
#undef F
