// Ruedas del paso 24. Desde el 25, control de velocidad y rumbo.
// Toda la marcha va en su propia tarea, a 100 Hz, separada de la pantalla.
// Izquierda y derecha son las del robot.
#pragma once
#include <Arduino.h>
#include <Adafruit_MPU6050.h>
#include "bus.h"
#include "distancia.h"
#include "suelo.h"
#include "tramas.h"

const int PIN_AIN1 = 21, PIN_AIN2 = 47;            // motor izquierdo
const int PIN_BIN1 = 13, PIN_BIN2 = 16;            // motor derecho
const int PIN_ENC_IZQ_A = 41, PIN_ENC_IZQ_B = 42;
const int PIN_ENC_DER_A = 39, PIN_ENC_DER_B = 40;

// Si una rueda va al revés, cambia el signo de su motor.
// Si va bien pero cuenta al revés, el de su encoder.
const int SIGNO_MOTOR_IZQ = 1, SIGNO_MOTOR_DER = -1;
const int SIGNO_ENCODER_IZQ = 1, SIGNO_ENCODER_DER = -1;

// Calibración. Si "recto" se tuerce siempre hacia un lado, sube un poco
// el diámetro de la rueda de ese lado contrario (ver la ficha)
const float DIAMETRO_IZQ_MM = 42.0, DIAMETRO_DER_MM = 42.0;
const float SEPARACION_MM = 124.0;           // entre las dos ruedas
const float CUENTAS_VUELTA = 1204.0;         // por vuelta de rueda
// Giroscopio (eje Z): positivo, a la derecha. Si al corregir se tuerce
// cada vez más, o gira sin parar, cambia el signo
const int SIGNO_GIRO = -1;

const uint32_t FRECUENCIA_PWM = 20000;
const uint8_t BITS_PWM = 10;
const int PWM_TOPE = 1023;
const uint32_t PERIODO_MARCHA_MS = 10;       // 100 Hz

// Velocidades en milímetros por segundo
const float VEL_TEORICA = 400.0;             // a plena fuerza, con 5 V
const float VEL_MAXIMA = 200.0;              // 0,2 m/s: no se pasa
const float VEL_AVANCE = 150.0;
const float VEL_GIRO = 100.0;
const float VEL_MINIMA = 40.0;
const float ACELERACION_MM = 300.0;          // por segundo cada segundo

// Control PI de cada rueda (la fuerza va de 0 a 1)
const float KP = 0.002;
const float KI = 0.02;
const float INTEGRAL_MAXIMA = 0.35;
const float FUERZA_MAXIMA = 0.75;
// Rumbo: milímetros por segundo por cada grado desviado
const float KR = 3.0;
const float CORRECCION_MAXIMA = 20.0;

// Obstáculos, con el sensor bajo (solo avanzando)
const int FRENAR_DESDE_MM = 250;
const int PARAR_A_MM = 100;
const float VEL_CERCA = 40.0;
const unsigned long BAJO_CALLADO_MS = 200;   // sin respuesta, no se mueve
const int BAJO_LIBRE_MM = 2000;              // no ve nada
const int BAJO_MALAS = 3;                    // medidas sin eco seguidas

const float AL_REVES_MM = 20.0;
const float RUMBO_PERDIDO = 30.0;            // grados
const unsigned long ATASCO_MS = 500;
const float ATASCO_DESDE = 30.0;             // velocidad pedida que ya cuenta
const long ATASCO_CUENTAS = 5;

// Sensores de suelo TCRT5000: lo que da DO cuando VE la mesa.
// Compruébalo con la orden "suelo" y, si tu módulo va al revés, pon HIGH
const int SUELO_NIVEL = LOW;
const float RASTRO_CURVA = 15.0;             // grados: ya no es recta

// Mando del móvil (paso 28)
const unsigned long ORDEN_WEB_MS = 500;      // sin órdenes: parado

// Raspberry Pi (paso 31): sin latido ni órdenes, parado
const unsigned long ORDEN_PI_MS = PI_CALLADA_MS;

// Base de carga (paso 29): GPA3 da un uno con los 5 V puestos
const uint8_t BASE_BIT = 8;
const int BASE_MUESTRAS = 3;                 // seguidas para creérselo

const int MUESTRAS_GIRO = 200;               // 2 segundos quieto
const float QUIETO_RAD_S = 0.15;             // si varía más, repite

enum AvisoMarcha { SIN_AVISO, TERMINADO, ENCODER_AL_REVES, NO_LLEGA,
                   RUEDA_ATASCADA, GIRO_AL_REVES, OBSTACULO, SIN_SENSOR,
                   SIN_SUELO, SIN_EXPANSOR, SIN_ORDENES, EN_BASE };

// Cuentas de los encoders: las escriben las interrupciones
portMUX_TYPE candadoCuentas = portMUX_INITIALIZER_UNLOCKED;
volatile long cuentasIzq = 0, cuentasDer = 0;
volatile uint8_t estadoIzq = 0, estadoDer = 0;
// Cuadratura: estado anterior y actual dicen hacia dónde ha girado
DRAM_ATTR const int8_t CUADRATURA[16] = {0, -1, 1, 0, 1, 0, 0, -1,
                                         -1, 0, 0, 1, 0, 1, -1, 0};

void IRAM_ATTR pulsoIzq() {
  portENTER_CRITICAL_ISR(&candadoCuentas);
  uint8_t ahora = (digitalRead(PIN_ENC_IZQ_A) << 1) | digitalRead(PIN_ENC_IZQ_B);
  cuentasIzq += CUADRATURA[(estadoIzq << 2) | ahora];
  estadoIzq = ahora;
  portEXIT_CRITICAL_ISR(&candadoCuentas);
}

void IRAM_ATTR pulsoDer() {
  portENTER_CRITICAL_ISR(&candadoCuentas);
  uint8_t ahora = (digitalRead(PIN_ENC_DER_A) << 1) | digitalRead(PIN_ENC_DER_B);
  cuentasDer += CUADRATURA[(estadoDer << 2) | ahora];
  estadoDer = ahora;
  portEXIT_CRITICAL_ISR(&candadoCuentas);
}

void leerCuentas(long &izq, long &der) {
  portENTER_CRITICAL(&candadoCuentas);
  izq = cuentasIzq;
  der = cuentasDer;
  portEXIT_CRITICAL(&candadoCuentas);
}

struct Rueda {
  int pin1, pin2;
  int signoMotor, signoEncoder;
  float mmPorCuenta;
  float velocidad;         // medida, con signo
  float integral;
  float hechoMm;           // con signo, desde que empezó
  long anterior;           // cuentas del paso anterior
  long referencia;         // para detectar el atasco
  unsigned long ultimoMovimiento;
};

// Todo lo de abajo lo protege candadoMarcha
SemaphoreHandle_t candadoMarcha = nullptr;
Rueda ruedaIzq = {PIN_AIN1, PIN_AIN2, SIGNO_MOTOR_IZQ, SIGNO_ENCODER_IZQ,
                  PI * DIAMETRO_IZQ_MM / CUENTAS_VUELTA};
Rueda ruedaDer = {PIN_BIN1, PIN_BIN2, SIGNO_MOTOR_DER, SIGNO_ENCODER_DER,
                  PI * DIAMETRO_DER_MM / CUENTAS_VUELTA};
bool enMarcha = false;
bool girandoSitio = false;
float objetivo = 0;              // mm al avanzar, grados al girar
float velocidadBase = 0;
unsigned long inicioMarchaMs = 0, limiteMarchaMs = 0;
AvisoMarcha avisoMarcha = SIN_AVISO;
unsigned long finMarcha = 0;

// Rumbo y desviación
bool giroCalibrado = false;
float ceroGiro = 0;              // lo que marca quieto, en rad/s
float rumbo = 0;                 // grados, positivo a la derecha
float rumboInicial = 0;
float desvioLateralMm = 0;       // estimado; positivo a la derecha
float sumaGiro = 0, minimoGiro = 0, maximoGiro = 0;
int cuantasGiro = 0;

// Sensores de suelo
bool sueloContesta = false;
uint8_t sueloFalta = SUELO_TODOS;    // bits de los que no ven suelo
uint8_t sueloTolerado = 0;           // solo al desandar
uint8_t sueloDisparo = 0;            // los que cortaron
float rastroMm = 0;                  // recta recién hecha, para desandar
float rastroRumbo = 0;

// Mando del móvil
bool manual = false;                 // conduce el joystick
bool deLaWeb = false;                // lo que se mueve lo pidió el móvil
unsigned long ultimaWeb = 0;
bool dePi = false;                   // lo que se mueve lo pidió la Pi
unsigned long ultimaPi = 0;
float mandoV = 0, mandoW = 0;        // mm/s pedidos: avance y giro
float velV = 0, velW = 0;            // lo mismo, ya suavizado

// Base de carga
bool contactoBase = false;
int cuentaBase = 0;
bool salidaPermitida = false;        // solo para salir ya cargado
bool sinFreno = false;               // último tramo hacia la base

// Sensor bajo
int bajoMm = BAJO_LIBRE_MM;
int bajoMalas = 0;
bool bajoHaContestado = false;
unsigned long bajoUltimo = 0;

struct CandadoMarcha {
  CandadoMarcha() { xSemaphoreTake(candadoMarcha, portMAX_DELAY); }
  ~CandadoMarcha() { xSemaphoreGive(candadoMarcha); }
};

// fuerza de -1 a 1. Mientras no empuja, el motor frena
void ponerMotor(const Rueda &r, float fuerza) {
  int duty = constrain(fabsf(fuerza), 0.0f, 1.0f) * PWM_TOPE;
  bool adelante = fuerza * r.signoMotor >= 0;
  ledcWrite(r.pin1, adelante ? PWM_TOPE : PWM_TOPE - duty);
  ledcWrite(r.pin2, adelante ? PWM_TOPE - duty : PWM_TOPE);
}

// Corta los dos motores. Con el candado ya cogido
void cortarMotores(AvisoMarcha aviso) {
  ponerMotor(ruedaIzq, 0);
  ponerMotor(ruedaDer, 0);
  velocidadBase = 0;
  if (!enMarcha) return;
  enMarcha = false;
  finMarcha = millis();
  avisoMarcha = aviso;
}

void medirRueda(Rueda &r, long cuentas, float dt) {
  float mm = (cuentas - r.anterior) * r.signoEncoder * r.mmPorCuenta;
  r.anterior = cuentas;
  r.hechoMm += mm;
  r.velocidad += (mm / dt - r.velocidad) * 0.4;
}

// Control PI: empuja lo calculado y corrige con lo medido
void controlarRueda(Rueda &r, float v, float dt) {
  float error = v - r.velocidad;
  r.integral = constrain(r.integral + error * dt,
                         -INTEGRAL_MAXIMA / KI, INTEGRAL_MAXIMA / KI);
  float duty = v / VEL_TEORICA + KP * error + KI * r.integral;
  // Nunca invierte el motor para frenar
  duty = v >= 0 ? constrain(duty, 0.0f, FUERZA_MAXIMA)
                : constrain(duty, -FUERZA_MAXIMA, 0.0f);
  ponerMotor(r, duty);
}

// Se le pide andar y no gira: atascada, o sin corriente
bool atascada(Rueda &r, float v, long cuentas, unsigned long ahora) {
  if (fabsf(v) < ATASCO_DESDE || labs(cuentas - r.referencia) >= ATASCO_CUENTAS) {
    r.referencia = cuentas;
    r.ultimoMovimiento = ahora;
  }
  if (ahora - r.ultimoMovimiento >= ATASCO_MS) return true;
  return false;
}

// Lee el sensor bajo si tiene medida. Devuelve false si no la hay
bool leerBajo(int &mm, bool &buena) {
  if (!distanciaBajo.hay) return false;
  CandadoBus candado;
  VL53L1X &s = distanciaBajo.sensor;
  if (!s.dataReady()) return false;
  s.read(false);
  if (s.last_status != 0) return false;           // el bus ha fallado
  VL53L1X::RangeStatus estado = s.ranging_data.range_status;
  buena = estado == VL53L1X::RangeValid
          || estado == VL53L1X::RangeValidMinRangeClipped
          || estado == VL53L1X::RangeValidNoWrapCheckFail;
  mm = s.ranging_data.range_mm;
  return true;
}

void anotarBajo(int mm, bool buena) {
  bajoHaContestado = true;
  bajoUltimo = millis();
  if (buena) {
    bajoMm = mm;
    bajoMalas = 0;
  } else if (++bajoMalas >= BAJO_MALAS) {
    bajoMm = BAJO_LIBRE_MM;
  }
}

bool bajoAlDia() {
  return bajoHaContestado && millis() - bajoUltimo < BAJO_CALLADO_MS;
}

// Integra el giroscopio. Al arrancar, primero se calibra quieto
void actualizarRumbo(float gz, float dt) {
  if (giroCalibrado) {
    rumbo += (gz - ceroGiro) * RAD_TO_DEG * SIGNO_GIRO * dt;
    return;
  }
  if (cuantasGiro == 0) {
    sumaGiro = 0;
    minimoGiro = maximoGiro = gz;
  }
  sumaGiro += gz;
  minimoGiro = min(minimoGiro, gz);
  maximoGiro = max(maximoGiro, gz);
  cuantasGiro++;
  if (maximoGiro - minimoGiro > QUIETO_RAD_S) {
    cuantasGiro = 0;                  // se ha movido: otra vez
  } else if (cuantasGiro >= MUESTRAS_GIRO) {
    ceroGiro = sumaGiro / cuantasGiro;
    giroCalibrado = true;
  }
}

// Joystick: nunca hacia atrás. Girando en el sitio, v vale cero.
// El suelo y las órdenes ya se han mirado antes de llegar aquí
void pasoManual(float dt, long izq, long der) {
  float v = max(0.0f, mandoV);
  if (sinFreno) {                      // el suelo sí se sigue mirando
  } else if (bajoMm <= PARAR_A_MM) {          // obstáculo: solo puede girar
    v = 0;
    velV = 0;
  } else if (bajoMm < FRENAR_DESDE_MM) {
    v = min(v, VEL_CERCA + (VEL_AVANCE - VEL_CERCA) * (bajoMm - PARAR_A_MM)
                           / (FRENAR_DESDE_MM - PARAR_A_MM));
  }
  float cambio = ACELERACION_MM * dt;
  velV += constrain(v - velV, -cambio, cambio);
  velW += constrain(mandoW - velW, -cambio, cambio);

  float correccion = 0;
  if (mandoW == 0 && velW == 0) {      // recto: mantiene el rumbo
    correccion = constrain(KR * (rumbo - rumboInicial),
                           -CORRECCION_MAXIMA, CORRECCION_MAXIMA);
  } else {
    rumboInicial = rumbo;
  }
  if (velV == 0 && velW == 0) {
    ponerMotor(ruedaIzq, 0);
    ponerMotor(ruedaDer, 0);
    ruedaIzq.integral = ruedaDer.integral = 0;
    return;
  }
  float vIzq = constrain(velV + velW - correccion, -VEL_MAXIMA, VEL_MAXIMA);
  float vDer = constrain(velV - velW + correccion, -VEL_MAXIMA, VEL_MAXIMA);
  unsigned long ahora = millis();
  bool atascoIzq = atascada(ruedaIzq, vIzq, izq, ahora);
  bool atascoDer = atascada(ruedaDer, vDer, der, ahora);
  if (atascoIzq || atascoDer) {
    cortarMotores(RUEDA_ATASCADA);
    return;
  }
  controlarRueda(ruedaIzq, vIzq, dt);
  controlarRueda(ruedaDer, vDer, dt);
}

void pasoMarcha(float dt) {
  long izq, der;
  leerCuentas(izq, der);
  float antes = ruedaIzq.hechoMm + ruedaDer.hechoMm;
  medirRueda(ruedaIzq, izq, dt);
  medirRueda(ruedaDer, der, dt);
  // El rastro: si se tuerce, lo de antes ya no sirve para volver
  if (fabsf(rumbo - rastroRumbo) > RASTRO_CURVA) {
    rastroMm = 0;
    rastroRumbo = rumbo;
  }
  rastroMm = max(0.0f, rastroMm + (ruedaIzq.hechoMm + ruedaDer.hechoMm - antes) / 2);
  if (!enMarcha) return;

  // El suelo manda sobre todo, y se mira antes de dar fuerza
  if (hayQueCortar(sueloContesta, sueloFalta, sueloTolerado)) {
    sueloDisparo = sueloFalta;
    cortarMotores(sueloContesta ? SIN_SUELO : SIN_EXPANSOR);
    return;
  }

  unsigned long ahora = millis();
  if (contactoBase && !salidaPermitida) {    // en la base no se mueve
    cortarMotores(EN_BASE);
    return;
  }
  if (deLaWeb && ahora - ultimaWeb >= ORDEN_WEB_MS) {
    cortarMotores(SIN_ORDENES);
    return;
  }
  if (dePi && ahora - ultimaPi >= ORDEN_PI_MS) {
    cortarMotores(SIN_ORDENES);
    return;
  }
  if (manual) {
    if (!bajoAlDia()) cortarMotores(SIN_SENSOR);
    else pasoManual(dt, izq, der);
    return;
  }
  float sentido = objetivo >= 0 ? 1 : -1;
  float girado = rumbo - rumboInicial;
  float avance = (ruedaIzq.hechoMm + ruedaDer.hechoMm) / 2;
  float resta;                        // lo que falta, en mm de rueda
  if (girandoSitio) {
    resta = (fabsf(objetivo) - girado * sentido) * DEG_TO_RAD * SEPARACION_MM / 2;
  } else {
    resta = fabsf(objetivo) - avance * sentido;
    desvioLateralMm += (ruedaIzq.velocidad + ruedaDer.velocidad) / 2 * dt
                       * sinf(girado * DEG_TO_RAD);
  }
  // Los giros paran a 1,5 grados; los avances, a 1,5 mm
  float margen = girandoSitio ? 1.5 * DEG_TO_RAD * SEPARACION_MM / 2 : 1.5;
  bool haciaDelante = !girandoSitio && sentido > 0;
  if (!bajoAlDia()) {
    cortarMotores(SIN_SENSOR);
    return;
  }
  if (haciaDelante && bajoMm <= PARAR_A_MM) {
    cortarMotores(OBSTACULO);
    return;
  }
  if (resta <= margen) {
    cortarMotores(TERMINADO);
    return;
  }

  // Acelera suave y frena a tiempo
  float tope = girandoSitio ? VEL_GIRO : VEL_AVANCE;
  float frenada = sqrtf(2 * ACELERACION_MM * resta);
  if (haciaDelante && bajoMm < FRENAR_DESDE_MM) {   // cuanto más cerca, menos
    tope = VEL_CERCA + (VEL_AVANCE - VEL_CERCA) * (bajoMm - PARAR_A_MM)
                       / (FRENAR_DESDE_MM - PARAR_A_MM);
  }
  velocidadBase = min(velocidadBase + ACELERACION_MM * dt,
                      min(tope, max(frenada, VEL_MINIMA)));

  float vIzq, vDer;
  if (girandoSitio) {
    vIzq = sentido * velocidadBase;
    vDer = -sentido * velocidadBase;
  } else {
    // Si se ha torcido a la derecha, corre más la rueda derecha
    float correccion = KR * girado;
    correccion = constrain(correccion, -CORRECCION_MAXIMA, CORRECCION_MAXIMA);
    vIzq = sentido * velocidadBase - correccion;
    vDer = sentido * velocidadBase + correccion;
  }
  vIzq = constrain(vIzq, -VEL_MAXIMA, VEL_MAXIMA);
  vDer = constrain(vDer, -VEL_MAXIMA, VEL_MAXIMA);

  bool atascoIzq = atascada(ruedaIzq, vIzq, izq, ahora);
  bool atascoDer = atascada(ruedaDer, vDer, der, ahora);
  float progresoIzq = ruedaIzq.hechoMm * (vIzq >= 0 ? 1 : -1);
  float progresoDer = ruedaDer.hechoMm * (vDer >= 0 ? 1 : -1);

  if (atascoIzq || atascoDer) {
    cortarMotores(RUEDA_ATASCADA);
  } else if (progresoIzq < -AL_REVES_MM || progresoDer < -AL_REVES_MM) {
    cortarMotores(ENCODER_AL_REVES);
  } else if (girandoSitio ? girado * sentido < -RUMBO_PERDIDO
                          : fabsf(girado) > RUMBO_PERDIDO) {
    cortarMotores(GIRO_AL_REVES);
  } else if (ahora - inicioMarchaMs > limiteMarchaMs) {
    cortarMotores(NO_LLEGA);
  } else {
    controlarRueda(ruedaIzq, vIzq, dt);
    controlarRueda(ruedaDer, vDer, dt);
  }
}

// Lee el puerto A del MCP23017. Devuelve false si no contesta
bool leerPuertoA(uint8_t &valor) {
  CandadoBus candado;
  Wire.beginTransmission(EXPANSOR_DIRECCION);
  Wire.write(0x12);                                 // registro GPIOA
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom(EXPANSOR_DIRECCION, (uint8_t)1) != 1) return false;
  valor = Wire.read();
  return true;
}

void tareaMarcha(void *) {
  TickType_t siguiente = xTaskGetTickCount();
  unsigned long antes = micros();
  for (;;) {
    vTaskDelayUntil(&siguiente, pdMS_TO_TICKS(PERIODO_MARCHA_MS));
    uint8_t puerto = 0;
    bool contesta = leerPuertoA(puerto);            // lo primero, el suelo
    sensors_event_t a, g, t;
    bool leido = false;
    if (hayMovimiento) {
      CandadoBus candado;
      leido = sensorMovimiento.getEvent(&a, &g, &t);
    }
    unsigned long ahora = micros();
    float dt = constrain((ahora - antes) / 1000000.0f, 0.001f, 0.05f);
    antes = ahora;
    int mm = 0;
    bool buena = false;
    bool medida = leerBajo(mm, buena);
    CandadoMarcha candado;
    sueloContesta = contesta;
    sueloFalta = contesta ? sueloQueFalta(puerto, SUELO_NIVEL) : SUELO_TODOS;
    if (medida) anotarBajo(mm, buena);
    if (contesta) {
      bool toca = puerto & BASE_BIT;
      if (toca == contactoBase) cuentaBase = 0;
      else if (++cuentaBase >= BASE_MUESTRAS) contactoBase = toca;
    }
    if (leido) actualizarRumbo(g.gyro.z, dt);
    pasoMarcha(dt);
  }
}

// Motores parados antes que ninguna otra cosa
void pararPinesMotor() {
  const int pines[4] = {PIN_AIN1, PIN_AIN2, PIN_BIN1, PIN_BIN2};
  for (int pin : pines) {
    pinMode(pin, OUTPUT);
    digitalWrite(pin, LOW);
  }
}

void iniciarMarcha() {
  const int pines[4] = {PIN_AIN1, PIN_AIN2, PIN_BIN1, PIN_BIN2};
  for (int pin : pines) {
    ledcAttach(pin, FRECUENCIA_PWM, BITS_PWM);
    ledcWrite(pin, 0);
  }
  const int encoders[4] = {PIN_ENC_IZQ_A, PIN_ENC_IZQ_B,
                           PIN_ENC_DER_A, PIN_ENC_DER_B};
  for (int pin : encoders) pinMode(pin, INPUT_PULLUP);
  estadoIzq = (digitalRead(PIN_ENC_IZQ_A) << 1) | digitalRead(PIN_ENC_IZQ_B);
  estadoDer = (digitalRead(PIN_ENC_DER_A) << 1) | digitalRead(PIN_ENC_DER_B);
  attachInterrupt(PIN_ENC_IZQ_A, pulsoIzq, CHANGE);
  attachInterrupt(PIN_ENC_IZQ_B, pulsoIzq, CHANGE);
  attachInterrupt(PIN_ENC_DER_A, pulsoDer, CHANGE);
  attachInterrupt(PIN_ENC_DER_B, pulsoDer, CHANGE);
  // Con SUELO_NIVEL en LOW, la resistencia interna hace que un cable
  // suelto se lea como "sin suelo"
  if (hayExpansor) {
    for (int pin = 0; pin < 3; pin++) {
      expansor.pinMode(pin, SUELO_NIVEL == LOW ? INPUT_PULLUP : INPUT);
    }
    expansor.pinMode(3, INPUT);     // base: el divisor ya lo lleva a masa
  }
  candadoMarcha = xSemaphoreCreateMutex();
  // Núcleo 1 y prioridad por encima del dibujo y de las tareas de voz
  // (que usan la 5): la seguridad va primero
  xTaskCreatePinnedToCore(tareaMarcha, "marcha", 4096, nullptr, 6, nullptr, 1);
}

bool marchaActiva() {
  CandadoMarcha candado;
  return enMarcha;
}

bool bajoResponde() {
  CandadoMarcha candado;
  return bajoAlDia();
}

bool rumboListo() {
  CandadoMarcha candado;
  return giroCalibrado;
}

void prepararRueda(Rueda &r, long cuentas) {
  r.velocidad = r.integral = r.hechoMm = 0;
  r.anterior = r.referencia = cuentas;
  r.ultimoMovimiento = millis();
}

void empezarMarcha(float cuanto, bool giro, uint8_t tolerados,
                   bool aMano = false) {
  CandadoMarcha candado;
  sueloTolerado = tolerados;
  sueloDisparo = 0;
  manual = aMano;
  sinFreno = false;
  velV = velW = 0;
  long izq, der;
  leerCuentas(izq, der);
  prepararRueda(ruedaIzq, izq);
  prepararRueda(ruedaDer, der);
  objetivo = cuanto;
  girandoSitio = giro;
  velocidadBase = 0;
  rumboInicial = rumbo;
  desvioLateralMm = 0;
  inicioMarchaMs = millis();
  // Tiempo de sobra: si se pasa, algo falla
  float mm = giro ? fabsf(cuanto) * DEG_TO_RAD * SEPARACION_MM / 2 : fabsf(cuanto);
  limiteMarchaMs = 3000 + mm * 20;
  avisoMarcha = SIN_AVISO;
  enMarcha = true;
}

void avanzarRuedas(float mm) { empezarMarcha(mm, false, 0); }

// Desanda el rastro. Tolera los sensores que ya estaban fuera
void desandarRuedas(float mm, uint8_t tolerados) {
  empezarMarcha(-mm, false, tolerados);
}

// Positivo: a la derecha. Gira hasta que lo diga el giroscopio
void girarRuedas(float grados) { empezarMarcha(grados, true, 0); }

// El móvil ha dicho algo
void latidoWeb() {
  CandadoMarcha candado;
  ultimaWeb = millis();
}

// Se llama antes de cada marcha, para saber quién la pide
void marcarOrigen(bool web, bool pi = false) {
  CandadoMarcha candado;
  deLaWeb = web;
  dePi = pi;
}

void latidoPi() {
  CandadoMarcha candado;
  ultimaPi = millis();
}

bool piMuda() {
  CandadoMarcha candado;
  return dePi && millis() - ultimaPi >= ORDEN_PI_MS;
}

bool esDeLaWeb() {
  CandadoMarcha candado;
  return deLaWeb;
}

bool webCallada() {
  CandadoMarcha candado;
  return deLaWeb && millis() - ultimaWeb >= ORDEN_WEB_MS;
}

bool avisoPendiente() {
  CandadoMarcha candado;
  return avisoMarcha != SIN_AVISO;
}

bool conduciendo() {
  CandadoMarcha candado;
  return enMarcha && manual;
}

bool hayContacto() {
  CandadoMarcha candado;
  return contactoBase;
}

void permitirSalida(bool si) {
  CandadoMarcha candado;
  salidaPermitida = si;
}

int verBajo() {
  CandadoMarcha candado;
  return bajoMm;
}

void conducir(float v, float w, bool aCiegasDelante) {
  if (!conduciendo()) {
    if (avisoPendiente()) return;    // que se lea antes por qué paró
    mandoV = mandoW = 0;
    empezarMarcha(0, false, 0, true);
  }
  CandadoMarcha candado;
  mandoV = v;
  mandoW = w;
  sinFreno = aCiegasDelante;
}

struct Suelo {
  bool contesta;
  uint8_t falta;          // ahora mismo
  uint8_t disparo;        // lo que cortó la marcha
  float rastroMm;
};

Suelo verSuelo() {
  CandadoMarcha candado;
  return {sueloContesta, sueloFalta, sueloDisparo, rastroMm};
}

// Al levantarlo o cogerlo, el camino hecho deja de valer
void olvidarRastro() {
  CandadoMarcha candado;
  rastroMm = 0;
}

void pararMarcha() {
  CandadoMarcha candado;
  cortarMotores(TERMINADO);
}

struct Informe {
  float recorridoMm;       // media de las dos ruedas, con signo
  float gradosGirados;
  float desvioMm;
  bool fueGiro;
  bool aMano;
};

// Devuelve el aviso pendiente, una sola vez
AvisoMarcha recogerAviso(Informe &informe) {
  CandadoMarcha candado;
  AvisoMarcha aviso = avisoMarcha;
  avisoMarcha = SIN_AVISO;
  informe.recorridoMm = (ruedaIzq.hechoMm + ruedaDer.hechoMm) / 2;
  informe.gradosGirados = rumbo - rumboInicial;
  informe.desvioMm = desvioLateralMm;
  informe.fueGiro = girandoSitio;
  informe.aMano = manual;
  return aviso;
}
