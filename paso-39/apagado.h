// Apagado limpio de la Raspberry Pi (paso 32). Sin nada de Arduino, para
// probarlo en el ordenador.
#pragma once
#include <stdint.h>

const uint32_t PI_SILENCIO_MS = 3000;    // sin latido: ha dejado de latir
const uint32_t CUENTA_APAGAR_MS = 20000; // lo que dura la cuenta atrás

// La Pi, al apagarse, puede dejar sin corriente a esta placa. Por eso el
// aviso va por delante: la cuenta atrás empieza al pedir el apagado
enum Apagado {
  ENCENDIDO,        // nada pedido
  PIDIENDO,         // cuenta atrás: la Pi aún late
  ESPERANDO,        // cuenta atrás: confirmó y ha dejado de latir
  YA_PUEDES,        // cuenta a cero: se puede cortar el interruptor
  NO_RESPONDE,      // sigue latiendo al llegar a cero: no cortar
  MIRA_LA_PI        // calla sin haber confirmado: no se sabe
};

struct EstadoApagado {
  Apagado fase = ENCENDIDO;
  uint32_t desde = 0;              // cuándo empezó la cuenta
};

inline void pedir(EstadoApagado &e, uint32_t ahora) {
  if (e.fase != ENCENDIDO) return;
  e.fase = PIDIENDO;
  e.desde = ahora;
}

inline bool enCuenta(const EstadoApagado &e) {
  return e.fase == PIDIENDO || e.fase == ESPERANDO;
}

// Lo que enseña la pantalla: de 20 a 0
inline int segundosRestantes(const EstadoApagado &e, uint32_t ahora) {
  uint32_t pasado = ahora - e.desde;
  if (pasado >= CUENTA_APAGAR_MS) return 0;
  return (CUENTA_APAGAR_MS - pasado + 999) / 1000;
}

// hayLatido: la Pi ha latido alguna vez; silencio: ms desde el último;
// confirmado: dijo que se estaba apagando
inline void avanzar(EstadoApagado &e, uint32_t ahora, bool hayLatido,
                    uint32_t silencio, bool confirmado) {
  bool callada = !hayLatido || silencio >= PI_SILENCIO_MS;
  if (enCuenta(e)) {
    bool fin = ahora - e.desde >= CUENTA_APAGAR_MS;
    if (callada && !confirmado) {
      e.fase = MIRA_LA_PI;
    } else if (!callada) {
      e.fase = fin ? NO_RESPONDE : PIDIENDO;
    } else {
      e.fase = fin ? YA_PUEDES : ESPERANDO;
    }
  } else if (e.fase == NO_RESPONDE) {
    if (callada && confirmado) {             // por fin: cuenta otra vez
      e.fase = ESPERANDO;
      e.desde = ahora;
    } else if (callada) {
      e.fase = MIRA_LA_PI;
    }
  } else if (e.fase == MIRA_LA_PI || e.fase == YA_PUEDES) {
    if (!callada) e.fase = ENCENDIDO;          // ha vuelto a arrancar
  }
}

// Bits de "vcgencmd get_throttled"
inline bool subtensionAhora(uint32_t t) { return t & 0x1; }
inline bool huboSubtension(uint32_t t) { return t & 0x10000; }
