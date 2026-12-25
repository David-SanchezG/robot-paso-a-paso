// Ruedas del paso 24: TB6612FNG y dos motores con encoder.
// Toda la marcha va en su propia tarea, a 100 Hz, separada de la pantalla.
// Izquierda y derecha son las del robot.
#pragma once
#include <Arduino.h>

const int PIN_AIN1 = 21, PIN_AIN2 = 47;            // motor izquierdo
const int PIN_BIN1 = 13, PIN_BIN2 = 16;            // motor derecho
const int PIN_ENC_IZQ_A = 41, PIN_ENC_IZQ_B = 42;
const int PIN_ENC_DER_A = 39, PIN_ENC_DER_B = 40;

// Si una rueda va al revés, cambia el signo de su motor.
// Si va bien pero cuenta al revés, el de su encoder.
const int SIGNO_MOTOR_IZQ = 1, SIGNO_MOTOR_DER = -1;
const int SIGNO_ENCODER_IZQ = 1, SIGNO_ENCODER_DER = -1;

const float DIAMETRO_MM = 42.0;
const float SEPARACION_MM = 124.0;           // entre las dos ruedas
const float CUENTAS_VUELTA = 1204.0;         // por vuelta de rueda
const float MM_POR_CUENTA = PI * DIAMETRO_MM / CUENTAS_VUELTA;

const uint32_t FRECUENCIA_PWM = 20000;
const uint8_t BITS_PWM = 10;
const int PWM_TOPE = 1023;
// Con 5 V, el máximo teórico es 0,40 m/s: al 45 % no pasa de 0,2 m/s
const float FUERZA_CRUCERO = 0.45;
const float FUERZA_MINIMA = 0.15;            // para vencer el rozamiento
const float SUBIDA_POR_PASO = 0.009;         // medio segundo hasta el crucero
const float FRENADO_MM = 40.0;               // empieza a frenar
const uint32_t PERIODO_MARCHA_MS = 10;       // 100 Hz
const float AL_REVES_MM = 20.0;

enum AvisoMarcha { SIN_AVISO, TERMINADO, ENCODER_AL_REVES, NO_LLEGA };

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
  float objetivoMm;        // con signo: positivo, hacia delante
  float fuerza;            // de 0 a 1
  float hechoMm;           // en el sentido pedido
  long inicio;             // cuentas al empezar
  bool llegada;
  long referencia;                 // para notar si no cuenta
  unsigned long ultimoMovimiento;
};

// Todo lo de abajo lo protege candadoMarcha
SemaphoreHandle_t candadoMarcha = nullptr;
Rueda ruedaIzq = {PIN_AIN1, PIN_AIN2, SIGNO_MOTOR_IZQ, SIGNO_ENCODER_IZQ};
Rueda ruedaDer = {PIN_BIN1, PIN_BIN2, SIGNO_MOTOR_DER, SIGNO_ENCODER_DER};
bool enMarcha = false;
bool girandoSitio = false;
unsigned long inicioMarchaMs = 0, limiteMarchaMs = 0;
AvisoMarcha avisoMarcha = SIN_AVISO;
unsigned long finMarcha = 0;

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
  ruedaIzq.fuerza = ruedaDer.fuerza = 0;
  if (!enMarcha) return;
  enMarcha = false;
  finMarcha = millis();
  avisoMarcha = aviso;
}

// Se le da fuerza y el encoder no cuenta: atascada o sin señal
const unsigned long ATASCO_MS = 500;
const long ATASCO_CUENTAS = 5;
bool sinContar(Rueda &r, long cuentas, unsigned long ahora) {
  if (r.llegada || labs(cuentas - r.referencia) >= ATASCO_CUENTAS) {
    r.referencia = cuentas;
    r.ultimoMovimiento = ahora;
    return false;
  }
  return ahora - r.ultimoMovimiento >= ATASCO_MS;
}

// Un paso de una rueda: acelera suave y frena al final
void pasoRueda(Rueda &r, long cuentas) {
  float sentido = r.objetivoMm >= 0 ? 1 : -1;
  r.hechoMm = (cuentas - r.inicio) * r.signoEncoder * sentido * MM_POR_CUENTA;
  float resta = fabsf(r.objetivoMm) - r.hechoMm;
  if (r.llegada || resta <= 1.0) {
    r.llegada = true;
    r.fuerza = 0;
    ponerMotor(r, 0);
    return;
  }
  float deseada = FUERZA_MINIMA + (FUERZA_CRUCERO - FUERZA_MINIMA)
                  * min(1.0f, resta / FRENADO_MM);
  r.fuerza = min(deseada, r.fuerza + SUBIDA_POR_PASO);
  ponerMotor(r, r.fuerza * sentido);
}

void pasoMarcha() {
  if (!enMarcha) return;
  long izq, der;
  leerCuentas(izq, der);
  pasoRueda(ruedaIzq, izq);
  pasoRueda(ruedaDer, der);
  bool paradaIzq = sinContar(ruedaIzq, izq, millis());
  bool paradaDer = sinContar(ruedaDer, der, millis());
  if (ruedaIzq.hechoMm < -AL_REVES_MM || ruedaDer.hechoMm < -AL_REVES_MM) {
    cortarMotores(ENCODER_AL_REVES);
  } else if (ruedaIzq.llegada && ruedaDer.llegada) {
    cortarMotores(TERMINADO);
  } else if (paradaIzq || paradaDer
             || millis() - inicioMarchaMs > limiteMarchaMs) {
    cortarMotores(NO_LLEGA);
  }
}

void tareaMarcha(void *) {
  TickType_t siguiente = xTaskGetTickCount();
  for (;;) {
    vTaskDelayUntil(&siguiente, pdMS_TO_TICKS(PERIODO_MARCHA_MS));
    CandadoMarcha candado;
    pasoMarcha();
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
  candadoMarcha = xSemaphoreCreateMutex();
  // Núcleo 1 y más prioridad que el bucle: el dibujo no la frena
  xTaskCreatePinnedToCore(tareaMarcha, "marcha", 4096, nullptr, 3, nullptr, 1);
}

bool marchaActiva() {
  CandadoMarcha candado;
  return enMarcha;
}

// Recorrido de cada rueda, en milímetros y con signo
void empezarMarcha(float izqMm, float derMm, bool giro) {
  CandadoMarcha candado;
  long izq, der;
  leerCuentas(izq, der);
  ruedaIzq.objetivoMm = izqMm;
  ruedaDer.objetivoMm = derMm;
  ruedaIzq.inicio = izq;
  ruedaDer.inicio = der;
  ruedaIzq.hechoMm = ruedaDer.hechoMm = 0;
  ruedaIzq.fuerza = ruedaDer.fuerza = 0;
  ruedaIzq.llegada = ruedaDer.llegada = false;
  girandoSitio = giro;
  inicioMarchaMs = millis();
  ruedaIzq.referencia = izq;
  ruedaDer.referencia = der;
  ruedaIzq.ultimoMovimiento = ruedaDer.ultimoMovimiento = inicioMarchaMs;
  // Tiempo de sobra: si se pasa, algo falla
  limiteMarchaMs = 3000 + max(fabsf(izqMm), fabsf(derMm)) * 20;
  avisoMarcha = SIN_AVISO;
  enMarcha = true;
}

void avanzarRuedas(float mm) { empezarMarcha(mm, mm, false); }

// Positivo: a la derecha. Cada rueda recorre un arco en sentido contrario
void girarRuedas(float grados) {
  float arco = PI * SEPARACION_MM * grados / 360.0;
  empezarMarcha(arco, -arco, true);
}

void pararMarcha() {
  CandadoMarcha candado;
  cortarMotores(TERMINADO);
}

// Devuelve el aviso pendiente, una sola vez. recorridoMm: media con signo
AvisoMarcha recogerAviso(float &recorridoMm, bool &fueGiro) {
  CandadoMarcha candado;
  AvisoMarcha aviso = avisoMarcha;
  avisoMarcha = SIN_AVISO;
  float izq = ruedaIzq.hechoMm * (ruedaIzq.objetivoMm >= 0 ? 1 : -1);
  float der = ruedaDer.hechoMm * (ruedaDer.objetivoMm >= 0 ? 1 : -1);
  recorridoMm = (izq + der) / 2;
  fueGiro = girandoSitio;
  return aviso;
}
