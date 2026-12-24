// Capa de servos con el PCA9685. Ángulos en grados desde el centro.
#pragma once
#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_PWMServoDriver.h>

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
};

// En los pasos 20 a 23 se añaden los canales 1, 2 y 3
enum { CABEZA, TOTAL_SERVOS };
Articulacion servos[TOTAL_SERVOS] = {
  { 0, 0, 0, -CABEZA_LIMITE, CABEZA_LIMITE, CABEZA_VELOCIDAD,
    SENTIDO_CABEZA, 0, false, true, -1 }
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
  if (!hayServos || servos[i].suelto) return;
  controlServos.setPWM(servos[i].canal, 0, 4096);   // apagado del todo
  servos[i].suelto = true;
  servos[i].moviendo = false;
  servos[i].rapidez = 0;
  servos[i].pulso = -1;
}

void escribirServo(Articulacion &s) {
  float grados = s.actual * s.sentido;
  int us = PULSO_CENTRO_US
           + grados * (PULSO_MAXIMO_US - PULSO_MINIMO_US) / 180.0;
  us = constrain(us, PULSO_MINIMO_US, PULSO_MAXIMO_US);
  if (us == s.pulso) return;
  s.pulso = us;
  controlServos.writeMicroseconds(s.canal, us);
}

// Fija el destino, siempre dentro de los límites
void moverServo(int i, float grados) {
  Articulacion &s = servos[i];
  s.destino = constrain(grados, s.minimo, s.maximo);
  if (hayServos && s.suelto) {
    s.suelto = false;
    anotarRuidoServos();
    escribirServo(s);       // vuelve a sujetar donde estaba
  }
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
  for (int i = 0; i < TOTAL_SERVOS; i++) moverServo(i, 0);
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
    if (s.suelto) continue;
    if (!s.moviendo) {
      if (s.actual == s.destino || enMarcha >= MAXIMO_A_LA_VEZ) continue;
      s.moviendo = true;      // hay turno libre
      enMarcha++;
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
