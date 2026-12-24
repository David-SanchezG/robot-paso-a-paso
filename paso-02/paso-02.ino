// Paso 2 de 40: tiene ojos
#include "SPI.h"
#include "Adafruit_GFX.h"
#include "Adafruit_ILI9341.h"

// Pines del paso 1
const int PIN_DC = 9,    PIN_CS = 10;
const int PIN_MOSI = 11, PIN_SCK = 12;

// Medidas de los ojos, en puntos
const int OJO_ANCHO = 68, OJO_ALTO = 92, OJO_RADIO = 30;
const uint16_t OJO_COLOR = 0x7F9C;   // turquesa

// Centro de la pantalla y distancia a cada ojo
const int CENTRO_X = 160, CENTRO_Y = 120;
const int SEPARACION = 60;

Adafruit_ILI9341 tft(&SPI, PIN_DC, PIN_CS, -1);

void dibujarOjo(int centroX) {
  // Se indica la esquina superior izquierda
  int x = centroX - OJO_ANCHO / 2;
  int y = CENTRO_Y - OJO_ALTO / 2;
  tft.fillRoundRect(x, y, OJO_ANCHO, OJO_ALTO, OJO_RADIO, OJO_COLOR);
}

void setup() {
  SPI.begin(PIN_SCK, -1, PIN_MOSI, PIN_CS);
  tft.begin(20000000);   // 20 MHz
  tft.setRotation(1);    // horizontal: 320 x 240
  tft.fillScreen(ILI9341_BLACK);

  dibujarOjo(CENTRO_X - SEPARACION);   // izquierdo
  dibujarOjo(CENTRO_X + SEPARACION);   // derecho
}

void loop() {
  // Vacío: los ojos se quedan quietos
}
