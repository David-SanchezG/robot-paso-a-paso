// Palabra de activación del paso 30, con la biblioteca ESP_SR del núcleo.
// Se usa su función de arranque (sr_start) con una función de relleno
// propia: así el mismo audio sirve para la palabra y para las palmadas.
// Todo se reconoce dentro de la placa: el sonido no sale de ella.
#pragma once
#include <Arduino.h>
#include <ESP_SR.h>                  // así se enlaza la biblioteca
#include "esp_partition.h"
#include "freertos/stream_buffer.h"

const unsigned long ECO_VOZ_MS = 150;       // silencio tras su propio sonido
const size_t FLUJO_BYTES = 16000;           // medio segundo de micrófono

// Órdenes en inglés que entiende después de la palabra
enum OrdenVoz { VOZ_PARA, VOZ_VEN, VOZ_VUELTA, VOZ_BAILA };
static const sr_cmd_t ORDENES_VOZ[] = {
  { VOZ_PARA,   "stop" },
  { VOZ_PARA,   "stop now" },
  { VOZ_VEN,    "come here" },
  { VOZ_VUELTA, "turn around" },
  { VOZ_BAILA,  "dance for me" },
};

enum AvisoVoz { PALABRA_OIDA, ORDEN_OIDA, FIN_ESCUCHA };
struct EventoVoz {
  AvisoVoz aviso;
  int orden;
};

bool hayVoz = false;                        // el reconocedor está en marcha
QueueHandle_t colaVoz = nullptr;            // avisos para el bucle
StreamBufferHandle_t flujoMicro = nullptr;  // copia para las palmadas
static volatile bool esperandoOrden = false;

// ESP_SR pide audio: 16 bits, dos canales, el micrófono en el izquierdo
static esp_err_t rellenarVoz(void *, void *salida, size_t largo,
                             size_t *leidos, uint32_t) {
  size_t n = audio.readBytes((char *)salida, largo);
  *leidos = n;
  if (n == 0) return ESP_FAIL;
  const int16_t *estereo = (const int16_t *)salida;
  size_t tramas = n / (2 * sizeof(int16_t));
  static int16_t mono[128];
  for (size_t i = 0; i < tramas; i += 128) {
    size_t k = min((size_t)128, tramas - i);
    for (size_t j = 0; j < k; j++) mono[j] = estereo[2 * (i + j)];
    xStreamBufferSend(flujoMicro, mono, k * sizeof(int16_t), 0);
  }
  // Mientras suena el altavoz, al reconocedor le llega silencio
  if (sonando || millis() - finSonido < ECO_VOZ_MS) memset(salida, 0, n);
  return ESP_OK;
}

static void avisarVoz(AvisoVoz aviso, int orden) {
  EventoVoz e = {aviso, orden};
  xQueueSend(colaVoz, &e, 0);
}

// Lo llama la biblioteca desde su tarea: solo cambia de modo y avisa
static void alOirVoz(void *, sr_event_t evento, int orden, int) {
  if (evento == SR_EVENT_WAKEWORD || evento == SR_EVENT_WAKEWORD_CHANNEL) {
    if (esperandoOrden) return;
    esperandoOrden = true;
    sr_set_mode(SR_MODE_COMMAND);
    avisarVoz(PALABRA_OIDA, -1);
  } else if (evento == SR_EVENT_COMMAND) {
    esperandoOrden = false;
    sr_set_mode(SR_MODE_WAKEWORD);
    avisarVoz(ORDEN_OIDA, orden);
  } else if (evento == SR_EVENT_TIMEOUT) {
    esperandoOrden = false;
    sr_set_mode(SR_MODE_WAKEWORD);
    avisarVoz(FIN_ESCUCHA, -1);
  }
}

// Sin PSRAM o sin el modelo grabado no se intenta: el robot sigue sin voz
void iniciarVoz() {
  const esp_partition_t *p = esp_partition_find_first(
    ESP_PARTITION_TYPE_DATA, ESP_PARTITION_SUBTYPE_DATA_SPIFFS, "model");
  uint32_t principio = 0xFFFFFFFF;
  if (p != nullptr) esp_partition_read(p, 0, &principio, sizeof(principio));
  if (!psramFound()) {
    Serial.println("Sin PSRAM: elige PSRAM OPI. Sigo sin voz.");
    return;
  }
  if (p == nullptr || principio == 0xFFFFFFFF) {
    Serial.println("Falta el modelo de voz: revisa la partición ESP SR 16M");
    return;
  }
  colaVoz = xQueueCreate(4, sizeof(EventoVoz));
  flujoMicro = xStreamBufferCreate(FLUJO_BYTES, 1);
  if (colaVoz == nullptr || flujoMicro == nullptr) return;
  // El I2S sigue a 32 bits; lo leído se entrega convertido a 16
  if (!audio.configureRX(MUESTRAS_POR_SEGUNDO, I2S_DATA_BIT_WIDTH_32BIT,
                         I2S_SLOT_MODE_STEREO, I2S_RX_TRANSFORM_32_TO_16)) {
    Serial.println("No puedo leer el micrófono a 16 bits. Sigo sin voz.");
    return;
  }
  audio.setTimeout(1000);
  hayVoz = sr_start(rellenarVoz, nullptr, SR_CHANNELS_STEREO, SR_MODE_WAKEWORD,
                    "MN", ORDENES_VOZ,
                    sizeof(ORDENES_VOZ) / sizeof(ORDENES_VOZ[0]),
                    alOirVoz, nullptr) == ESP_OK;
  if (hayVoz) {
    Serial.println("Voz lista: di \"Hi ESP\"");
  } else {
    audio.configureRX(MUESTRAS_POR_SEGUNDO, I2S_DATA_BIT_WIDTH_32BIT,
                      I2S_SLOT_MODE_STEREO, I2S_RX_TRANSFORM_NONE);
    Serial.println("El reconocedor no arranca. Sigo sin voz.");
  }
}
