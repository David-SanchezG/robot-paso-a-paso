// Paso 1 de 40: la pantalla se enciende
#include "SPI.h"
#include "Adafruit_GFX.h"
#include "Adafruit_ILI9341.h"

// 1. Pines que usamos
const int PIN_DC = 9,    PIN_CS = 10;
const int PIN_MOSI = 11, PIN_SCK = 12;

// El -1 indica que RESET va al pin RST de la placa
Adafruit_ILI9341 tft(&SPI, PIN_DC, PIN_CS, -1);

void setup() {
  // 2. Arrancar la pantalla
  SPI.begin(PIN_SCK, -1, PIN_MOSI, PIN_CS);
  tft.begin(20000000);   // 20 MHz
  tft.setRotation(1);    // horizontal: 320 x 240
  tft.fillScreen(ILI9341_BLACK);

  // 3. Escribir hola
  tft.setTextColor(ILI9341_WHITE);
  tft.setTextSize(8);
  tft.setCursor(68, 72);
  tft.print("HOLA");
}

void loop() {
  // Contador: si vuelve a 0, la placa se ha reiniciado
  tft.setTextColor(ILI9341_GREEN, ILI9341_BLACK);
  tft.setTextSize(2);
  tft.setCursor(68, 170);
  tft.printf("Encendido: %lu s ", millis() / 1000);
  delay(1000);
}
