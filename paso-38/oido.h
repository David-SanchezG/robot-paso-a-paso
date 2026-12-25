// El audio del micrófono que va a la Raspberry Pi (paso 36).
// Sin nada de Arduino, para probarlo en el ordenador.
#pragma once
#include <stdint.h>
#include <stddef.h>

const size_t AUDIO_MUESTRAS = 480;          // 30 ms: 960 bytes por trama

// Solo sale audio si está activado, la Pi lo espera y el robot no suena
inline bool puedeOir(bool activado, bool piViva, bool piEscucha,
                     bool sonando, uint32_t desdeSonido, uint32_t eco) {
  return activado && piViva && piEscucha && !sonando && desdeSonido >= eco;
}

// Junta trozos pequeños en tramas de tamaño fijo
struct Empaquetador {
  int16_t muestras[AUDIO_MUESTRAS];
  size_t n = 0;

  void vaciar() { n = 0; }

  // enviar(datos, bytes)
  template <class F> void meter(const int16_t *d, size_t k, F enviar) {
    for (size_t i = 0; i < k; i++) {
      muestras[n++] = d[i];
      if (n == AUDIO_MUESTRAS) {
        enviar((const uint8_t *)muestras, n * sizeof(int16_t));
        n = 0;
      }
    }
  }
};
