// Hacia dónde ir según lo que ven los dos receptores (paso 29).
// Izquierdo y derecho son los del robot.
#pragma once

const float CASA_CORRIGE = 15.0;      // mm/s de cada rueda, curva suave
const float CASA_APUNTA = 35.0;       // mm/s de cada rueda, en el sitio

struct Visto {
  bool receptorIzq, receptorDer;      // qué receptor recibe algo
  bool faroIzq, faroDer;              // qué faro se distingue
};

struct Mando {
  bool nada;            // no se ve ningún faro
  bool avanzar;
  float giro;           // mm/s; positivo, a la derecha
};

inline Mando haciaCasa(const Visto &v) {
  if (!v.receptorIzq && !v.receptorDer) return {true, false, 0};
  if (!v.receptorDer) return {false, false, -CASA_APUNTA};
  if (!v.receptorIzq) return {false, false, CASA_APUNTA};
  // De frente. Si solo llega un faro, está descentrado hacia ese lado
  if (v.faroIzq && !v.faroDer) return {false, true, CASA_CORRIGE};
  if (v.faroDer && !v.faroIzq) return {false, true, -CASA_CORRIGE};
  return {false, true, 0};
}
