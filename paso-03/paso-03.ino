// Paso 3 de 40: parpadea y mira a los lados
#include "SPI.h"
#include "Adafruit_GFX.h"
#include "Adafruit_ILI9341.h"

// Pines del paso 1
const int PIN_DC = 9,    PIN_CS = 10;
const int PIN_MOSI = 11, PIN_SCK = 12;

// Velocidad de la pantalla. Si salen rayas o errores, bajar a 20000000
const uint32_t VELOCIDAD_SPI = 40000000;

// Medidas de los ojos, en puntos
const int OJO_ANCHO = 68, OJO_ALTO = 92, OJO_RADIO = 30;
const int OJO_ALTO_CERRADO = 4;
const uint16_t OJO_COLOR = 0x7F9C;   // turquesa

// Centro de la pantalla y distancia a cada ojo
const int CENTRO_X = 160, CENTRO_Y = 120;
const int SEPARACION = 60;

// Zona de memoria donde se dibuja antes de enviarlo a la pantalla
const int LIENZO_X = 40, LIENZO_Y = 70;
const int LIENZO_ANCHO = 240, LIENZO_ALTO = 100;

// Animación (tiempos en milisegundos)
const unsigned long FOTOGRAMA_MS = 30;
const unsigned long PARPADEO_MS = 200;
const long PARPADEO_MIN = 2000, PARPADEO_MAX = 5000;
const long MIRADA_MIN = 1000, MIRADA_MAX = 3000;
const int MIRADA_TOPE = 22;              // puntos a cada lado
const float SUAVIDAD = 0.25;             // parte del camino por fotograma

Adafruit_ILI9341 tft(&SPI, PIN_DC, PIN_CS, -1);
GFXcanvas16 lienzo(LIENZO_ANCHO, LIENZO_ALTO);

float miradaActual = 0;
int miradaDestino = 0;
unsigned long ultimoFotograma = 0;
unsigned long proximaMirada = 0;
unsigned long proximoParpadeo = 0;
unsigned long inicioParpadeo = 0;
bool parpadeando = false;

// Alto del ojo en este momento: baja hasta casi nada y vuelve a subir
int altoParpadeo(unsigned long ahora) {
  if (!parpadeando) return OJO_ALTO;
  unsigned long t = ahora - inicioParpadeo;
  if (t >= PARPADEO_MS) {
    parpadeando = false;
    proximoParpadeo = ahora + random(PARPADEO_MIN, PARPADEO_MAX + 1);
    return OJO_ALTO;
  }
  float cierre = 1.0 - fabs(2.0 * t / PARPADEO_MS - 1.0);   // 0, 1, 0
  return OJO_ALTO - (int)(cierre * (OJO_ALTO - OJO_ALTO_CERRADO));
}

void dibujarOjo(int centroX, int alto) {
  // Coordenadas dentro del lienzo, no de la pantalla
  int x = centroX - LIENZO_X - OJO_ANCHO / 2;
  int y = CENTRO_Y - LIENZO_Y - alto / 2;
  lienzo.fillRoundRect(x, y, OJO_ANCHO, alto, OJO_RADIO, OJO_COLOR);
}

void dibujarCara(unsigned long ahora) {
  int alto = altoParpadeo(ahora);
  int mirada = round(miradaActual);

  lienzo.fillScreen(ILI9341_BLACK);
  dibujarOjo(CENTRO_X - SEPARACION + mirada, alto);   // izquierdo
  dibujarOjo(CENTRO_X + SEPARACION + mirada, alto);   // derecho

  // Se envía todo de golpe: así no hay destellos
  tft.drawRGBBitmap(LIENZO_X, LIENZO_Y, lienzo.getBuffer(),
                    LIENZO_ANCHO, LIENZO_ALTO);
}

void animar() {
  unsigned long ahora = millis();
  if (ahora - ultimoFotograma < FOTOGRAMA_MS) return;
  ultimoFotograma = ahora;

  if ((long)(ahora - proximaMirada) >= 0) {
    miradaDestino = random(-MIRADA_TOPE, MIRADA_TOPE + 1);
    proximaMirada = ahora + random(MIRADA_MIN, MIRADA_MAX + 1);
  }
  miradaActual += (miradaDestino - miradaActual) * SUAVIDAD;

  if (!parpadeando && (long)(ahora - proximoParpadeo) >= 0) {
    parpadeando = true;
    inicioParpadeo = ahora;
  }

  dibujarCara(ahora);
}

void setup() {
  Serial.begin(115200);

  SPI.begin(PIN_SCK, -1, PIN_MOSI, PIN_CS);
  tft.begin(VELOCIDAD_SPI);
  tft.setRotation(1);    // horizontal: 320 x 240
  tft.fillScreen(ILI9341_BLACK);

  if (lienzo.getBuffer() == nullptr) {
    Serial.println("Sin memoria para el dibujo");
  }

  proximoParpadeo = millis() + random(PARPADEO_MIN, PARPADEO_MAX + 1);
}

void loop() {
  animar();
}
