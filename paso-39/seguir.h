// Seguir a una persona (paso 35). La Pi mira y pide; aquí se decide si es
// seguro. Sin nada de Arduino, para probarlo en el ordenador.
#pragma once
#include <stdint.h>

const uint32_t SEGUIR_MAXIMO_MS = 300000;   // cinco minutos y se acaba
const uint32_t SEGUIR_ORDEN_MS = 500;       // sin orden nueva: quieto
const int SEGUIR_CERCA_MM = 600;            // más cerca, no avanza

struct EstadoSeguir {
  bool activo = false;
  uint32_t desde = 0;
  uint32_t ultimaOrden = 0;        // última orden de marcha
  float v = 0, w = 0;              // lo que pidió
};

inline void empezar(EstadoSeguir &e, uint32_t ahora) {
  e.activo = true;
  e.desde = e.ultimaOrden = ahora;
  e.v = e.w = 0;
}

inline bool caducado(const EstadoSeguir &e, uint32_t ahora) {
  return ahora - e.desde >= SEGUIR_MAXIMO_MS;
}

inline bool ordenVieja(const EstadoSeguir &e, uint32_t ahora) {
  return ahora - e.ultimaOrden >= SEGUIR_ORDEN_MS;
}

// Con cualquier sensor de distancia a menos de 60 cm, solo puede girar
inline float avanceSeguro(float v, int izq, int der, int bajo) {
  if (izq < SEGUIR_CERCA_MM || der < SEGUIR_CERCA_MM
      || bajo < SEGUIR_CERCA_MM) return 0;
  return v;
}
