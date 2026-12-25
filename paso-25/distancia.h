// Dos sensores VL53L1X en el mismo bus, desde el paso 21.
// Izquierdo y derecho son los del robot, no los de quien lo mira.
#pragma once
#include <Arduino.h>
#include <Wire.h>
#include <VL53L1X.h>

const int PIN_XSHUT = 17;                       // apaga el derecho
const uint8_t DISTANCIA_DIRECCION = 0x29;       // la de fábrica (derecho)
const uint8_t DISTANCIA_IZQ_DIRECCION = 0x30;   // la nueva del izquierdo

struct SensorDistancia {
  VL53L1X sensor;
  bool hay;
  int mm;           // última distancia buena
  int fallos;       // medidas malas seguidas
};

SensorDistancia distanciaIzquierda, distanciaDerecha;

bool arrancarSensor(SensorDistancia &d, uint32_t cadaMs) {
  d.sensor.setTimeout(500);
  if (!d.sensor.init()) return false;
  d.sensor.setDistanceMode(VL53L1X::Short);     // hasta 1,3 m
  d.sensor.setMeasurementTimingBudget(cadaMs * 1000);
  return true;
}

// XSHUT va a 2,8 V: solo se pone a 0 o se suelta. NUNCA se saca un 1
void iniciarDistancias(uint32_t cadaMs) {
  pinMode(PIN_XSHUT, OUTPUT);
  digitalWrite(PIN_XSHUT, LOW);                 // derecho apagado
  delay(10);
  // Si la placa se reinició, el izquierdo puede seguir en 0x30:
  // primero se le devuelve a 0x29 para arrancarlo siempre igual
  distanciaIzquierda.sensor.setAddress(DISTANCIA_IZQ_DIRECCION);
  distanciaIzquierda.sensor.setAddress(DISTANCIA_DIRECCION);
  distanciaIzquierda.hay = arrancarSensor(distanciaIzquierda, cadaMs);
  if (distanciaIzquierda.hay) {
    distanciaIzquierda.sensor.setAddress(DISTANCIA_IZQ_DIRECCION);
    distanciaIzquierda.sensor.startContinuous(cadaMs);
  }
  pinMode(PIN_XSHUT, INPUT);                    // suelta: se enciende
  delay(10);
  distanciaDerecha.hay = arrancarSensor(distanciaDerecha, cadaMs);
  if (distanciaDerecha.hay) distanciaDerecha.sensor.startContinuous(cadaMs);
}

// Lee solo si hay medida lista. Devuelve true si ha cambiado algo
bool leerSensor(SensorDistancia &d, int sinObjeto, int maximoFallos) {
  if (!d.hay || !d.sensor.dataReady()) return false;
  d.sensor.read(false);
  if (d.sensor.ranging_data.range_status == VL53L1X::RangeValid) {
    d.mm = d.sensor.ranging_data.range_mm;
    d.fallos = 0;
  } else if (++d.fallos >= maximoFallos) {
    d.mm = sinObjeto;
  }
  return true;
}
