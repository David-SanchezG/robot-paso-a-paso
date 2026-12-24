// Paso 7 de 40: se duerme a oscuras
#include "SPI.h"
#include "Wire.h"
#include "BH1750.h"
#include "Adafruit_GFX.h"
#include "Adafruit_ILI9341.h"

// Pines del paso 1
const int PIN_DC = 9,    PIN_CS = 10;
const int PIN_MOSI = 11, PIN_SCK = 12;

// Pulsador del paso 5: entre el pin 14 y masa
const int PIN_BOTON = 14;
const unsigned long REBOTE_MS = 30;   // tiempo en que se ignoran cambios

// Sensor táctil TTP223 del paso 6: da un uno mientras se toca
const int PIN_TACTIL = 48;
const unsigned long CALIBRADO_MS = 500;     // al encender, sin tocar
const unsigned long GUSTO_MS = 1500;        // dura tras soltar
const int OJO_ALTO_GUSTO = 40;              // ojos entornados de gusto

// Sensor de luz BH1750 del paso 7
const int PIN_SDA = 8, PIN_SCL = 18;
const uint8_t LUZ_DIRECCION = 0x23;
const float LUX_DORMIR = 5.0;               // por debajo, está oscuro
const float LUX_DESPERTAR = 15.0;           // por encima, hay luz
const unsigned long OSCURO_MS = 3000;       // tiempo a oscuras para dormir
const unsigned long LEER_LUZ_MS = 200;
const unsigned long INFORMAR_LUZ_MS = 1000;
const unsigned long Z_MS = 2000;            // lo que tarda la Z en subir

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

// Las seis caras, en el orden de los números 1 a 6
enum Cara { NORMAL, FELIZ, TRISTE, ENFADADO, SORPRESA, SUENO, TOTAL_CARAS };
const char *NOMBRES[TOTAL_CARAS] = {
  "normal", "feliz", "triste", "enfadado", "sorpresa", "sueño"
};

// El ojo de sorpresa es más grande y del todo redondo
const int SORPRESA_ANCHO = 98, SORPRESA_ALTO = 98, SORPRESA_RADIO = 49;
const int SORPRESA_TOPE = 10;            // mira menos, para caber

Adafruit_ILI9341 tft(&SPI, PIN_DC, PIN_CS, -1);
GFXcanvas16 lienzo(LIENZO_ANCHO, LIENZO_ALTO);
BH1750 sensorLuz(LUZ_DIRECCION);

int caraElegida = NORMAL;
float miradaActual = 0;
int miradaDestino = 0;
unsigned long ultimoFotograma = 0;
unsigned long proximaMirada = 0;
unsigned long proximoParpadeo = 0;
unsigned long inicioParpadeo = 0;
bool parpadeando = false;

bool botonPulsado = false;
unsigned long cambioBoton = 0;
unsigned long pulsaciones = 0;

bool tocando = false;
bool acariciado = false;          // tocando o recién soltado
unsigned long finToque = 0;
unsigned long caricias = 0;

bool hayLuz = false;              // true si el sensor responde
bool dormido = false;
bool contandoOscuro = false;
unsigned long inicioOscuro = 0;
unsigned long ultimaLuz = 0;
unsigned long ultimoInforme = 0;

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

// Dibuja el ojo y después tapa con negro lo que sobra
void dibujarOjo(int centroX, int alto, int cara, bool izquierdo) {
  int ancho = OJO_ANCHO, radio = OJO_RADIO;
  if (cara == SORPRESA) {
    ancho = SORPRESA_ANCHO;
    radio = SORPRESA_RADIO;
    alto = alto * SORPRESA_ALTO / OJO_ALTO;   // parpadea en proporción
  }

  // Coordenadas dentro del lienzo, no de la pantalla
  int cx = centroX - LIENZO_X;
  int x = cx - ancho / 2;
  int y = CENTRO_Y - LIENZO_Y - alto / 2;
  lienzo.fillRoundRect(x, y, ancho, alto, radio, OJO_COLOR);

  int izq = x - 1, der = x + ancho, arriba = y - 1;
  int bajada = y + alto * 45 / 100;           // punta de los triángulos

  if (cara == FELIZ) {
    // Círculo negro que tapa la parte de abajo
    int r = ancho * 7 / 10;
    lienzo.fillCircle(cx, y + alto * 6 / 10 + r, r, ILI9341_BLACK);
  } else if (cara == TRISTE || cara == ENFADADO) {
    // Triste tapa la esquina de fuera; enfadado, la de dentro
    bool tapaIzquierda = (cara == TRISTE) ? izquierdo : !izquierdo;
    int esquina = tapaIzquierda ? izq : der;
    lienzo.fillTriangle(izq, arriba, der, arriba, esquina, bajada,
                        ILI9341_BLACK);
  } else if (cara == SUENO) {
    lienzo.fillRect(izq, arriba, ancho + 2, alto / 2 + 1, ILI9341_BLACK);
  }
}

// Ojos cerrados como dos líneas y una Z que sube entre ellos
void dibujarDormido(unsigned long ahora) {
  int y = CENTRO_Y - LIENZO_Y;
  int izq = CENTRO_X - SEPARACION - LIENZO_X - OJO_ANCHO / 2;
  int der = CENTRO_X + SEPARACION - LIENZO_X - OJO_ANCHO / 2;
  lienzo.fillRect(izq, y, OJO_ANCHO, OJO_ALTO_CERRADO, OJO_COLOR);
  lienzo.fillRect(der, y, OJO_ANCHO, OJO_ALTO_CERRADO, OJO_COLOR);

  int subida = (ahora % Z_MS) * (LIENZO_ALTO - 24) / Z_MS;   // Z de 24 de alto
  lienzo.setTextSize(3);
  lienzo.setTextColor(OJO_COLOR);
  lienzo.setCursor(CENTRO_X - LIENZO_X - 9, LIENZO_ALTO - 24 - subida);
  lienzo.print("Z");
}

void dibujarCara(unsigned long ahora) {
  int alto = altoParpadeo(ahora);
  int cara = caraElegida;
  if (acariciado) {               // la caricia manda sobre la cara elegida
    cara = FELIZ;
    alto = min(alto, OJO_ALTO_GUSTO);
  }
  int mirada = round(miradaActual);
  if (cara == SORPRESA) mirada = constrain(mirada, -SORPRESA_TOPE, SORPRESA_TOPE);

  lienzo.fillScreen(ILI9341_BLACK);
  if (dormido) {
    dibujarDormido(ahora);
  } else {
    dibujarOjo(CENTRO_X - SEPARACION + mirada, alto, cara, true);
    dibujarOjo(CENTRO_X + SEPARACION + mirada, alto, cara, false);
  }

  // Se envía todo de golpe: así no hay destellos
  tft.drawRGBBitmap(LIENZO_X, LIENZO_Y, lienzo.getBuffer(),
                    LIENZO_ANCHO, LIENZO_ALTO);
}

void ponerCara(int cara) {
  caraElegida = cara;
  Serial.print("Cara: ");
  Serial.println(NOMBRES[cara]);
}

// Lee lo que se escribe en el monitor serie
void leerOrdenes() {
  while (Serial.available() > 0) {
    char tecla = Serial.read();
    if (tecla >= '1' && tecla <= '6') ponerCara(tecla - '1');
  }
}

// Antirrebote: tras un cambio, se ignora el botón durante un momento
void leerBoton() {
  unsigned long ahora = millis();
  if (ahora - cambioBoton < REBOTE_MS) return;

  bool pulsado = (digitalRead(PIN_BOTON) == LOW);   // pulsado = cero
  if (pulsado == botonPulsado) return;
  botonPulsado = pulsado;
  cambioBoton = ahora;

  if (pulsado) {
    pulsaciones++;
    Serial.print("Pulsación ");
    Serial.println(pulsaciones);
    ponerCara((caraElegida + 1) % TOTAL_CARAS);
  }
}

void dormir() {
  dormido = true;
  Serial.println("A dormir");
}

void despertar() {
  dormido = false;
  Serial.println("Despierto");
}

void leerTactil() {
  unsigned long ahora = millis();
  if (ahora < CALIBRADO_MS) return;

  bool toque = (digitalRead(PIN_TACTIL) == HIGH);
  if (toque && !tocando) {
    caricias++;
    Serial.print("Caricia ");
    Serial.println(caricias);
    acariciado = true;
    contandoOscuro = false;
    if (dormido) despertar();
  }
  if (!toque && tocando) finToque = ahora;
  tocando = toque;

  if (acariciado && !tocando && ahora - finToque >= GUSTO_MS) {
    acariciado = false;           // vuelve la cara anterior
  }
}

void leerLuz() {
  if (!hayLuz) return;
  unsigned long ahora = millis();
  if (ahora - ultimaLuz < LEER_LUZ_MS) return;
  ultimaLuz = ahora;

  float lux = sensorLuz.readLightLevel();
  if (lux < 0) return;            // lectura fallida

  if (ahora - ultimoInforme >= INFORMAR_LUZ_MS) {
    ultimoInforme = ahora;
    Serial.print("Luz: ");
    Serial.print(lux);
    Serial.println(" lux");
  }

  // Una caricia lo despierta y reinicia la cuenta
  if (acariciado) {
    contandoOscuro = false;
    return;
  }

  if (lux < LUX_DORMIR) {
    if (!contandoOscuro) {
      contandoOscuro = true;
      inicioOscuro = ahora;
    }
    if (!dormido && ahora - inicioOscuro >= OSCURO_MS) dormir();
  } else {
    contandoOscuro = false;
    if (dormido && lux > LUX_DESPERTAR) despertar();
  }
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
  pinMode(PIN_BOTON, INPUT_PULLUP);   // resistencia interna: en alto
  pinMode(PIN_TACTIL, INPUT_PULLDOWN);  // sin sensor, se lee cero

  SPI.begin(PIN_SCK, -1, PIN_MOSI, PIN_CS);
  tft.begin(VELOCIDAD_SPI);
  tft.setRotation(1);    // horizontal: 320 x 240
  tft.fillScreen(ILI9341_BLACK);

  Wire.begin(PIN_SDA, PIN_SCL);
  hayLuz = sensorLuz.begin(BH1750::CONTINUOUS_HIGH_RES_MODE,
                           LUZ_DIRECCION, &Wire);
  if (!hayLuz) {
    Serial.println("No encuentro el sensor de luz. Sigo sin él.");
  }

  if (lienzo.getBuffer() == nullptr) {
    Serial.println("Sin memoria para el dibujo");
  }

  proximoParpadeo = millis() + random(PARPADEO_MIN, PARPADEO_MAX + 1);
  Serial.println("Escribe un número del 1 al 6 para cambiar de cara");
}

void loop() {
  leerOrdenes();
  leerBoton();
  leerTactil();
  leerLuz();
  animar();
}
