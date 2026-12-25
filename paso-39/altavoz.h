// La voz que llega de la Raspberry Pi (paso 37): un búfer entre el USB y
// el amplificador. Sin nada de Arduino, para probarlo en el ordenador.
// Cada trama 'S': turno, banderas (1 última, 2 primera) y PCM de 16 kHz.
#pragma once
#include <stdint.h>
#include <stddef.h>
#include <string.h>

const size_t ALTAVOZ_BUFER = 8000;         // muestras: medio segundo
const size_t ALTAVOZ_ARRANQUE = 2400;      // 150 ms guardados antes de sonar
const uint32_t ALTAVOZ_CADUCA_MS = 1000;   // la Pi ha callado a medias

enum EstadoHabla { HABLA_SUENA = 0, HABLA_FIN = 1, HABLA_CORTE = 2 };

struct Altavoz {
  int16_t bufer[ALTAVOZ_BUFER];
  size_t principio = 0, n = 0;
  uint8_t turno = 0, estado = HABLA_FIN;
  bool activo = false, ultima = false, arrancado = false;
  uint32_t consumidas = 0, ultimaTrama = 0;
  uint32_t huecos = 0, perdidas = 0;       // para las pruebas

  bool recibir(const uint8_t *d, size_t largo, uint32_t ahora) {
    if (largo < 2 || (largo - 2) % 2 != 0) return false;
    if (d[1] & 2) {                        // frase nueva
      turno = d[0];
      principio = n = 0;
      consumidas = 0;
      activo = true;
      ultima = arrancado = false;
      estado = HABLA_SUENA;
    } else if (!activo || d[0] != turno) {
      return false;                        // restos de una frase cortada
    }
    ultimaTrama = ahora;
    for (size_t i = 2; i + 1 < largo; i += 2) {
      if (n == ALTAVOZ_BUFER) { perdidas++; continue; }
      bufer[(principio + n) % ALTAVOZ_BUFER] =
        (int16_t)(d[i] | (uint16_t)d[i + 1] << 8);
      n++;
    }
    if (d[1] & 1) ultima = true;
    return true;
  }

  // Hasta max muestras para el amplificador; 0 si aún no toca
  size_t sacar(int16_t *salida, size_t max, uint32_t ahora) {
    if (!activo) return 0;
    bool caducada = !ultima && ahora - ultimaTrama >= ALTAVOZ_CADUCA_MS;
    if (!arrancado) {
      if (n < ALTAVOZ_ARRANQUE && !ultima && !caducada) return 0;
      arrancado = true;
    }
    size_t k = n < max ? n : max;
    for (size_t i = 0; i < k; i++) {
      salida[i] = bufer[principio];
      principio = (principio + 1) % ALTAVOZ_BUFER;
    }
    n -= k;
    consumidas += k;
    if (n == 0 && (ultima || caducada)) {
      activo = false;
      estado = HABLA_FIN;
    } else if (k < max && !ultima) {
      huecos++;                            // se ha quedado sin sonido
    }
    return k;
  }

  void cortar() {
    if (!activo) return;
    activo = false;
    n = 0;
    estado = HABLA_CORTE;
  }

  // Trama 'P' de vuelta: turno, estado y muestras ya usadas
  void informe(uint8_t p[6]) const {
    p[0] = turno;
    p[1] = estado;
    for (int i = 0; i < 4; i++) p[2 + i] = consumidas >> (8 * i);
  }
};
