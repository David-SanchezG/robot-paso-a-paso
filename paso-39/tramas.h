// Tramas entre el ESP32 y la Raspberry Pi (ver PROTOCOLO.md).
// Sin nada de Arduino, para probarlo en el ordenador.
#pragma once
#include <stdint.h>
#include <stddef.h>
#include <string.h>

const uint8_t CABECERA_1 = 0xA5, CABECERA_2 = 0x5A;
const size_t TRAMA_MAX = 1024;               // datos como mucho
const size_t TRAMA_SOBRA = 7;                // cabecera, tipo, largo y CRC
const uint32_t TRAMA_CADUCA_MS = 100;        // una trama a medias no espera más
const uint32_t PI_CALLADA_MS = 500;          // sin Pi: motores parados

// ¿Lleva la Pi demasiado tiempo sin decir nada?
inline bool piCallada(uint32_t ahora, uint32_t ultima) {
  return ahora - ultima >= PI_CALLADA_MS;
}

// CRC-16/CCITT-FALSE: polinomio 0x1021, empieza en 0xFFFF, sin invertir
inline uint16_t crc16(const uint8_t *d, size_t n) {
  uint16_t crc = 0xFFFF;
  for (size_t i = 0; i < n; i++) {
    crc ^= (uint16_t)d[i] << 8;
    for (int b = 0; b < 8; b++) {
      crc = (crc & 0x8000) ? (crc << 1) ^ 0x1021 : crc << 1;
    }
  }
  return crc;
}

// Escribe la trama en salida (hace falta n + 7). Devuelve su largo, o 0
inline size_t montarTrama(uint8_t tipo, const uint8_t *datos, size_t n,
                          uint8_t *salida) {
  if (n > TRAMA_MAX) return 0;
  salida[0] = CABECERA_1;
  salida[1] = CABECERA_2;
  salida[2] = tipo;
  salida[3] = n & 0xFF;
  salida[4] = n >> 8;
  if (n) memcpy(salida + 5, datos, n);
  uint16_t crc = crc16(salida + 2, n + 3);
  salida[5 + n] = crc & 0xFF;
  salida[6 + n] = crc >> 8;
  return n + TRAMA_SOBRA;
}

// Recibe bytes sueltos y entrega tramas enteras. Ante basura o un CRC
// malo tira un solo byte y vuelve a buscar, así no pierde la siguiente
struct Analizador {
  uint8_t bufer[TRAMA_MAX + TRAMA_SOBRA];
  size_t n = 0;
  uint32_t tiradas = 0;        // bytes descartados por malos
  uint32_t avance = 0;         // cambia cada vez que se vacía algo

  void quitar(size_t k) {
    memmove(bufer, bufer + k, n - k);
    n -= k;
    avance++;
  }

  // alLlegar(tipo, datos, largo)
  template <class F> void procesar(F alLlegar) {
    for (;;) {
      if (n >= 1 && bufer[0] != CABECERA_1) { tiradas++; quitar(1); continue; }
      if (n >= 2 && bufer[1] != CABECERA_2) { tiradas++; quitar(1); continue; }
      if (n < 5) return;
      size_t largo = bufer[3] | (size_t)bufer[4] << 8;
      if (largo > TRAMA_MAX) { tiradas++; quitar(1); continue; }
      if (n < largo + TRAMA_SOBRA) return;
      uint16_t crc = bufer[5 + largo] | (uint16_t)bufer[6 + largo] << 8;
      if (crc != crc16(bufer + 2, largo + 3)) { tiradas++; quitar(1); continue; }
      alLlegar(bufer[2], bufer + 5, largo);
      quitar(largo + TRAMA_SOBRA);
    }
  }

  template <class F> void meter(const uint8_t *d, size_t k, F alLlegar) {
    for (size_t i = 0; i < k; i++) {
      bufer[n++] = d[i];       // procesar nunca deja el búfer lleno
      procesar(alLlegar);
    }
  }

  // Lo pendiente no llega: se tira su primer byte y se mira el resto
  template <class F> void caducar(F alLlegar) {
    if (n == 0) return;
    tiradas++;
    quitar(1);
    procesar(alLlegar);
  }
};
