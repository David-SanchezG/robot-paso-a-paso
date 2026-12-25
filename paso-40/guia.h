// La Pi conduce con el mapa (paso 39). Ella dice hacia dónde; aquí se decide
// si se puede. Sin nada de Arduino, para probarlo en el ordenador.
#pragma once
#include <stdint.h>

const uint32_t GUIA_MAXIMO_MS = 600000;   // diez minutos y se acaba
const uint32_t GUIA_ORDEN_MS = 500;       // sin orden nueva: quieto

struct Guia {
  bool activa = false;
  uint32_t desde = 0;
  uint32_t ultimaOrden = 0;
};

inline void empezar(Guia &g, uint32_t ahora) {
  g.activa = true;
  g.desde = g.ultimaOrden = ahora;
}

inline bool caducada(const Guia &g, uint32_t ahora) {
  return ahora - g.desde >= GUIA_MAXIMO_MS;
}

inline bool ordenVieja(const Guia &g, uint32_t ahora) {
  return ahora - g.ultimaOrden >= GUIA_ORDEN_MS;
}

// Paso 40: una caricia corta para; una larga, además, apaga "decide solo"
const uint32_t CARICIA_LARGA_MS = 2000;

struct Solo {
  bool activo = false;        // apagado de fábrica y al encender
};

// Las órdenes del planificador van marcadas: apagado el modo, no valen
inline bool valeAuto(const Solo &s, bool ordenAuto) {
  return !ordenAuto || s.activo;
}

// Lo único que se acepta mientras conduce con el mapa
inline bool valeGuiando(const char *o, bool marchaGuiada) {
  const char *libres[] = {"parar", "explorar", "cabeza", "cara", "texto",
                          "volumen", "escucha"};
  if (marchaGuiada) return true;
  for (const char *x : libres) {
    const char *a = o, *b = x;
    while (*a && *a == *b) { a++; b++; }
    if (*a == *b) return true;
  }
  return false;
}
