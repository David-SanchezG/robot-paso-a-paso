// Tres sensores VL53L1X en el mismo bus: dos en la frente y, desde el
// paso 26, uno bajo en la base, encendido por el expansor MCP23017.
// Izquierdo y derecho son los del robot, no los de quien lo mira.
#pragma once
#include <Arduino.h>
#include <Wire.h>
#include <VL53L1X.h>
#include <Adafruit_MCP23X17.h>

const int PIN_XSHUT = 17;                       // apaga el derecho
const uint8_t DISTANCIA_DIRECCION = 0x29;       // la de fábrica (derecho)
const uint8_t DISTANCIA_IZQ_DIRECCION = 0x30;   // la nueva del izquierdo

const uint8_t DISTANCIA_BAJO_DIRECCION = 0x31;  // la nueva del bajo
const uint8_t EXPANSOR_DIRECCION = 0x20;        // A0, A1 y A2 a masa
const uint8_t GPB_XSHUT_BAJO = 8;               // GPB0 del MCP23017
const uint32_t BAJO_CADA_MS = 40;               // 25 medidas por segundo
const uint32_t BAJO_MEDIDA_US = 33000;
// Zona de lectura estrecha en vertical, para no ver el suelo.
// Si el módulo se monta girado, intercambia los dos números
const uint8_t BAJO_ZONA_ANCHO = 16, BAJO_ZONA_ALTO = 4;

struct SensorDistancia {
  VL53L1X sensor;
  bool hay;
  int mm;           // última distancia buena
  int fallos;       // medidas malas seguidas
};

SensorDistancia distanciaIzquierda, distanciaDerecha, distanciaBajo;
Adafruit_MCP23X17 expansor;
bool hayExpansor = false;

bool arrancarSensor(SensorDistancia &d, uint32_t cadaMs) {
  d.sensor.setTimeout(500);
  if (!d.sensor.init()) return false;
  d.sensor.setDistanceMode(VL53L1X::Short);     // hasta 1,3 m
  d.sensor.setMeasurementTimingBudget(cadaMs * 1000);
  return true;
}

// Apagado: salida a 0. Encendido: entrada sin pull-up
void apagarBajo() {
  expansor.digitalWrite(GPB_XSHUT_BAJO, LOW);
  expansor.pinMode(GPB_XSHUT_BAJO, OUTPUT);
}

void arrancarBajo() {
  expansor.pinMode(GPB_XSHUT_BAJO, INPUT);
  delay(10);
  VL53L1X &s = distanciaBajo.sensor;
  s.setTimeout(500);
  if (!s.init()) {
    apagarBajo();               // que no ocupe la dirección del derecho
    return;
  }
  s.setAddress(DISTANCIA_BAJO_DIRECCION);
  s.setDistanceMode(VL53L1X::Short);
  s.setMeasurementTimingBudget(BAJO_MEDIDA_US);
  s.setROISize(BAJO_ZONA_ANCHO, BAJO_ZONA_ALTO);
  s.startContinuous(BAJO_CADA_MS);
  distanciaBajo.hay = true;
}

// XSHUT va a 2,8 V: solo se pone a 0 o se suelta. NUNCA se saca un 1
void iniciarDistancias(uint32_t cadaMs) {
  pinMode(PIN_XSHUT, OUTPUT);
  digitalWrite(PIN_XSHUT, LOW);                 // derecho apagado
  hayExpansor = expansor.begin_I2C(EXPANSOR_DIRECCION, &Wire);
  if (hayExpansor) apagarBajo();                // y el bajo, también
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
  if (hayExpansor) arrancarBajo();              // queda en 0x31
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
