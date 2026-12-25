// Capa de servos con el PCA9685. Cabeza: grados desde el centro.
// Brazos: grados desde abajo.
#pragma once
#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_PWMServoDriver.h>
#include "bus.h"

const uint8_t SERVOS_DIRECCION = 0x40;
const float FRECUENCIA_SERVOS = 50.0;
const int PULSO_MINIMO_US = 500;            // -90 grados
const int PULSO_CENTRO_US = 1500;
const int PULSO_MAXIMO_US = 2500;           // +90 grados
const int MAXIMO_A_LA_VEZ = 2;              // regla de alimentación
const float ACELERACION_SERVOS = 240.0;     // grados por segundo al cuadrado

// Cabeza. Cambia SENTIDO_CABEZA a -1 si gira al revés que los ojos
const float CABEZA_LIMITE = 60.0;
const float CABEZA_VELOCIDAD = 90.0;        // grados por segundo
const int SENTIDO_CABEZA = 1;

// Inclinación: positivo mira arriba. Cambia el sentido a -1 si va al revés
const float INCLINA_LIMITE = 20.0;
const float INCLINA_VELOCIDAD = 60.0;       // grados por segundo
const int SENTIDO_INCLINA = 1;
// Brazos: 0 abajo, 120 arriba. El derecho va en espejo
const float BRAZO_MINIMO = 0.0, BRAZO_MAXIMO = 120.0;
const float BRAZO_CENTRO = 60.0;            // cae en el pulso central
const float BRAZO_VELOCIDAD = 120.0;        // grados por segundo
const int SENTIDO_BRAZO_IZQ = 1;            // cambia el signo si va al revés
const int SENTIDO_BRAZO_DER = -1;
const unsigned long ENGANCHE_MS = 600;      // turno para volver a sujetar

struct Articulacion {
  uint8_t canal;
  float actual, destino;
  float minimo, maximo;
  float velocidadMaxima;
  int sentido;              // 1 o -1, según cómo quede montado
  float rapidez;            // velocidad de este momento
  bool moviendo;            // ocupa uno de los dos turnos
  bool suelto;              // sin pulsos
  int pulso;                // último enviado
  bool pendiente;           // espera turno para volver a sujetar
  unsigned long inicioTurno;
  bool enganchando;
  float centro;             // ángulo que da el pulso central
};

// El número de cada uno es también su canal en el PCA9685
enum { CABEZA, INCLINA, BRAZO_IZQ, BRAZO_DER, TOTAL_SERVOS };
Articulacion servos[TOTAL_SERVOS] = {
  { 0, 0, 0, -CABEZA_LIMITE, CABEZA_LIMITE, CABEZA_VELOCIDAD,
    SENTIDO_CABEZA, 0, false, true, -1, false, 0, false },
  { 1, 0, 0, -INCLINA_LIMITE, INCLINA_LIMITE, INCLINA_VELOCIDAD,
    SENTIDO_INCLINA, 0, false, true, -1, false, 0, false },
  { 2, 0, 0, BRAZO_MINIMO, BRAZO_MAXIMO, BRAZO_VELOCIDAD,
    SENTIDO_BRAZO_IZQ, 0, false, true, -1, false, 0, false, BRAZO_CENTRO },
  { 3, 0, 0, BRAZO_MINIMO, BRAZO_MAXIMO, BRAZO_VELOCIDAD,
    SENTIDO_BRAZO_DER, 0, false, true, -1, false, 0, false, BRAZO_CENTRO }
};

Adafruit_PWMServoDriver controlServos(SERVOS_DIRECCION);
bool hayServos = false;
unsigned long ultimoPasoServos = 0;
const unsigned long SORDO_TRAS_SERVO_MS = 300;  // su ruido no es palmada
unsigned long ultimoRuidoServos = 0;
bool huboRuidoServos = false;

void anotarRuidoServos() {
  ultimoRuidoServos = millis();
  huboRuidoServos = true;
}

// ¿Se mueve un servo, o acaba de parar?
bool servosHacenRuido() {
  return huboRuidoServos && millis() - ultimoRuidoServos < SORDO_TRAS_SERVO_MS;
}

// Quita los pulsos: el servo deja de hacer fuerza
void soltarServo(int i) {
  if (!hayServos) return;
  servos[i].pendiente = false;
  if (servos[i].suelto) return;
  {
    CandadoBus candado;
    controlServos.setPWM(servos[i].canal, 0, 4096);   // apagado del todo
  }
  servos[i].suelto = true;
  servos[i].moviendo = false;
  servos[i].rapidez = 0;
  servos[i].pulso = -1;
}

void escribirServo(Articulacion &s) {
  float grados = (s.actual - s.centro) * s.sentido;
  int us = PULSO_CENTRO_US
           + grados * (PULSO_MAXIMO_US - PULSO_MINIMO_US) / 180.0;
  us = constrain(us, PULSO_MINIMO_US, PULSO_MAXIMO_US);
  if (us == s.pulso) return;
  s.pulso = us;
  CandadoBus candado;
  controlServos.writeMicroseconds(s.canal, us);
}

// Fija el destino, siempre dentro de los límites
void moverServo(int i, float grados) {
  Articulacion &s = servos[i];
  s.destino = constrain(grados, s.minimo, s.maximo);
  if (s.suelto) s.pendiente = true;   // lo sujetará cuando tenga turno
}

bool servoQuieto(int i) {
  return !servos[i].moviendo && servos[i].actual == servos[i].destino;
}

void iniciarServos() {
  Wire.beginTransmission(SERVOS_DIRECCION);
  hayServos = (Wire.endTransmission() == 0);
  if (!hayServos) {
    Serial.println("No encuentro el PCA9685. Sigo sin servos.");
    return;
  }
  controlServos.begin();
  controlServos.setPWMFreq(FRECUENCIA_SERVOS);
  // Todos apagados; se irán sujetando de dos en dos
  for (int i = 0; i < TOTAL_SERVOS; i++) {
    controlServos.setPWM(servos[i].canal, 0, 4096);
    moverServo(i, 0);
  }
  ultimoPasoServos = millis();
}

// Se llama en cada vuelta del bucle: avanza un poco, sin esperar
void actualizarServos() {
  if (!hayServos) return;
  unsigned long ahora = millis();
  float dt = (ahora - ultimoPasoServos) / 1000.0;
  if (dt <= 0) return;
  ultimoPasoServos = ahora;
  dt = min(dt, 0.05f);        // tras una parada, no da saltos

  int enMarcha = 0;
  for (int i = 0; i < TOTAL_SERVOS; i++) {
    if (servos[i].moviendo) enMarcha++;
  }

  for (int i = 0; i < TOTAL_SERVOS; i++) {
    Articulacion &s = servos[i];
    if (!s.moviendo) {
      bool quiere = s.suelto ? s.pendiente : s.actual != s.destino;
      if (!quiere || enMarcha >= MAXIMO_A_LA_VEZ) continue;
      s.moviendo = true;      // hay turno libre
      enMarcha++;
      if (s.suelto) {         // sujeta donde cree que estaba
        s.suelto = false;
        s.pendiente = false;
        s.enganchando = true;
        s.inicioTurno = ahora;
        anotarRuidoServos();
        escribirServo(s);
        continue;
      }
    }
    if (s.enganchando) {
      if (ahora - s.inicioTurno < ENGANCHE_MS) continue;
      s.enganchando = false;
    }
    anotarRuidoServos();
    // Acelera al salir y frena al llegar
    float falta = s.destino - s.actual;
    float deseada = min(s.velocidadMaxima,
                        sqrtf(2 * ACELERACION_SERVOS * fabsf(falta)));
    if (falta < 0) deseada = -deseada;
    float cambio = ACELERACION_SERVOS * dt;
    s.rapidez += constrain(deseada - s.rapidez, -cambio, cambio);
    float paso = s.rapidez * dt;

    bool llega = fabsf(falta) < 0.5
                 || (paso * falta > 0 && fabsf(paso) >= fabsf(falta));
    if (llega) {
      s.actual = s.destino;
      s.rapidez = 0;
      s.moviendo = false;
      enMarcha--;
    } else {
      s.actual = constrain(s.actual + paso, s.minimo, s.maximo);
    }
    escribirServo(s);
  }
}
