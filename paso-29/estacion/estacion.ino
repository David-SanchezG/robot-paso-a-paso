// Base de carga (paso 29): dos faros infrarrojos para que el robot vuelva.
// Placa ESP32-C3 SuperMini. Los 5 V de los contactos no pasan por ella.

const int PIN_FARO_IZQ = 4;          // el que el robot ve a su izquierda
const int PIN_FARO_DER = 5;
const uint32_t PORTADORA_HZ = 38000; // lo que esperan los TSOP38238
const uint8_t BITS = 8;
const int MITAD = 128;               // portadora encendida y apagada
const uint32_t RAFAGA_US = 600;
const uint32_t HUECO_IZQ_US = 600;   // periodo 1200
const uint32_t HUECO_DER_US = 1200;  // periodo 1800
const uint32_t SILENCIO_MS = 25;     // entre un faro y el otro

// Tres ráfagas seguidas. Las esperas son de milésimas
void grupo(int pin, uint32_t huecoUs) {
  for (int i = 0; i < 3; i++) {
    ledcWrite(pin, MITAD);
    delayMicroseconds(RAFAGA_US);
    ledcWrite(pin, 0);
    if (i < 2) delayMicroseconds(huecoUs);
  }
}

void setup() {
  ledcAttach(PIN_FARO_IZQ, PORTADORA_HZ, BITS);
  ledcAttach(PIN_FARO_DER, PORTADORA_HZ, BITS);
  ledcWrite(PIN_FARO_IZQ, 0);
  ledcWrite(PIN_FARO_DER, 0);
}

void loop() {
  grupo(PIN_FARO_IZQ, HUECO_IZQ_US);
  delay(SILENCIO_MS);
  grupo(PIN_FARO_DER, HUECO_DER_US);
  delay(SILENCIO_MS);
}
