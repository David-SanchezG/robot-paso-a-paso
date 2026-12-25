// Sensores de suelo del paso 27. Aquí solo está la decisión, sin nada de
// Arduino, para poder probarla en el ordenador.
#pragma once
#include <stdint.h>

// Un bit por sensor: GPA0, GPA1 y GPA2 del MCP23017
const uint8_t SUELO_IZQ = 1, SUELO_CENTRO = 2, SUELO_DER = 4;
const uint8_t SUELO_TODOS = 7;

const float RETIRADA_MM = 50;           // lo que desanda, como mucho
const float APARTARSE_GRADOS = 120;     // si ha fallado un lado
const float MEDIA_VUELTA_GRADOS = 150;  // si ha fallado el centro

// Qué sensores NO ven suelo. nivelSuelo es lo que da DO cuando lo ve
inline uint8_t sueloQueFalta(uint8_t puerto, int nivelSuelo) {
  return (nivelSuelo ? ~puerto : puerto) & SUELO_TODOS;
}

// ¿Hay que cortar los motores? Si el expansor calla, siempre.
// "tolerados": los que ya faltaban al empezar a desandar
inline bool hayQueCortar(bool contesta, uint8_t faltan, uint8_t tolerados) {
  return !contesta || (faltan & ~tolerados) != 0;
}

struct Retirada {
  bool levantado;       // los tres sin suelo: quieto
  float atrasMm;        // solo camino recién hecho
  float giroGrados;     // positivo, a la derecha
};

// rastroMm: lo avanzado en línea recta hasta aquí. azar: para desempatar
inline Retirada decidirRetirada(uint8_t faltan, float rastroMm, bool azar) {
  Retirada r = {false, 0, 0};
  if ((faltan & SUELO_TODOS) == SUELO_TODOS) {
    r.levantado = true;
    return r;
  }
  r.atrasMm = rastroMm < 0 ? 0 : (rastroMm > RETIRADA_MM ? RETIRADA_MM : rastroMm);
  bool izq = faltan & SUELO_IZQ, der = faltan & SUELO_DER;
  if (izq && !der) r.giroGrados = APARTARSE_GRADOS;          // a la derecha
  else if (der && !izq) r.giroGrados = -APARTARSE_GRADOS;    // a la izquierda
  else r.giroGrados = azar ? MEDIA_VUELTA_GRADOS : -MEDIA_VUELTA_GRADOS;
  return r;
}
