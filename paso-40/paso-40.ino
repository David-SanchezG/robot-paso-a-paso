// Paso 38 de 40: conversa sin internet
#include "SPI.h"
#include "WiFi.h"
#include <WebServer.h>
#include <ESPmDNS.h>
#include "pagina.h"       // la página del móvil
#include <time.h>
#include "secretos.h"     // nombre y clave de tu wifi
#include "Wire.h"
#include "BH1750.h"
#include "Adafruit_BME280.h"
#include "distancia.h"
#include "Adafruit_MPU6050.h"
#include "ESP_I2S.h"
#include "Preferences.h"
#include <math.h>
#include "esp_sleep.h"
#include "Adafruit_GFX.h"
#include "Adafruit_ILI9341.h"
#include "bus.h"
#include "servos.h"

// Pines del paso 1
const int PIN_DC = 9,    PIN_CS = 10;
const int PIN_MOSI = 11, PIN_SCK = 12;

// Pulsador del paso 5: entre el pin 14 y masa
const int PIN_BOTON = 14;
const unsigned long REBOTE_MS = 30;   // tiempo en que se ignoran cambios
const unsigned long DOBLE_CLIC_MS = 500;      // dos pulsaciones seguidas
const unsigned long CUENTA_PASEO_MS = 3000;   // para apartar la mano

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

// Amplificador MAX98357A del paso 8
const int PIN_BCLK = 5, PIN_LRC = 6, PIN_DIN = 7;
// BCLK y LRC los comparte el micrófono, que responde por SD
const int PIN_SD = 15;
const uint32_t MUESTRAS_POR_SEGUNDO = 16000;
const float VOLUMEN_MAXIMO = 0.30;           // el volumen 10
const int VOLUMEN_INICIAL = 5;               // de 0 a 10: un 15 %
const int RAMPA = 160;                       // 10 ms de entrada y salida
const int TROZO = 256;                       // muestras por envío
const int SILENCIO_FINAL = 2048;             // limpia la cola de salida

// Sonidos: cada uno son dos notas
enum Sonido { SALUDO, BOTON, CARICIA, DORMIR, DESPERTAR, EN_PUNTO, SUSTO, MAREO, AVISO_BATERIA,
              NEGAR, BAILE, ESCUCHA, TOTAL_SONIDOS };
struct Nota { float hercios; int ms; };
const Nota MELODIAS[TOTAL_SONIDOS][2] = {
  { {523, 150}, {784, 250} },   // saludo
  { {880,  60}, {880,   0} },   // botón (una sola nota)
  { {659, 120}, {988, 200} },   // caricia
  { {440, 250}, {262, 400} },   // dormir
  { {392, 120}, {659, 180} },   // despertar
  { {988, 120}, {1319, 250} },  // en punto
  { {1568, 90}, {1568,   0} },  // susto (una sola nota)
  { {700, 200}, {350,  350} },  // mareo
  { {330, 200}, {220,  300} },  // batería baja
  { {392, 150}, {262,  250} },  // negar
  { {659, 150}, {1047, 250} },  // bailar
  { {1175,  70}, {1175,   0} }  // te escucho (corto)
};

// Hora por internet del paso 9
// Zona de la España peninsular: cambia sola entre invierno y verano
const char *ZONA = "CET-1CEST,M3.5.0,M10.5.0/3";
const unsigned long LARGA_MS = 1000;            // pulsación larga
const unsigned long INFO_MS = 3000;             // lo que dura cada pantalla
const unsigned long REINTENTO_WIFI_MS = 30000;  // si no conecta, insiste

// Sensor BME280 del paso 10, en los mismos cables que el de luz
const uint8_t CLIMA_DIRECCION = 0x76;       // la de casi todos los módulos
const uint8_t CLIMA_DIRECCION_2 = 0x77;     // la de algunos
const unsigned long LEER_CLIMA_MS = 10000;
const float CALOR_C = 28.0;                 // por encima, cara de agobio
const float FRIO_C = 16.0;                  // por debajo, tirita
const int TEMBLOR = 3;                      // puntos a cada lado

// Radar HLK-LD2410C del paso 11: su salida da un uno si hay alguien
const int PIN_RADAR = 38;
const unsigned long SALUDAR_TRAS_MS = 60000;      // ausencia para saludar
const unsigned long DORMIR_SIN_NADIE_MS = 120000; // ausencia para dormirse
const unsigned long SALUDO_FELIZ_MS = 3000;

// Sensores de distancia VL53L1X: pasos 12 y 21 (ver distancia.h)
const uint32_t MEDIR_MS = 50;              // una medida cada 50 ms
const int LEJOS_MM = 500;                  // empiezan a crecer los ojos
const int BIZCO_MM = 150;                  // por debajo, se juntan
const int SUSTO_MM = 80;                   // por debajo, sorpresa y pitido
const int FIN_SUSTO_MM = 100;              // margen para que no dude
const int SIN_OBJETO_MM = 2000;
const int FALLOS_SIN_OBJETO = 5;           // medidas malas seguidas
const int CRECE_ANCHO = 24, CRECE_ALTO = 8;
const int SEPARACION_BIZCO = 50;
const unsigned long INFORMAR_DISTANCIA_MS = 500;

// Sensor de movimiento MPU-6050 del paso 13 (dirección 0x68)
const uint8_t MOVIMIENTO_DIRECCION = 0x68;
// Según cómo coloques el módulo, cambia un 1 por -1
const int SIGNO_X = 1;                  // ojos a izquierda y derecha
const int SIGNO_Y = 1;                  // ojos arriba y abajo
const float GRAVEDAD = 9.81;
const unsigned long LEER_MOVIMIENTO_MS = 20;
const unsigned long INFORMAR_MOVIMIENTO_MS = 1000;
const float MUEVE_MS2 = 1.2;            // cambio que ya es movimiento
const float MUEVE_GIRO = 0.5;           // giro, en radianes por segundo
const float SACUDIDA_MS2 = 6.0;         // tirón fuerte
const int SACUDIDAS = 3;                // tirones para marearse
const unsigned long VENTANA_SACUDIDA_MS = 800;
const unsigned long MAREO_MS = 2000;
const float GIRO_MAREO = 0.012;         // vueltas de los ojos
const unsigned long REPOSO_MS = 1000;   // quieto antes de cogerlo
const unsigned long COGER_MS = 200;     // tiempo que se observa
const int MUESTRAS_COGER = 5;           // menos, es solo un golpe
const unsigned long SORPRESA_MS = 1500;
const float INCLINACION_MINIMA = 0.8;   // por debajo, no resbalan
const float PUNTOS_POR_MS2 = 10.0;
const int RESBALA_TOPE = 40;            // puntos como mucho

// Micrófono INMP441 del paso 14
const int BLOQUE = 160;                     // 10 ms de sonido
const float FACTOR_PALMADA = 6.0;           // veces sobre el fondo
const long PICO_MINIMO = 60000;             // de 8388607 posibles
const unsigned long PALMADA_MAX_MS = 150;   // si dura más, es ruido
const unsigned long DOBLE_MIN_MS = 150;     // antes, es un eco
const unsigned long DOBLE_MAX_MS = 700;     // después, son dos sueltas
const unsigned long OIDO_SORDO_MS = 300;    // tras su propio sonido
const unsigned long MIRAR_LADOS_MS = 1500;
const int MIRAR_LADOS_PUNTOS = 35;
const unsigned long INFORMAR_SONIDO_MS = 500;

// Paso 30: después de la palabra
const unsigned long ESCUCHA_MS = 6000;      // lo que espera una orden
const unsigned long ABRE_OJOS_MS = 700;
const char *VEN_CM = "30";                  // "come here": avanza esto
const char *MEDIA_VUELTA = "180";           // "turn around"

// Ajustes que recuerda desde el paso 15
const int NOMBRE_MAXIMO = 12;
const char *NOMBRE_INICIAL = "Robot";
const unsigned long GUARDAR_CARA_MS = 5000;   // tras el último cambio
const unsigned long VER_NOMBRE_MS = 2000;

// Batería del paso 17: divisor de 100 k y 47 k en el pin 1
const int PIN_BATERIA = 1;
const float DIVISOR = (100.0 + 47.0) / 47.0;
const float CALIBRACION_BATERIA = 1.000;    // multímetro entre lo que marca
const int MUESTRAS_BATERIA = 16;
const unsigned long LEER_BATERIA_MS = 500;
const unsigned long INFORMAR_BATERIA_MS = 5000;
const float SIN_BATERIA_V = 3.0;            // menos: sin divisor o por USB
const float BAJA_V = 6.8;                   // avisa
const float RECUPERADA_V = 7.0;             // deja de avisar
const unsigned long BAJA_MS = 2000;
const unsigned long AVISO_BATERIA_MS = 60000;
const float APAGAR_V = 6.4;                 // se duerme del todo
const unsigned long APAGAR_MS = 5000;
// Paso 32: la Pi se apaga antes que la placa
const float APAGAR_PI_V = 6.6;              // pide apagar la Pi
const unsigned long APAGAR_PI_MS = 5000;    // tiempo por debajo
const unsigned long BOTON_APAGAR_MS = 5000; // botón mantenido
// Tabla orientativa de tensión y carga para una batería 2S
const int PUNTOS_TABLA = 9;
const float TABLA_V[PUNTOS_TABLA] = {6.4, 6.8, 7.0, 7.2, 7.4, 7.6, 7.9, 8.2, 8.4};
const int TABLA_PC[PUNTOS_TABLA] = {0, 5, 12, 25, 40, 55, 75, 90, 100};

// Cabeza del paso 19: cuándo y cuánto mira
const long GIRO_CADA_MIN = 6000, GIRO_CADA_MAX = 14000;
const int GIRO_MIN = 20, GIRO_MAX = 45;           // grados
const unsigned long GIRO_DURA_MS = 2500;          // antes de volver
const unsigned long OJOS_ANTES_MS = 300;          // los ojos van delante
const unsigned long PAUSA_ORDEN_MS = 10000;
const unsigned long PAUSA_PALMADAS_MS = 5000;
const float PUNTOS_POR_GRADO = 0.8;

// Paso 20: cabeza
const float MIRA_DORMIDO = -20.0;            // grados hacia abajo
const unsigned long PAUSA_INCLINA_MS = 10000;

// Paso 21: seguir la mano
const int SEGUIR_MINIMO_MM = 50, SEGUIR_MAXIMO_MM = 500;
const int DIFERENCIA_MM = 30;                // menos: se queda quieta
const float PASO_SEGUIR = 4.0;               // grados cada vez
const unsigned long SEGUIR_CADA_MS = 150;
const unsigned long PERDIDA_MS = 3000;       // sin mano: al frente
const int SIGNO_SEGUIR = 1;                  // -1 si huye de la mano

// Paso 23: acercarse de golpe asusta
const int GOLPE_MM = 200;                    // cuánto se acerca de golpe
const int GOLPE_CERCA_MM = 200;              // y hasta dónde llega
const unsigned long GOLPE_CADA_MS = 100;     // compara con hace 300 ms
const unsigned long DESCANSO_GESTO_MS = 3000;

// Paso 24: órdenes de marcha
const float AVANCE_MAXIMO_CM = 100.0;
const float RECTO_CM = 100.0;             // orden "recto"
const float GIRO_MAXIMO = 360.0;
// Paso 26: pasear esquivando
const float TRAMO_MM = 2000;                 // avance de cada vez
const float MIRAR_GRADOS = 45;               // cabeza a cada lado
const unsigned long MIRAR_MS = 1500;
const float GIRO_ESQUIVA = 70;
const int GIROS_ENCERRADO = 4;
const float AVANCE_BUENO_MM = 200;           // avanzó: no está encerrado
const unsigned long AYUDA_MS = 8000;         // cara triste

// Cogido mientras anda: el giro del robot (eje Z) no cuenta
const float COGIDO_Z_MS2 = 3.0;              // cambio en vertical
const float COGIDO_VUELCO = 1.2;             // radianes por segundo
const int COGIDO_MUESTRAS = 3;
const unsigned long SORDO_TRAS_MARCHA_MS = 300;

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

#include "gestos.h"                     // usa las caras y los sonidos

Adafruit_ILI9341 tft(&SPI, PIN_DC, PIN_CS, -1);
GFXcanvas16 lienzo(LIENZO_ANCHO, LIENZO_ALTO);
BH1750 sensorLuz(LUZ_DIRECCION);
I2SClass audio;
Preferences ajustes;
Adafruit_BME280 sensorClima;
Adafruit_MPU6050 sensorMovimiento;
QueueHandle_t colaSonidos = nullptr;    // peticiones para la tarea de audio
bool hayMovimiento = false;             // true si el sensor responde

#include "marcha.h"                     // usa el sensor de movimiento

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
unsigned long inicioPulsacion = 0;
bool pulsacionLarga = false;
bool clicPendiente = false;        // una pulsación esperando pareja
unsigned long finClic = 0;
bool contando = false;             // cuenta atrás antes de pasear
unsigned long inicioCuenta = 0;
int pitidos = 0;

bool mostrandoInfo = false;        // hora y clima en pantalla
unsigned long inicioInfo = 0;

bool hayClima = false;             // true si el sensor responde
float temperatura = NAN;
float humedad = NAN;
unsigned long ultimoClima = 0;
bool temblorDerecha = false;

int distanciaMm = SIN_OBJETO_MM;
bool siguiendo = false;
unsigned long ultimaMano = 0, ultimoSeguir = 0;
unsigned long finOrdenCabeza = 0;  // mientras tanto, no sigue
bool brazosPedidos = false;        // orden "brazos"
unsigned long inicioBrazos = 0;
bool asustado = false;
float cercania = 0;                // 0 lejos, 1 muy cerca
float separacionActual = SEPARACION;
unsigned long ultimaDistancia = 0;
float inclinaX = 0, inclinaY = 0;  // aceleración suavizada
float resbalaX = 0, resbalaY = 0;  // lo que se desplazan los ojos
int dibujoX = LIENZO_X, dibujoY = LIENZO_Y;   // dónde está el dibujo
bool mareado = false;
unsigned long inicioMareo = 0;
bool sorprendido = false;          // lo acaban de coger
unsigned long inicioSorpresa = 0;
bool enTiron = false;
int tirones = 0;
unsigned long primerTiron = 0;
bool observando = false;           // ¿lo cogen o es un golpe?
unsigned long inicioObservado = 0;
int muestrasMovidas = 0;
float tironMaximo = 0;
unsigned long ultimoMovimiento = 0;
unsigned long ultimaLecturaMovimiento = 0;
unsigned long ultimoInformeMovimiento = 0;
volatile bool sonando = false;            // el altavoz está sonando
volatile unsigned long finSonido = 0;
bool hayOido = false;              // true si el audio ha arrancado
float centroOido = 0;              // cero del micrófono
float ruidoFondo = 0;              // media lenta de los picos
uint32_t muestrasOidas = 0;        // reloj del micrófono
bool enPico = false;
unsigned long inicioPico = 0;
long picoMaximo = 0;
bool palmadaPendiente = false;
unsigned long primeraPalmada = 0;
bool mirandoLados = false;
unsigned long inicioMirarLados = 0;
long picoInforme = 0;
unsigned long ultimoInformeSonido = 0;
volatile int volumen = VOLUMEN_INICIAL;
char nombre[NOMBRE_MAXIMO + 1] = "";
int caraGuardada = NORMAL;         // la que está en la memoria
unsigned long cambioCara = 0;
bool mostrandoNombre = false;
unsigned long inicioNombre = 0;
char orden[40];                    // línea que llega del monitor
float porDeshacerMm = 0;           // lo último avanzado, para poder volver
float reposoZ = GRAVEDAD;          // lo que marca el eje Z estando quieto
int muestrasCogido = 0;
enum Paseo { SIN_PASEO, PASEANDO, MIRANDO_IZQ, MIRANDO_DER, GIRANDO };
int paseo = SIN_PASEO;
unsigned long inicioMirada = 0;
int girosSeguidos = 0;
int libreIzquierda = 0;            // lo que ve al mirar a ese lado
unsigned long finAyuda = 0;
int largoOrden = 0;
bool escuchando = false;           // ha oído la palabra
unsigned long inicioEscucha = 0;
// Paso 27: maniobra al llegar a un borde
const unsigned long BORDE_PAUSA_MS = 200;   // ¿borde o lo levantan?
enum Borde { SIN_BORDE, BORDE_PAUSA, DESANDANDO, APARTANDOSE };
int borde = SIN_BORDE;
uint8_t bordeFaltan = 0;
unsigned long inicioBorde = 0;
// Paso 28: página web
const char *NOMBRE_RED = "robot";           // http://robot.local
const float MANDO_GIRO = 80.0;              // mm/s de cada rueda al girar
const int ZONA_MUERTA = 15;                 // de 100
const int FALLOS_CODIGO = 5;
const unsigned long BLOQUEO_CODIGO_MS = 30000;
const unsigned long VER_CODIGO_MS = 8000;   // al encender
WebServer web(80);
int codigoWeb = 0;                   // cuatro cifras, nuevo en cada arranque
int fallosCodigo = 0;
unsigned long inicioBloqueo = 0;
bool ordenWeb = false;               // se está atendiendo al móvil
// Paso 31: la Raspberry Pi
bool ordenDeLaPi = false;            // se está atendiendo a la Pi
char textoPi[21] = "";               // lo que pide escribir en la pantalla
unsigned long textoPiEn = 0;
uint8_t pulsacionesLargas = 0;       // la Pi responde con su temperatura
const unsigned long TEXTO_MS = 3000; // lo que dura su texto
// Paso 32
#include "apagado.h"
EstadoApagado apagado;
bool piConfirma = false;             // dijo que se está apagando
uint32_t piThrottled = 0;            // vcgencmd get_throttled
// Paso 33: punto rojo mientras la cámara de la Pi está encendida
bool camaraPi = false;               // lo último que dijo la Pi
bool puntoPintado = false;
const int PUNTO_X = 304, PUNTO_Y = 16, PUNTO_R = 9;   // fuera de los ojos
bool contandoApagarPi = false;
unsigned long inicioApagarPi = 0;
void pedirApagado(const char *porque);
// Paso 36: el micrófono también va a la Pi, solo si está activado
#include "oido.h"
bool oidoActivado = false;           // "escucha si"; se recuerda
bool piEscucha = false;              // la Pi está preparada para oír
bool dormidoPorOrden = false;        // "duérmete"
unsigned long audioEnviado = 0;      // para el dibujo del micrófono
bool hayAudioEnviado = false;
bool iconoPintado = false;
const int ICONO_X = 18, ICONO_Y = 18;        // esquina de arriba a la izquierda
const unsigned long ICONO_MS = 300;
void mandarAudio(const int16_t *mono, int tramas);
void callarAudio();
// Paso 37: la voz que llega de la Pi
#include "altavoz.h"
Altavoz altavoz;                     // lo llena el bucle, lo vacía el audio
portMUX_TYPE candadoVoz = portMUX_INITIALIZER_UNLOCKED;
volatile int nivelBoca = 0;          // lo más fuerte del último trozo
const int BOCA_X = 60, BOCA_Y = 200, BOCA_ANCHO = 200, BOCA_ALTO = 32;
const int TROZO_HABLA = 160;         // 10 ms
bool bocaPintada = false;
void cortarHabla();
// Paso 35: seguir a una persona
#include "seguir.h"
EstadoSeguir seguimiento;
void terminarSeguir(const char *porque);
// Paso 39: la Pi conduce con el mapa
#include "guia.h"
Guia guia;
void terminarGuia(const char *porque);
// Paso 40: decide solo
Solo decideSolo;
void ponerSolo(bool si, const char *porque);
float luzActual = -1;              // lux; -1 sin lectura
unsigned long vecesCogido = 0;
int muestrasAlzado = 0;            // cogido estando quieto
unsigned long inicioCaricia = 0;
bool cariciaLargaHecha = false;
// Fase de la vuelta
enum Casa { SIN_CASA, BUSCANDO, ACERCANDO, TRAMO_FINAL, TOCANDO, SEPARANDOSE };
int casa = SIN_CASA;
// Lo de casa.h que se usa antes de incluirlo
bool puedeAndar(bool paraCasa = false);
void dibujarBase();
bool casaActiva();
void cancelarCasa();
void cambiarFase(int fase);
void rendirseCasa(const char *porque);
void fallarIntento();
void ordenCasa();
bool mandoSuelto = false;            // hay que centrarlo antes de moverse
bool webAnunciada = false;           // ya se ha publicado robot.local
const char *motivo = "Listo";        // lo que lee el móvil
int horaAvisada = -1;             // última hora en punto que ha sonado
bool relojPedido = false;         // ya se ha pedido la hora por internet
unsigned long ultimoIntentoWifi = 0;

bool tocando = false;
bool acariciado = false;          // tocando o recién soltado
unsigned long finToque = 0;
unsigned long caricias = 0;

float voltiosBateria = 0;          // 0 si no hay lectura válida
bool bateriaBaja = false;
bool contandoBaja = false;
bool contandoCritica = false;
unsigned long inicioBaja = 0;
unsigned long inicioCritica = 0;
unsigned long ultimaBateria = 0;
unsigned long ultimoAvisoBateria = 0;
unsigned long ultimoInformeBateria = 0;

float giroPedido = 0;              // destino que miran ya los ojos
bool giroPendiente = false;        // la cabeza aún no ha salido
unsigned long inicioGiro = 0;
unsigned long proximoGiro = 8000;
bool cabezaFuera = false;          // mirando a un lado, tiene que volver
bool cabezaFija = false;           // orden "centro"
const Gesto *gestoActual = nullptr;        // solo uno a la vez
int siguienteFotograma = 0;
unsigned long inicioGesto = 0, finGesto = 0;
int historia[3] = {SIN_OBJETO_MM, SIN_OBJETO_MM, SIN_OBJETO_MM};
unsigned long ultimaHistoria = 0;
bool inclinaPedida = false;        // orden "inclina"
unsigned long inicioInclina = 0;

bool hayLuz = false;              // true si el sensor responde
bool dormido = false;
bool dormidoPorOscuro = false;     // los dos motivos para dormir
bool dormidoPorSolo = false;

bool hayAlguien = false;
unsigned long ultimaPresencia = 0;
bool saludando = false;
unsigned long inicioSaludo = 0;
bool contandoOscuro = false;
unsigned long inicioOscuro = 0;
unsigned long ultimaLuz = 0;
unsigned long ultimoInforme = 0;

// Calcula una nota con la función seno y la envía por trozos
void tocarNota(Nota nota) {
  static int32_t datos[TROZO * 2];   // izquierdo y derecho
  int total = MUESTRAS_POR_SEGUNDO * nota.ms / 1000;
  float fase = 0;
  float paso = 2.0f * PI * nota.hercios / MUESTRAS_POR_SEGUNDO;
  int n = 0;
  float amplitud = VOLUMEN_MAXIMO * volumen / 10;

  for (int i = 0; i < total; i++) {
    // Sube al empezar y baja al terminar, para que no haga clic
    float suave = min(1.0f, min(i, total - 1 - i) / (float)RAMPA);
    int32_t valor = sinf(fase) * suave * amplitud * 2147483647.0f;
    fase += paso;
    datos[n++] = valor;
    datos[n++] = valor;
    if (n == TROZO * 2 || i == total - 1) {
      audio.write((const uint8_t *)datos, n * sizeof(int32_t));
      n = 0;
    }
  }
}

void tocarSilencio() {
  static const int32_t ceros[TROZO * 2] = {0};
  for (int i = 0; i < SILENCIO_FINAL; i += TROZO) {
    audio.write((const uint8_t *)ceros, sizeof(ceros));
  }
}

// Un trozo de la voz de la Pi, con el volumen del paso 15
void tocarHabla(const int16_t *voz, int k) {
  static int32_t datos[TROZO_HABLA * 2];
  float escala = VOLUMEN_MAXIMO * volumen / 10 * 65536.0f;
  int pico = 0;
  for (int i = 0; i < TROZO_HABLA; i++) {
    int16_t m = i < k ? voz[i] : 0;          // si falta, silencio
    pico = max(pico, abs((int)m));
    datos[2 * i] = datos[2 * i + 1] = (int32_t)(m * escala);
  }
  nivelBoca = pico;
  audio.write((const uint8_t *)datos, sizeof(datos));
}

// Tarea aparte: la voz y los sonidos, sin frenar la animación. Mientras
// habla, los pitidos esperan
void tareaAudio(void *) {
  static int16_t voz[TROZO_HABLA];
  int sonido;
  bool hablaba = false;
  for (;;) {
    portENTER_CRITICAL(&candadoVoz);
    size_t k = altavoz.sacar(voz, TROZO_HABLA, millis());
    bool activo = altavoz.activo, arrancado = altavoz.arrancado;
    portEXIT_CRITICAL(&candadoVoz);
    if (k > 0 || (activo && arrancado)) {
      sonando = hablaba = true;
      tocarHabla(voz, k);                    // espera al amplificador
      continue;
    }
    if (activo) {                            // aún llenando el búfer
      vTaskDelay(pdMS_TO_TICKS(5));
      continue;
    }
    if (hablaba) {
      hablaba = false;
      nivelBoca = 0;
      tocarSilencio();
      finSonido = millis();
      sonando = uxQueueMessagesWaiting(colaSonidos) > 0;
    }
    if (xQueueReceive(colaSonidos, &sonido, pdMS_TO_TICKS(10)) == pdTRUE) {
      sonando = true;
      tocarNota(MELODIAS[sonido][0]);
      tocarNota(MELODIAS[sonido][1]);
      tocarSilencio();
      if (uxQueueMessagesWaiting(colaSonidos) == 0) {
        finSonido = millis();
        sonando = false;
      }
    }
  }
}

// Pide un sonido y sigue sin esperar
void sonar(int sonido) {
  if (colaSonidos == nullptr) return;
  if (xQueueSend(colaSonidos, &sonido, 0) == pdTRUE) sonando = true;
}

#include "voz.h"                        // usa el audio y el altavoz

void iniciarAudio() {
  audio.setPins(PIN_BCLK, PIN_LRC, PIN_DIN, PIN_SD);
  // 32 bits por canal: el micrófono pide 64 ciclos de reloj por trama
  if (!audio.begin(I2S_MODE_STD, MUESTRAS_POR_SEGUNDO,
                   I2S_DATA_BIT_WIDTH_32BIT, I2S_SLOT_MODE_STEREO)) {
    Serial.println("El audio no arranca. Sigo sin sonido.");
    return;
  }
  hayOido = true;
  colaSonidos = xQueueCreate(4, sizeof(int));
  if (colaSonidos == nullptr) return;
  // Núcleo 0; el programa principal corre en el 1
  // Por encima de las tareas de voz, para que el sonido no se corte
  xTaskCreatePinnedToCore(tareaAudio, "audio", 4096, nullptr, 6, nullptr, 0);
  iniciarVoz();
}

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
  } else {
    // Cuanto más cerca, más grandes
    ancho += cercania * CRECE_ANCHO;
    alto += cercania * CRECE_ALTO * alto / OJO_ALTO;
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

// Devuelve false mientras la placa no sepa qué hora es
bool horaActual(struct tm &t) {
  time_t segundos = time(nullptr);
  localtime_r(&segundos, &t);
  return t.tm_year >= 120;        // del año 2020 en adelante
}

// La hora en grande, con el formato 12:45
void dibujarHora() {
  char texto[6] = "--:--";
  struct tm t;
  if (horaActual(t)) strftime(texto, sizeof(texto), "%H:%M", &t);
  lienzo.setTextSize(8);
  lienzo.setTextColor(OJO_COLOR);
  lienzo.setCursor(4, 18);
  lienzo.print(texto);
}

// Temperatura arriba y humedad abajo
void dibujarClima() {
  char grados[12] = "--.- C";
  char agua[8] = "-- %";
  if (!isnan(temperatura)) snprintf(grados, sizeof(grados), "%.1f C", temperatura);
  if (!isnan(humedad)) snprintf(agua, sizeof(agua), "%.0f %%", humedad);
  lienzo.setTextSize(5);
  lienzo.setTextColor(OJO_COLOR);
  lienzo.setCursor((LIENZO_ANCHO - 30 * (int)strlen(grados)) / 2, 6);
  lienzo.print(grados);
  lienzo.setCursor((LIENZO_ANCHO - 30 * (int)strlen(agua)) / 2, 56);
  lienzo.print(agua);
}

// Porcentaje orientativo, entre los puntos de la tabla
int porcentajeBateria(float v) {
  if (v <= TABLA_V[0]) return 0;
  for (int i = 1; i < PUNTOS_TABLA; i++) {
    if (v <= TABLA_V[i]) {
      float parte = (v - TABLA_V[i - 1]) / (TABLA_V[i] - TABLA_V[i - 1]);
      return TABLA_PC[i - 1] + parte * (TABLA_PC[i] - TABLA_PC[i - 1]);
    }
  }
  return 100;
}

// Dirección y código para el móvil
void dibujarWeb() {
  char ip[20] = "sin wifi";
  if (WiFi.status() == WL_CONNECTED) {
    strlcpy(ip, WiFi.localIP().toString().c_str(), sizeof(ip));
  }
  char texto[16];
  snprintf(texto, sizeof(texto), "Codigo %d", codigoWeb);
  lienzo.setTextColor(OJO_COLOR);
  lienzo.setTextSize(2);
  lienzo.setCursor((LIENZO_ANCHO - 12 * (int)strlen(ip)) / 2, 18);
  lienzo.print(ip);
  lienzo.setTextSize(3);
  lienzo.setCursor((LIENZO_ANCHO - 18 * (int)strlen(texto)) / 2, 58);
  lienzo.print(texto);
}

// La carga en grande; dos rayas si no hay lectura
void dibujarBateria() {
  char texto[6] = "-- %";
  if (voltiosBateria > 0) {
    snprintf(texto, sizeof(texto), "%d %%", porcentajeBateria(voltiosBateria));
  }
  lienzo.setTextSize(7);
  lienzo.setTextColor(OJO_COLOR);
  lienzo.setCursor((LIENZO_ANCHO - 42 * (int)strlen(texto)) / 2, 22);
  lienzo.print(texto);
}

// Ojos redondos con la pupila dando vueltas
void dibujarMareo(unsigned long ahora) {
  float angulo = ahora * GIRO_MAREO;
  int cy = CENTRO_Y - LIENZO_Y;
  for (int lado = -1; lado <= 1; lado += 2) {
    int cx = CENTRO_X + lado * SEPARACION - LIENZO_X;
    lienzo.fillCircle(cx, cy, 42, OJO_COLOR);
    lienzo.fillCircle(cx + cosf(angulo * lado) * 22,
                      cy + sinf(angulo * lado) * 22, 14, ILI9341_BLACK);
  }
}

void dibujarMicrofono(uint16_t color) {
  tft.fillRoundRect(ICONO_X - 4, ICONO_Y - 12, 9, 17, 4, color);
  tft.drawFastHLine(ICONO_X - 8, ICONO_Y + 8, 17, color);
  tft.drawFastVLine(ICONO_X - 8, ICONO_Y, 8, color);
  tft.drawFastVLine(ICONO_X + 8, ICONO_Y, 8, color);
  tft.drawFastVLine(ICONO_X, ICONO_Y + 8, 5, color);
}

// La boca: una línea que se mueve con el volumen de la voz
void dibujarBoca() {
  static GFXcanvas16 boca(BOCA_ANCHO, BOCA_ALTO);
  bool habla = altavoz.activo;
  if (!habla && !bocaPintada) return;
  boca.fillScreen(ILI9341_BLACK);
  if (habla) {
    float alto = min(1.0f, nivelBoca / 16000.0f) * (BOCA_ALTO / 2 - 1);
    float fase = millis() * 0.02f;
    int antes = BOCA_ALTO / 2;
    for (int x = 1; x < BOCA_ANCHO; x++) {
      float forma = sinf(PI * x / BOCA_ANCHO);    // quieta en las puntas
      int y = BOCA_ALTO / 2 + (int)(alto * forma * sinf(x * 0.12f + fase));
      boca.drawLine(x - 1, antes, x, y, OJO_COLOR);
      antes = y;
    }
  }
  tft.drawRGBBitmap(BOCA_X, BOCA_Y, boca.getBuffer(), BOCA_ANCHO, BOCA_ALTO);
  bocaPintada = habla;
}

// Envía el dibujo desplazado y borra lo que deja al descubierto
void enviarLienzo() {
  int x = LIENZO_X + (int)round(resbalaX);
  int y = LIENZO_Y + (int)round(resbalaY);
  if (x > dibujoX) {
    tft.fillRect(dibujoX, dibujoY, x - dibujoX, LIENZO_ALTO, ILI9341_BLACK);
  } else if (x < dibujoX) {
    tft.fillRect(x + LIENZO_ANCHO, dibujoY, dibujoX - x, LIENZO_ALTO,
                 ILI9341_BLACK);
  }
  if (y > dibujoY) {
    tft.fillRect(dibujoX, dibujoY, LIENZO_ANCHO, y - dibujoY, ILI9341_BLACK);
  } else if (y < dibujoY) {
    tft.fillRect(dibujoX, y + LIENZO_ALTO, LIENZO_ANCHO, dibujoY - y,
                 ILI9341_BLACK);
  }
  dibujoX = x;
  dibujoY = y;
  // Se envía todo de golpe: así no hay destellos
  tft.drawRGBBitmap(x, y, lienzo.getBuffer(), LIENZO_ANCHO, LIENZO_ALTO);
  // Manda sobre cualquier pantalla: se pinta fuera del dibujo
  if (camaraPi || puntoPintado) {
    tft.fillCircle(PUNTO_X, PUNTO_Y, PUNTO_R,
                   camaraPi ? ILI9341_RED : ILI9341_BLACK);
    puntoPintado = camaraPi;
  }
  dibujarBoca();
  // Micrófono en la pantalla mientras el audio sale hacia la Pi
  bool oyendo = hayAudioEnviado && millis() - audioEnviado < ICONO_MS;
  if (oyendo || iconoPintado) {
    dibujarMicrofono(oyendo ? OJO_COLOR : ILI9341_BLACK);
    iconoPintado = oyendo;
  }
}

// El nombre en el centro, con letra más pequeña si es largo
void dibujarNombre() {
  int largo = strlen(nombre);
  int letra = (largo <= 10) ? 4 : 3;
  lienzo.setTextSize(letra);
  lienzo.setTextColor(OJO_COLOR);
  lienzo.setCursor((LIENZO_ANCHO - 6 * letra * largo) / 2,
                   (LIENZO_ALTO - 8 * letra) / 2);
  lienzo.print(nombre);
}

// Lo que manda escribir la Pi, en una línea
void dibujarTextoPi() {
  int largo = strlen(textoPi);
  lienzo.setTextSize(2);
  lienzo.setTextColor(OJO_COLOR);
  lienzo.setCursor((LIENZO_ANCHO - 12 * largo) / 2, (LIENZO_ALTO - 16) / 2);
  lienzo.print(textoPi);
}

// Cuatro pantallas, y una quinta si la Pi ha contestado
int pantallasInfo() {
  bool contestado = textoPi[0] != '\0' && (long)(textoPiEn - inicioInfo) >= 0;
  return contestado ? 5 : 4;
}

void lineaCentrada(const char *texto, int y) {
  lienzo.setCursor((LIENZO_ANCHO - 12 * (int)strlen(texto)) / 2, y);
  lienzo.print(texto);
}

void dibujarApagado() {
  lienzo.setTextSize(2);
  lienzo.setTextColor(OJO_COLOR);
  if (apagado.fase == YA_PUEDES) {
    lineaCentrada("Ya puedes apagar", 30);
    lineaCentrada("el interruptor", 55);
  } else if (apagado.fase == NO_RESPONDE) {
    lineaCentrada("La Pi no responde", 30);
    lineaCentrada("NO cortes aun", 55);
  } else if (apagado.fase == MIRA_LA_PI) {
    lineaCentrada("Sin confirmar:", 30);
    lineaCentrada("Mira la luz de la Pi", 55);
  } else {                                  // cuenta atrás
    char texto[4];
    snprintf(texto, sizeof(texto), "%d", segundosRestantes(apagado, millis()));
    lienzo.setTextSize(6);
    lienzo.setCursor((LIENZO_ANCHO - 36 * (int)strlen(texto)) / 2, 8);
    lienzo.print(texto);
    lienzo.setTextSize(2);
    lineaCentrada("Apaga al llegar a 0", 72);
  }
}

void dibujarCara(unsigned long ahora) {
  int alto = altoParpadeo(ahora);
  int cara = caraElegida;
  if (temperatura > CALOR_C) cara = TRISTE;   // agobio
  if (bateriaBaja) cara = TRISTE;             // pide carga
  if (saludando) {
    if (ahora - inicioSaludo < SALUDO_FELIZ_MS) cara = FELIZ;
    else saludando = false;
  }
  if (acariciado) {               // la caricia manda sobre la cara elegida
    cara = FELIZ;
    alto = min(alto, OJO_ALTO_GUSTO);
  }
  if (asustado) cara = SORPRESA;              // demasiado cerca
  if ((long)(finAyuda - ahora) > 0) cara = TRISTE;   // encerrado
  if (sorprendido) {
    if (ahora - inicioSorpresa < SORPRESA_MS) cara = SORPRESA;
    else sorprendido = false;
  }
  if (mareado && ahora - inicioMareo >= MAREO_MS) mareado = false;
  if (mirandoLados) {
    if (ahora - inicioMirarLados < MIRAR_LADOS_MS) cara = SORPRESA;
    else mirandoLados = false;
  }
  if (gestoActual != nullptr) cara = gestoActual->cara;
  if (escuchando) {       // primero abre mucho los ojos y luego atiende
    cara = ahora - inicioEscucha < ABRE_OJOS_MS ? SORPRESA : NORMAL;
  }
  // Con algo delante, deja de mirar a los lados
  int mirada = round(miradaActual * (1 - cercania));
  int separacion = (cara == SORPRESA) ? SEPARACION : round(separacionActual);
  if (cara == SORPRESA) mirada = constrain(mirada, -SORPRESA_TOPE, SORPRESA_TOPE);

  if (temperatura < FRIO_C) {                 // tirita
    temblorDerecha = !temblorDerecha;
    mirada += temblorDerecha ? TEMBLOR : -TEMBLOR;
  }

  lienzo.fillScreen(ILI9341_BLACK);
  if (apagado.fase != ENCENDIDO) {             // manda sobre todo
    resbalaX = resbalaY = 0;
    dibujarApagado();
    enviarLienzo();
    return;
  }
  if (hayContacto() && !mostrandoInfo) {       // en la base, atenuada
    mostrandoNombre = false;
    resbalaX = resbalaY = 0;
    dibujarBase();
    enviarLienzo();
    return;
  }
  if (mostrandoNombre && ahora - inicioNombre >= VER_NOMBRE_MS) {
    mostrandoNombre = false;
  }
  if (mostrandoNombre) {
    dibujarNombre();
  } else if (ahora < VER_NOMBRE_MS + VER_CODIGO_MS && !marchaActiva()) {
    dibujarWeb();
  } else if (mostrandoInfo) {
    // Se turnan: hora, clima y carga de la batería
    int pantalla = (ahora - inicioInfo) / INFO_MS % pantallasInfo();
    if (pantalla == 0) dibujarHora();
    else if (pantalla == 1) dibujarClima();
    else if (pantalla == 2) dibujarBateria();
    else if (pantalla == 3) dibujarWeb();
    else dibujarTextoPi();
  } else if (textoPi[0] != '\0' && ahora - textoPiEn < TEXTO_MS) {
    dibujarTextoPi();
  } else if (dormido) {
    dibujarDormido(ahora);
  } else if (mareado) {
    dibujarMareo(ahora);
  } else {
    dibujarOjo(CENTRO_X - separacion + mirada, alto, cara, true);
    dibujarOjo(CENTRO_X + separacion + mirada, alto, cara, false);
    if (escuchando && cara == NORMAL) {     // tres puntos: te escucho
      for (int i = -1; i <= 1; i++) {
        lienzo.fillCircle(CENTRO_X - LIENZO_X + i * 14, LIENZO_ALTO - 10, 4,
                          OJO_COLOR);
      }
    }
  }

  enviarLienzo();
}

void ponerCara(int cara) {
  caraElegida = cara;
  cambioCara = millis();
  Serial.print("Cara: ");
  Serial.println(NOMBRES[cara]);
}

// Lee la memoria al arrancar
void cargarAjustes() {
  ajustes.begin("robot", false);
  if (ajustes.isKey("escucha")) oidoActivado = ajustes.getBool("escucha");
  int cara = ajustes.isKey("cara") ? ajustes.getUChar("cara") : NORMAL;
  if (cara >= 0 && cara < TOTAL_CARAS) caraElegida = caraGuardada = cara;
  if (ajustes.isKey("volumen")) {
    volumen = min((int)ajustes.getUChar("volumen"), 10);
  }
  strlcpy(nombre, NOMBRE_INICIAL, sizeof(nombre));
  if (ajustes.isKey("nombre")) {
    ajustes.getString("nombre", nombre, sizeof(nombre));
  }
}

void verAjustes() {
  Serial.printf("Nombre: %s  Volumen: %d  Cara: %s\n",
                nombre, (int)volumen, NOMBRES[caraElegida]);
}

// Solo letras, números y signos sin tildes, y doce como mucho
void cambiarNombre(const char *texto) {
  char nuevo[NOMBRE_MAXIMO + 1];
  int n = 0;
  while (*texto == ' ') texto++;
  for (; *texto != '\0' && n < NOMBRE_MAXIMO; texto++) {
    if (*texto >= 32 && *texto <= 126) nuevo[n++] = *texto;
  }
  while (n > 0 && nuevo[n - 1] == ' ') n--;
  nuevo[n] = '\0';
  if (n == 0 || strcmp(nuevo, nombre) == 0) return;   // nada que guardar
  strlcpy(nombre, nuevo, sizeof(nombre));
  ajustes.putString("nombre", nombre);
  Serial.println("Nombre guardado");
}

void cambiarVolumen(const char *texto) {
  char *fin;
  long valor = strtol(texto, &fin, 10);
  if (fin == texto || *fin != '\0' || valor < 0 || valor > 10) {
    Serial.println("El volumen va de 0 a 10");
    return;
  }
  if (valor == volumen) return;                        // nada que guardar
  volumen = valor;
  ajustes.putUChar("volumen", valor);
  Serial.println("Volumen guardado");
  sonar(BOTON);
}

// Los ojos eligen lado y la cabeza sale un momento después
void pedirGiro(float grados) {
  giroPedido = constrain(grados, -CABEZA_LIMITE, CABEZA_LIMITE);
  giroPendiente = true;
  inicioGiro = millis();
}

// Mira al frente y no se mueve sola durante un rato
void mirarAlFrente(unsigned long pausa) {
  pedirGiro(0);
  cabezaFuera = false;
  proximoGiro = millis() + pausa;
}

void detener(const char *motivo);

// Gira poco a poco hacia el sensor que ve la mano más cerca.
// Devuelve true mientras la cabeza es suya
bool seguirMano() {
  unsigned long ahora = millis();
  if (!distanciaIzquierda.hay || !distanciaDerecha.hay) return false;
  if ((long)(ahora - finOrdenCabeza) < 0) return false;
  bool mano = distanciaMm >= SEGUIR_MINIMO_MM
              && distanciaMm <= SEGUIR_MAXIMO_MM;
  if (mano) {
    ultimaMano = ahora;
    if (!siguiendo) {
      siguiendo = true;
      giroPendiente = false;
      cabezaFuera = false;
      giroPedido = servos[CABEZA].actual;
    }
    if (ahora - ultimoSeguir >= SEGUIR_CADA_MS) {
      ultimoSeguir = ahora;
      // Positivo: la mano está más cerca del izquierdo
      int diferencia = distanciaDerecha.mm - distanciaIzquierda.mm;
      giroPedido = servos[CABEZA].actual;
      if (abs(diferencia) >= DIFERENCIA_MM) {
        float paso = diferencia > 0 ? PASO_SEGUIR : -PASO_SEGUIR;
        giroPedido = constrain(giroPedido + paso * SIGNO_SEGUIR,
                               -CABEZA_LIMITE, CABEZA_LIMITE);
      }
      moverServo(CABEZA, giroPedido);
    }
    return true;
  }
  if (!siguiendo) return false;
  if (ahora - ultimaMano >= PERDIDA_MS) {
    siguiendo = false;
    mirarAlFrente(GIRO_CADA_MIN);
  }
  return true;                      // espera quieta a que vuelva
}

// Deja quietos donde están los servos que se estén moviendo
void frenarServos() {
  for (int i = 0; i < TOTAL_SERVOS; i++) {
    if (servos[i].suelto) continue;
    servos[i].destino = servos[i].actual;
  }
}

// Empieza un gesto. Devuelve false si no puede
bool hacerGesto(int cual) {
  if (apagado.fase != ENCENDIDO || seguimiento.activo || guia.activa || cabezaFija
      || marchaActiva()
      || paseo != SIN_PASEO
      || borde != SIN_BORDE || hayContacto()) return false;
  const Gesto &g = GESTOS[cual];
  if (gestoActual != nullptr) {
    if (g.prioridad <= gestoActual->prioridad) return false;
    frenarServos();               // el nuevo es más importante
  }
  gestoActual = &g;
  siguienteFotograma = 0;
  inicioGesto = millis();
  giroPendiente = false;
  giroPedido = servos[CABEZA].actual;
  cabezaFuera = false;
  siguiendo = false;
  inclinaPedida = false;
  brazosPedidos = false;
  sonar(g.sonido);
  Serial.printf("Gesto: %s\n", g.nombre);
  return true;
}

void acabarGesto() {
  gestoActual = nullptr;
  finGesto = millis();
  proximoGiro = finGesto + GIRO_CADA_MIN;
  giroPedido = 0;
  for (int i = 0; i < TOTAL_SERVOS; i++) moverServo(i, 0);
}

// Manda cada postura a su hora, sin esperar
void actualizarGesto() {
  if (gestoActual == nullptr) return;
  unsigned long t = millis() - inicioGesto;
  while (siguienteFotograma < gestoActual->total
         && t >= gestoActual->fotogramas[siguienteFotograma].ms) {
    const Fotograma &f = gestoActual->fotogramas[siguienteFotograma++];
    moverServo(f.canal, f.angulo);
    if (f.canal == CABEZA) giroPedido = f.angulo;   // los ojos delante
  }
  if (t >= gestoActual->duracion) acabarGesto();
}

// ¿Se ha acercado algo de golpe?
void vigilarGolpe() {
  unsigned long ahora = millis();
  if (ahora - ultimaHistoria < GOLPE_CADA_MS) return;
  ultimaHistoria = ahora;
  int antes = historia[0];
  historia[0] = historia[1];
  historia[1] = historia[2];
  historia[2] = distanciaMm;
  if (dormido || acariciado || servosHacenRuido()) return;
  if (gestoActual != nullptr || ahora - finGesto < DESCANSO_GESTO_MS) return;
  if (distanciaMm < GOLPE_CERCA_MM && antes - distanciaMm >= GOLPE_MM) {
    hacerGesto(G_SUSTO);
  }
}

void ponerBrazos(float izquierdo, float derecho) {
  moverServo(BRAZO_IZQ, izquierdo);
  moverServo(BRAZO_DER, derecho);
}

void comportarBrazos() {
  if (!hayServos || gestoActual != nullptr) return;
  unsigned long ahora = millis();
  if (dormido && !cabezaFija) {       // abajo y sin pulsos
    brazosPedidos = false;
    for (int i = BRAZO_IZQ; i <= BRAZO_DER; i++) {
      if (servos[i].suelto) continue;
      moverServo(i, 0);
      if (servoQuieto(i)) soltarServo(i);
    }
    return;
  }
  if (brazosPedidos && ahora - inicioBrazos >= PAUSA_INCLINA_MS) {
    brazosPedidos = false;
  }
  if (!brazosPedidos) ponerBrazos(0, 0);
}

// "brazos 90 0": izquierdo y derecho, en grados desde abajo
void ordenBrazos(const char *texto) {
  int izquierdo, derecho;
  if (sscanf(texto, "%d %d", &izquierdo, &derecho) != 2) {
    Serial.println("Escribe, por ejemplo: brazos 90 0");
    return;
  }
  if (!hayServos) {
    Serial.println("No hay PCA9685");
    return;
  }
  cabezaFija = false;
  despertarPorAlguien();
  gestoActual = nullptr;
  brazosPedidos = true;
  inicioBrazos = millis();
  ponerBrazos(izquierdo, derecho);
  Serial.printf("Brazos a %d y %d\n", (int)servos[BRAZO_IZQ].destino,
                (int)servos[BRAZO_DER].destino);
}

void comportarCabeza() {
  if (!hayServos || seguimiento.activo || guia.activa) return;   // siguiendo, manda la Pi
  unsigned long ahora = millis();
  if (dormido && !cabezaFija) {       // al frente y mirando abajo
    gestoActual = nullptr;
    inclinaPedida = false;
    moverServo(INCLINA, MIRA_DORMIDO);  // este sigue sujetando el peso
    siguiendo = false;
    giroPendiente = false;
    giroPedido = 0;
    cabezaFuera = false;
    if (!servos[CABEZA].suelto) {
      moverServo(CABEZA, 0);
      if (servoQuieto(CABEZA)) soltarServo(CABEZA);
    }
    return;
  }
  if (gestoActual != nullptr) return;    // manda el gesto
  if (paseo != SIN_PASEO) {              // manda el paseo
    moverServo(INCLINA, 0);
    if (paseo == PASEANDO || paseo == GIRANDO) moverServo(CABEZA, 0);
    return;
  }
  if (inclinaPedida && ahora - inicioInclina >= PAUSA_INCLINA_MS) {
    inclinaPedida = false;
  }
  if (!inclinaPedida) moverServo(INCLINA, 0);
  if (!cabezaFija && seguirMano()) return;
  if (giroPendiente) {
    if (ahora - inicioGiro >= OJOS_ANTES_MS) {
      giroPendiente = false;
      moverServo(CABEZA, giroPedido);
    }
    return;
  }
  if (cabezaFija || (long)(ahora - proximoGiro) < 0) return;
  if (cabezaFuera) {
    mirarAlFrente(random(GIRO_CADA_MIN, GIRO_CADA_MAX + 1));
  } else {
    int grados = random(GIRO_MIN, GIRO_MAX + 1);
    pedirGiro(random(2) ? grados : -grados);
    cabezaFuera = true;
    proximoGiro = ahora + GIRO_DURA_MS;
  }
}

// "cabeza 30": gira a esos grados
void ordenCabeza(const char *texto) {
  detener("orden de cabeza");
  char *fin;
  long grados = strtol(texto, &fin, 10);
  if (fin == texto || *fin != '\0') {
    Serial.println("Escribe, por ejemplo: cabeza 30");
    return;
  }
  if (!hayServos) {
    Serial.println("No hay PCA9685");
    return;
  }
  cabezaFija = false;
  gestoActual = nullptr;
  despertarPorAlguien();
  pedirGiro(grados);
  cabezaFuera = true;
  proximoGiro = millis() + PAUSA_ORDEN_MS;
  finOrdenCabeza = millis() + PAUSA_ORDEN_MS;
  siguiendo = false;
  Serial.printf("Cabeza a %d grados\n", (int)giroPedido);
}

// "inclina 15": positivo arriba, negativo abajo
void ordenInclina(const char *texto) {
  detener("orden de cabeza");
  char *fin;
  long grados = strtol(texto, &fin, 10);
  if (fin == texto || *fin != '\0') {
    Serial.println("Escribe, por ejemplo: inclina 15");
    return;
  }
  if (!hayServos) {
    Serial.println("No hay PCA9685");
    return;
  }
  cabezaFija = false;
  gestoActual = nullptr;
  despertarPorAlguien();
  inclinaPedida = true;
  inicioInclina = millis();
  moverServo(INCLINA, grados);
  Serial.printf("Inclina a %d grados\n", (int)servos[INCLINA].destino);
}

// "gesto baile": hace ese gesto
void ordenGesto(const char *texto) {
  for (int i = 0; i < TOTAL_GESTOS; i++) {
    if (strcmp(texto, GESTOS[i].nombre) != 0) continue;
    cabezaFija = false;
    despertarPorAlguien();
    gestoActual = nullptr;       // una orden manda sobre lo anterior
    frenarServos();
    if (!hacerGesto(i)) Serial.println("Andando no hago gestos");
    return;
  }
  Serial.println("Gestos: saludo, si, no, baile, susto");
}

// "centro": al frente y quieta, para montar los brazos de los servos
void ordenCentro() {
  detener("centro");
  if (!hayServos) {
    Serial.println("No hay PCA9685");
    return;
  }
  cabezaFija = true;
  cabezaFuera = false;
  giroPendiente = false;
  giroPedido = 0;
  gestoActual = nullptr;
  inclinaPedida = false;
  brazosPedidos = false;
  moverServo(CABEZA, 0);
  moverServo(INCLINA, 0);
  ponerBrazos(0, 0);
  Serial.println("Todo centrado y quieto, brazos abajo");
}

// ¿Puede moverse ahora? Si no, dice por qué
bool puedeAndar(bool paraCasa) {
  Suelo suelo = verSuelo();
  if (apagado.fase != ENCENDIDO) {
    motivo = "Apagando: no ando";
  } else if (marchaActiva() || paseo != SIN_PASEO || borde != SIN_BORDE
      || casaActiva()) {
    motivo = "Espera a que termine, o para";
  } else if (!suelo.contesta) {
    motivo = "El MCP23017 no contesta: no me muevo";
  } else if (suelo.falta) {
    motivo = "Algún sensor no ve suelo";
  } else if (!hayMovimiento) {
    motivo = "Sin sensor de movimiento no ando";
  } else if (!rumboListo()) {
    motivo = "Calibrando: déjame quieto dos segundos";
  } else if (!bajoResponde()) {
    motivo = "El sensor bajo no contesta: no me muevo";
  } else if (hayContacto()) {
    motivo = "Estoy en la base";
  } else if (bateriaBaja && !paraCasa) {
    motivo = "Batería baja: no ando";
  } else if (digitalRead(PIN_TACTIL)) {
    motivo = "Deja de tocarme y repite la orden";
  } else {
    motivo = "Listo";
    return true;
  }
  Serial.println(motivo);
  return false;
}

void prepararMarcha() {
  marcarOrigen(ordenWeb, ordenDeLaPi);
  despertarPorAlguien();
  gestoActual = nullptr;
  frenarServos();
  muestrasCogido = 0;
}

bool leerNumero(const char *texto, float &valor) {
  char *fin;
  valor = strtod(texto, &fin);
  return fin != texto && *fin == '\0' && !isnan(valor);
}

// "avanza 20": centímetros. En negativo, solo para deshacer
void ordenAvanza(const char *texto) {
  float cm;
  if (!leerNumero(texto, cm) || cm == 0 || fabsf(cm) > AVANCE_MAXIMO_CM) {
    Serial.println("Escribe, por ejemplo: avanza 20 (100 como mucho)");
    return;
  }
  if (cm < 0 && -cm * 10 > porDeshacerMm + 1) {
    Serial.printf("No retrocedo a ciegas. Solo puedo deshacer %.1f cm\n",
                  porDeshacerMm / 10);
    return;
  }
  if (!puedeAndar()) return;
  prepararMarcha();
  avanzarRuedas(cm * 10);
}

// "gira 90": grados; positivo, a la derecha
void ordenGira(const char *texto) {
  float grados;
  if (!leerNumero(texto, grados) || grados == 0
      || fabsf(grados) > GIRO_MAXIMO) {
    Serial.println("Escribe, por ejemplo: gira 90 (o gira -90)");
    return;
  }
  if (!puedeAndar()) return;
  prepararMarcha();
  porDeshacerMm = 0;            // ya no mira hacia el mismo sitio
  girarRuedas(grados);
}

void detener(const char *motivo) {
  if (casaActiva()) {
    cancelarCasa();
    Serial.println("Vuelta a la base cancelada");
  }
  if (contando) {
    contando = false;
    Serial.println("Cuenta atrás cancelada");
  }
  if (!marchaActiva() && paseo == SIN_PASEO && borde == SIN_BORDE) return;
  borde = SIN_BORDE;
  mandoSuelto = false;        // hay que soltar el joystick
  if (paseo != SIN_PASEO) {
    paseo = SIN_PASEO;
    mirarAlFrente(GIRO_CADA_MIN);
  }
  pararMarcha();
  Serial.printf("Parado: %s\n", motivo);
}

// "pasea": avanza y esquiva hasta que se le diga para
void ordenPasea() {
  if (!puedeAndar()) return;
  prepararMarcha();
  cabezaFija = false;
  porDeshacerMm = 0;
  girosSeguidos = 0;
  finAyuda = millis();
  paseo = PASEANDO;
  avanzarRuedas(TRAMO_MM);
}

void pedirAyuda() {
  paseo = SIN_PASEO;
  finAyuda = millis() + AYUDA_MS;
  sonar(NEGAR);
  mirarAlFrente(GIRO_CADA_MIN);
  Serial.println("Estoy encerrado: ayúdame");
}

void mirarLado(float grados) {
  giroPedido = grados;               // los ojos van hacia allí
  moverServo(CABEZA, grados);
  inicioMirada = millis();
}

// Qué hacer cuando la marcha termina durante el paseo
void seguirPaseo(AvisoMarcha aviso, float recorridoMm) {
  if (paseo == PASEANDO && aviso == OBSTACULO) {
    if (recorridoMm >= AVANCE_BUENO_MM) girosSeguidos = 0;
    if (girosSeguidos >= GIROS_ENCERRADO) {
      pedirAyuda();
      return;
    }
    paseo = MIRANDO_IZQ;
    mirarLado(MIRAR_GRADOS);         // positivo: su izquierda
  } else if ((paseo == PASEANDO || paseo == GIRANDO) && aviso == TERMINADO) {
    if (paseo == PASEANDO) girosSeguidos = 0;
    paseo = PASEANDO;
    avanzarRuedas(TRAMO_MM);
  } else {
    paseo = SIN_PASEO;               // ha fallado algo
  }
}

// Mira a un lado, luego al otro, y gira hacia el más despejado
void mirarYElegir() {
  if (paseo != MIRANDO_IZQ && paseo != MIRANDO_DER) return;
  if (millis() - inicioMirada < MIRAR_MS) return;
  if (paseo == MIRANDO_IZQ) {
    libreIzquierda = distanciaMm;    // lo más cercano de la frente
    paseo = MIRANDO_DER;
    mirarLado(-MIRAR_GRADOS);
    return;
  }
  int libreDerecha = distanciaMm;
  float grados = random(2) ? GIRO_ESQUIVA : -GIRO_ESQUIVA;   // empate
  if (libreDerecha > libreIzquierda) grados = GIRO_ESQUIVA;
  if (libreIzquierda > libreDerecha) grados = -GIRO_ESQUIVA;
  giroPedido = 0;
  if (!bajoResponde()) {
    detener("el sensor bajo no contesta");
    return;
  }
  girosSeguidos++;
  porDeshacerMm = 0;
  paseo = GIRANDO;
  girarRuedas(grados);
}

// Fin de la maniobra sin poder seguir
void rendirseEnBorde(const char *motivo_) {
  borde = SIN_BORDE;
  motivo = motivo_;
  porDeshacerMm = 0;
  if (paseo != SIN_PASEO) {
    paseo = SIN_PASEO;
    mirarAlFrente(GIRO_CADA_MIN);
  }
  sonar(NEGAR);
  cancelarCasa();
  Serial.printf("Parado: %s\n", motivo_);
}

void apartarseDelBorde() {
  Suelo suelo = verSuelo();
  if (!suelo.contesta || suelo.falta) {
    rendirseEnBorde("sigo sin suelo, ayúdame");
    return;
  }
  borde = APARTANDOSE;
  girarRuedas(decidirRetirada(bordeFaltan, 0, random(2)).giroGrados);
}

// Los motores ya están cortados: aquí se decide qué hacer después
void empezarBorde(uint8_t faltan) {
  borde = BORDE_PAUSA;
  mandoSuelto = false;
  motivo = "Borde: me aparto";
  bordeFaltan = faltan;
  inicioBorde = millis();
  Serial.println("¡Borde! Paro");
}

void actualizarBorde() {
  Suelo suelo = verSuelo();
  // Levantado: el camino hecho ya no vale
  if (suelo.contesta && suelo.falta == SUELO_TODOS) olvidarRastro();
  // Levantado mientras pasea, aunque no esté rodando
  if (paseo != SIN_PASEO && borde == SIN_BORDE && !marchaActiva()
      && suelo.falta == SUELO_TODOS) {
    olvidarRastro();
    detener("me levantan");
  }
  if (borde != BORDE_PAUSA || millis() - inicioBorde < BORDE_PAUSA_MS) return;
  bordeFaltan |= suelo.falta;
  Retirada r = decidirRetirada(bordeFaltan, suelo.rastroMm, false);
  if (!suelo.contesta || r.levantado) {
    olvidarRastro();
    rendirseEnBorde(suelo.contesta ? "me levantan" : "el MCP23017 no contesta");
  } else if (r.atrasMm > 2) {
    borde = DESANDANDO;
    desandarRuedas(r.atrasMm, suelo.falta);
  } else {
    apartarseDelBorde();
  }
}

// Devuelve true si el aviso era cosa del borde
bool atenderBorde(AvisoMarcha aviso) {
  if (borde == DESANDANDO && aviso == TERMINADO) {
    porDeshacerMm = 0;
    apartarseDelBorde();
  } else if (borde == APARTANDOSE && aviso == TERMINADO) {
    borde = SIN_BORDE;
    porDeshacerMm = 0;
    olvidarRastro();
    if (paseo != SIN_PASEO) {           // sigue paseando
      paseo = PASEANDO;
      avanzarRuedas(TRAMO_MM);
    }
  } else if (borde != SIN_BORDE) {
    rendirseEnBorde("no he podido apartarme del borde");
  } else if (aviso == SIN_SUELO) {
    empezarBorde(verSuelo().disparo);
  } else {
    return false;
  }
  return true;
}

// "suelo": lo que ve cada sensor, para ajustar los potenciómetros
void verSensoresSuelo() {
  Suelo s = verSuelo();
  if (!s.contesta) {
    Serial.println("El MCP23017 no contesta");
    return;
  }
  const char *nombres[3] = {"izquierdo", "centro", "derecho"};
  for (int i = 0; i < 3; i++) {
    bool falta = s.falta & (1 << i);
    int nivel = falta ? !SUELO_NIVEL : SUELO_NIVEL;
    Serial.printf("Suelo %s: DO=%d  %s\n", nombres[i], nivel,
                  falta ? "NO VE SUELO" : "ve suelo");
  }
}

// Lo que cuenta la tarea de marcha al terminar
void atenderMarcha() {
  Informe informe;
  AvisoMarcha aviso = recogerAviso(informe);
  if (aviso == SIN_AVISO) return;
  float mm = informe.recorridoMm;
  if (informe.fueGiro) {
    Serial.printf("Girado: %.0f grados\n", informe.gradosGirados);
  } else {
    // Avanzando apunta lo hecho; retrocediendo lo descuenta
    if (informe.aMano) porDeshacerMm = 0;    // con curvas no se desanda
    else if (mm > 0) porDeshacerMm = mm;
    else porDeshacerMm = max(0.0f, porDeshacerMm + mm);
    Serial.printf("Recorrido: %.1f cm\n", mm / 10);
    Serial.printf("Desviación estimada: %.1f cm a la %s\n",
                  fabsf(informe.desvioMm) / 10,
                  informe.desvioMm >= 0 ? "derecha" : "izquierda");
  }
  if (aviso == ENCODER_AL_REVES) {
    Serial.println("Un encoder cuenta al revés: cambia su signo");
  } else if (aviso == RUEDA_ATASCADA) {
    Serial.println("Una rueda no gira: motores cortados");
    sonar(NEGAR);
  } else if (aviso == GIRO_AL_REVES) {
    Serial.println("El rumbo se va: revisa SIGNO_GIRO");
  } else if (aviso == NO_LLEGA) {
    Serial.println("No llego: ¿batería encendida?, ¿cables del motor?");
  } else if (aviso == OBSTACULO) {
    Serial.println("Obstáculo a 10 cm: me paro");
  } else if (aviso == SIN_SENSOR) {
    Serial.println("El sensor bajo no contesta: me paro");
  } else if (aviso == SIN_EXPANSOR) {
    Serial.println("El MCP23017 no contesta: me paro");
  }
  if (aviso == SIN_ORDENES) {
    mandoSuelto = false;
    motivo = esDeLaWeb() ? "Sin órdenes del móvil: parado"
                         : "Sin latido de la Pi: parado";
    Serial.println(motivo);
  } else if (aviso == RUEDA_ATASCADA && casa == TRAMO_FINAL) {
    cambiarFase(TOCANDO);      // ha topado: a ver si llegan los 5 V
    return;
  } else if (aviso == RUEDA_ATASCADA && casaActiva()) {
    fallarIntento();           // ha chocado: otro intento
    return;
  } else if (aviso == SIN_SENSOR && casaActiva()) {
    rendirseCasa("Parado: el sensor bajo no contesta");
  } else if (aviso == RUEDA_ATASCADA || aviso == SIN_SENSOR) {
    mandoSuelto = false;
    motivo = "Parado: rueda atascada o sensor sin respuesta";
  }
  if (atenderBorde(aviso)) return;
  if (paseo != SIN_PASEO) seguirPaseo(aviso, mm);
}

// Mientras anda: ¿lo levantan o lo vuelcan?
void vigilarCogido(float z, float vuelco) {
  bool raro = fabsf(z - reposoZ) > COGIDO_Z_MS2 || vuelco > COGIDO_VUELCO;
  muestrasCogido = raro ? muestrasCogido + 1 : 0;
  if (muestrasCogido < COGIDO_MUESTRAS) return;
  if (muestrasCogido == COGIDO_MUESTRAS) vecesCogido++;
  porDeshacerMm = 0;
  olvidarRastro();
  detener("me cogen");
}

// ¿Contesta alguien en esta dirección?
bool responde(uint8_t direccion) {
  CandadoBus candado;
  Wire.beginTransmission(direccion);
  return Wire.endTransmission() == 0;
}

// Orden "prueba": repasa lo soldado sin mover nada
void probarTodo() {
  Serial.println("--- Prueba ---");
  for (uint8_t d = 0x08; d < 0x78; d++) {
    if (!responde(d)) continue;
    Serial.printf("Responde la dirección 0x%02X\n", d);
  }
  Serial.printf("Luz BH1750: %s\n", responde(LUZ_DIRECCION) ? "OK" : "FALTA");
  bool clima = responde(CLIMA_DIRECCION) || responde(CLIMA_DIRECCION_2);
  Serial.printf("Clima BME280: %s\n", clima ? "OK" : "FALTA");
  Serial.printf("Distancia izquierda: %s\n",
                responde(DISTANCIA_IZQ_DIRECCION) ? "OK" : "FALTA");
  Serial.printf("Distancia derecha: %s\n",
                responde(DISTANCIA_DIRECCION) ? "OK" : "FALTA");
  Serial.printf("Distancia baja: %s\n",
                responde(DISTANCIA_BAJO_DIRECCION) ? "OK" : "FALTA");
  Serial.printf("Expansor MCP23017: %s\n",
                responde(EXPANSOR_DIRECCION) ? "OK" : "FALTA");
  Serial.printf("Movimiento MPU-6050: %s\n",
                responde(MOVIMIENTO_DIRECCION) ? "OK" : "FALTA");
  Serial.printf("Servos PCA9685: %s\n",
                responde(SERVOS_DIRECCION) ? "OK" : "FALTA");
  verSensoresSuelo();
  Serial.printf("Radar: %s\n",
                digitalRead(PIN_RADAR) ? "hay alguien" : "no ve a nadie");
  Serial.printf("Botón: %s\n",
                digitalRead(PIN_BOTON) == LOW ? "pulsado" : "suelto");
  Serial.printf("Táctil: %s\n",
                digitalRead(PIN_TACTIL) ? "tocado" : "sin tocar");
  if (voltiosBateria > 0) {
    Serial.printf("Batería: %.2f V\n", voltiosBateria);
  } else {
    Serial.println("Batería: sin lectura");
  }
  Serial.println("--- Fin ---");
}

// Activar o no que el audio salga hacia la Pi
void ponerEscucha(bool si) {
  if (si != oidoActivado) {
    oidoActivado = si;
    ajustes.putBool("escucha", si);
  }
  if (!si) callarAudio();
  Serial.println(si ? "Escucha activada" : "Escucha desactivada");
}

void ejecutarOrden(const char *texto) {
  if (strcmp(texto, "solo si") == 0 || strcmp(texto, "solo no") == 0) {
    ponerSolo(texto[5] == 's', "monitor");
    return;
  }
  if (strcmp(texto, "para") == 0) ponerSolo(false, "orden");
  terminarSeguir("orden del monitor");
  if (strcmp(texto, "escucha si") == 0 || strcmp(texto, "escucha no") == 0) {
    ponerEscucha(texto[8] == 's');
    return;
  }
  if (strcmp(texto, "prueba") == 0) {
    probarTodo();
    return;
  }
  if (strcmp(texto, "suelo") == 0) {
    verSensoresSuelo();
    return;
  }
  if (strcmp(texto, "centro") == 0) {
    ordenCentro();
    return;
  }
  if (strcmp(texto, "para") == 0) {
    detener("orden");
    return;
  }
  if (strcmp(texto, "casa") == 0) {
    marcarOrigen(false);
    ordenCasa();
    return;
  }
  if (strcmp(texto, "pasea") == 0) {
    ordenPasea();
    return;
  }
  if (strcmp(texto, "recto") == 0) {
    char cm[8];
    snprintf(cm, sizeof(cm), "%d", (int)RECTO_CM);
    ordenAvanza(cm);
    return;
  }
  if (strncmp(texto, "avanza ", 7) == 0) {
    ordenAvanza(texto + 7);
    return;
  }
  if (strncmp(texto, "gira ", 5) == 0) {
    ordenGira(texto + 5);
    return;
  }
  if (strncmp(texto, "cabeza ", 7) == 0) {
    ordenCabeza(texto + 7);
    return;
  }
  if (strncmp(texto, "inclina ", 8) == 0) {
    ordenInclina(texto + 8);
    return;
  }
  if (strncmp(texto, "brazos ", 7) == 0) {
    ordenBrazos(texto + 7);
    return;
  }
  if (strncmp(texto, "gesto ", 6) == 0) {
    ordenGesto(texto + 6);
    return;
  }
  if (strlen(texto) == 1 && texto[0] >= '1' && texto[0] <= '6') {
    ponerCara(texto[0] - '1');
    return;
  }
  if (strncmp(texto, "nombre ", 7) == 0) cambiarNombre(texto + 7);
  else if (strncmp(texto, "volumen ", 8) == 0) cambiarVolumen(texto + 8);
  else if (strcmp(texto, "ver") != 0) {
    Serial.println("Órdenes: pasea, recto, avanza 20, gira 90, para, casa, suelo, nombre, volumen, ver, prueba, centro, cabeza 30, inclina 15, brazos 90 0, gesto baile, escucha si/no, solo si/no, o del 1 al 6");
    return;
  }
  verAjustes();
}

// Junta letras hasta el fin de línea, sin esperar
void leerOrdenes() {
  while (Serial.available() > 0) {
    char tecla = Serial.read();
    if (tecla == '\n' || tecla == '\r') {
      if (largoOrden == 0) continue;
      orden[largoOrden] = '\0';
      largoOrden = 0;
      ejecutarOrden(orden);
    } else if (largoOrden < (int)sizeof(orden) - 1) {
      orden[largoOrden++] = tecla;
    }
  }
}

// La cara se guarda cuando lleva un rato sin cambiar
void guardarCara() {
  if (caraElegida == caraGuardada) return;
  if (millis() - cambioCara < GUARDAR_CARA_MS) return;
  caraGuardada = caraElegida;
  ajustes.putUChar("cara", caraGuardada);
  Serial.println("Cara guardada");
}

// Una pulsación corta: cambia de cara
void unaPulsacion() {
  clicPendiente = false;
  pulsaciones++;
  sonar(BOTON);
  Serial.print("Pulsación ");
  Serial.println(pulsaciones);
  ponerCara((caraElegida + 1) % TOTAL_CARAS);
}

// Dos pulsaciones seguidas: arranca el paseo, o lo para
void dosPulsaciones() {
  clicPendiente = false;
  if (contando || paseo != SIN_PASEO || marchaActiva() || borde != SIN_BORDE
      || casaActiva()) {
    detener("botón");
    sonar(BOTON);
    return;
  }
  contando = true;
  inicioCuenta = millis();
  pitidos = 0;
  despertarPorAlguien();
  Serial.println("Paseo en 3 segundos: aparta la mano");
}

// Un pitido por segundo y, al acabar, a pasear
void actualizarCuenta() {
  if (!contando) return;
  unsigned long t = millis() - inicioCuenta;
  ultimaPresencia = millis();
  if (t >= CUENTA_PASEO_MS) {
    contando = false;
    ordenPasea();
    if (paseo == SIN_PASEO) sonar(NEGAR);    // no puede: avisa
  } else if ((int)(t / 1000) >= pitidos) {
    pitidos++;
    sonar(BOTON);
  }
}

// Antirrebote: tras un cambio, se ignora el botón durante un momento.
// La pulsación corta cambia de cara (medio segundo después de soltar, por
// si viene otra); la larga enseña la hora, la temperatura con la humedad
// y la carga de la batería.
void leerBoton() {
  unsigned long ahora = millis();
  if (ahora - cambioBoton >= REBOTE_MS) {
    bool pulsado = (digitalRead(PIN_BOTON) == LOW);   // pulsado = cero
    if (pulsado != botonPulsado) {
      botonPulsado = pulsado;
      cambioBoton = ahora;
      if (pulsado) {
        inicioPulsacion = ahora;
        pulsacionLarga = false;
        if (altavoz.activo) {          // lo calla, y nada más
          cortarHabla();
          pulsacionLarga = true;
        }
        if (seguimiento.activo || guia.activa || decideSolo.activo) {
          ponerSolo(false, "botón");              // para, y nada más
          terminarSeguir("botón");
          pulsacionLarga = true;
        }
      } else if (!pulsacionLarga) {
        if (clicPendiente && inicioPulsacion - finClic < DOBLE_CLIC_MS) {
          dosPulsaciones();
        } else {
          clicPendiente = true;
          finClic = ahora;
        }
      }
    }
  }
  if (botonPulsado && !pulsacionLarga && ahora - inicioPulsacion >= LARGA_MS) {
    pulsacionLarga = true;
    if (clicPendiente) unaPulsacion();
    mostrandoInfo = true;
    inicioInfo = ahora;
    pulsacionesLargas++;
    sonar(BOTON);
  }
  if (botonPulsado && ahora - inicioPulsacion >= BOTON_APAGAR_MS) {
    pedirApagado("botón mantenido");
  }
  if (clicPendiente && !botonPulsado && ahora - finClic >= DOBLE_CLIC_MS) {
    unaPulsacion();
  }
  // Al soltar, termina cuando se hayan visto las tres pantallas
  if (mostrandoInfo && !botonPulsado && ahora - inicioInfo >= (unsigned long)pantallasInfo() * INFO_MS) {
    mostrandoInfo = false;
  }
}

// La conexión va por su cuenta: aquí solo se mira cómo va
void leerWifi() {
  if (WiFi.getMode() == WIFI_OFF) return;      // en la base
  unsigned long ahora = millis();
  if (WiFi.status() == WL_CONNECTED) {
    if (!relojPedido) {
      relojPedido = true;
      configTzTime(ZONA, "pool.ntp.org", "time.google.com");
      Serial.println("Wifi conectado. Pido la hora.");
    }
  } else if (ahora - ultimoIntentoWifi >= REINTENTO_WIFI_MS) {
    ultimoIntentoWifi = ahora;
    Serial.println("Sin wifi. Lo vuelvo a intentar.");
    WiFi.disconnect();
    WiFi.begin(WIFI_NOMBRE, WIFI_CLAVE);
  }
}

// Dos tonos al empezar cada hora, salvo si está dormido
void vigilarEnPunto() {
  struct tm t;
  if (!horaActual(t)) return;
  if (t.tm_min == 0 && t.tm_hour != horaAvisada && !dormido) {
    horaAvisada = t.tm_hour;
    sonar(EN_PUNTO);
  }
}

// Duerme si hay algún motivo y despierta cuando no queda ninguno
void actualizarSueno() {
  bool debeDormir = dormidoPorOscuro || dormidoPorSolo || dormidoPorOrden;
  if (debeDormir == dormido) return;
  dormido = debeDormir;
  sonar(dormido ? DORMIR : DESPERTAR);
  Serial.println(dormido ? "A dormir" : "Despierto");
}

// Alguien lo mueve o lo llama: se despierta
void despertarPorAlguien() {
  ultimaPresencia = millis();
  contandoOscuro = false;
  dormidoPorOscuro = false;
  dormidoPorSolo = false;
  dormidoPorOrden = false;
  actualizarSueno();
}

void unaPalmada() {
  Serial.println("Una palmada");
  if (dormido) return;
  mirandoLados = true;
  inicioMirarLados = millis();
}

void dosPalmadas() {
  Serial.println("Dos palmadas");
  if (dormido) {
    despertarPorAlguien();
  } else {
    ultimaPresencia = millis();
    mirarAlFrente(PAUSA_PALMADAS_MS);
    ponerCara((caraElegida + 1) % TOTAL_CARAS);
    if (!hacerGesto(G_BAILE)) sonar(BOTON);   // dos palmadas: a bailar
  }
}

void anotarPalmada(unsigned long momento) {
  unsigned long hueco = momento - primeraPalmada;
  if (palmadaPendiente && hueco < DOBLE_MIN_MS) return;   // eco
  if (palmadaPendiente && hueco <= DOBLE_MAX_MS) {
    palmadaPendiente = false;
    dosPalmadas();
    return;
  }
  if (palmadaPendiente) unaPalmada();
  palmadaPendiente = true;
  primeraPalmada = momento;
}

// Solo mira cuánto de fuerte suena. No guarda nada
void analizarBloque(const int16_t *mono, int tramas) {
  long pico = 0;
  for (int i = 0; i < tramas; i++) {
    // En la misma escala de 24 bits que antes, para no cambiar los umbrales
    int32_t muestra = (int32_t)mono[i] * 256;
    centroOido += (muestra - centroOido) * 0.001f;
    pico = max(pico, labs(muestra - (long)centroOido));
  }
  muestrasOidas += tramas;
  unsigned long momento = muestrasOidas / (MUESTRAS_POR_SEGUNDO / 1000);
  picoInforme = max(picoInforme, pico);

  if (!enPico) {
    if (pico > PICO_MINIMO && pico > ruidoFondo * FACTOR_PALMADA) {
      enPico = true;
      inicioPico = momento;
      picoMaximo = pico;
    } else {
      ruidoFondo += (pico - ruidoFondo) * 0.02f;
    }
  } else {
    picoMaximo = max(picoMaximo, pico);
    if (pico < picoMaximo / 4) {                        // ya ha caído
      enPico = false;
      if (momento - inicioPico <= PALMADA_MAX_MS) anotarPalmada(inicioPico);
    } else if (momento - inicioPico > PALMADA_MAX_MS) {  // ruido largo
      enPico = false;
      ruidoFondo = pico;
    }
  }

  if (palmadaPendiente && !enPico && momento - primeraPalmada > DOBLE_MAX_MS) {
    palmadaPendiente = false;
    unaPalmada();
  }
}

// Hasta 10 ms del canal izquierdo. Con voz, los copia la función de
// relleno; sin voz, se leen aquí del I2S
int tomarSonido(int16_t *mono) {
  if (hayVoz) {
    return xStreamBufferReceive(flujoMicro, mono, BLOQUE * sizeof(int16_t), 0)
           / sizeof(int16_t);
  }
  static int32_t crudo[BLOQUE * 2];    // izquierdo y derecho
  size_t leidos = 0;
  i2s_channel_read(audio.rxChan(), crudo, sizeof(crudo), &leidos, 0);
  int tramas = leidos / (2 * sizeof(int32_t));
  for (int i = 0; i < tramas; i++) mono[i] = crudo[2 * i] >> 16;
  return tramas;
}

// Recoge lo que ya ha llegado, sin esperar
void leerMicrofono() {
  if (!hayOido) return;
  static int16_t mono[BLOQUE];
  for (int vuelta = 0; vuelta < 60; vuelta++) {
    int tramas = tomarSonido(mono);
    if (tramas == 0) break;
    mandarAudio(mono, tramas);       // a la Pi, también andando: "para"
    if (sonando || millis() - finSonido < OIDO_SORDO_MS || servosHacenRuido()
        || marchaActiva() || paseo != SIN_PASEO
        || millis() - finMarcha < SORDO_TRAS_MARCHA_MS) {
      enPico = false;                  // no se oye a sí mismo ni a sus servos
      palmadaPendiente = false;
      continue;
    }
    analizarBloque(mono, tramas);
  }

  unsigned long ahora = millis();
  if (ahora - ultimoInformeSonido >= INFORMAR_SONIDO_MS) {
    ultimoInformeSonido = ahora;
    Serial.printf("Sonido: pico %ld  fondo %ld\n", picoInforme, (long)ruidoFondo);
    picoInforme = 0;
  }
}

// Ha oído "Hi ESP": para, abre los ojos, mira al frente y espera
void empezarEscucha() {
  Serial.println("Te escucho");
  despertarPorAlguien();
  terminarSeguir("te escucho");
  // La vuelta a la base no se cancela por una palabra
  if (casa == SIN_CASA) detener("te escucho");
  if (gestoActual != nullptr) {
    gestoActual = nullptr;
    frenarServos();
  }
  siguiendo = false;
  mirarAlFrente(ESCUCHA_MS);
  finOrdenCabeza = millis() + ESCUCHA_MS;
  miradaDestino = 0;
  proximaMirada = millis() + ESCUCHA_MS;
  escuchando = true;
  inicioEscucha = millis();
  sonar(ESCUCHA);
}

// Las órdenes pasan por las mismas reglas de seguridad que las escritas
void obedecerVoz(int cual) {
  if (cual == VOZ_PARA) {
    Serial.println("Orden: stop");
    detener("orden de voz");
    frenarServos();
    gestoActual = nullptr;
    sonar(BOTON);
  } else if (cual == VOZ_VEN || cual == VOZ_VUELTA) {
    Serial.println(cual == VOZ_VEN ? "Orden: come here" : "Orden: turn around");
    detener("orden de voz");
    marcarOrigen(false);
    if (cual == VOZ_VEN) ordenAvanza(VEN_CM);
    else ordenGira(MEDIA_VUELTA);
    if (!marchaActiva()) sonar(NEGAR);      // no puede: avisa
  } else if (cual == VOZ_BAILA) {
    Serial.println("Orden: dance for me");
    ordenGesto("baile");
  }
}

void atenderVoz() {
  if (!hayVoz) return;
  if (escuchando && millis() - inicioEscucha >= ESCUCHA_MS) escuchando = false;
  EventoVoz e;
  while (xQueueReceive(colaVoz, &e, 0) == pdTRUE) {
    if (apagado.fase != ENCENDIDO) continue;
    if (e.aviso == PALABRA_OIDA) {
      empezarEscucha();
    } else {
      escuchando = false;
      if (e.aviso == ORDEN_OIDA) obedecerVoz(e.orden);
    }
  }
}

// Distingue reposo, golpe, cogerlo y agitarlo
void leerMovimiento() {
  if (!hayMovimiento) return;
  unsigned long ahora = millis();
  if (ahora - ultimaLecturaMovimiento < LEER_MOVIMIENTO_MS) return;
  ultimaLecturaMovimiento = ahora;

  sensors_event_t a, g, t;
  {
    CandadoBus candado;
    sensorMovimiento.getEvent(&a, &g, &t);
  }
  float x = a.acceleration.x, y = a.acceleration.y, z = a.acceleration.z;
  inclinaX += (x - inclinaX) * 0.1;
  inclinaY += (y - inclinaY) * 0.1;

  // Quieto, solo se mide la gravedad
  float fuerza = fabs(sqrtf(x * x + y * y + z * z) - GRAVEDAD);
  float giro = sqrtf(g.gyro.x * g.gyro.x + g.gyro.y * g.gyro.y
                     + g.gyro.z * g.gyro.z);

  // Andando, sus propios tirones no son que lo cojan
  if (marchaActiva() || paseo != SIN_PASEO || borde != SIN_BORDE
      || casaActiva()) {
    vigilarCogido(z, sqrtf(g.gyro.x * g.gyro.x + g.gyro.y * g.gyro.y));
    ultimoMovimiento = ahora;
    observando = enTiron = false;
    tirones = 0;
    return;
  }
  // Paso 40: ¿lo levantan estando quieto?
  bool alzado = fabsf(z - reposoZ) > COGIDO_Z_MS2
                || sqrtf(g.gyro.x * g.gyro.x + g.gyro.y * g.gyro.y)
                   > COGIDO_VUELCO;
  muestrasAlzado = alzado ? muestrasAlzado + 1 : 0;
  if (muestrasAlzado == COGIDO_MUESTRAS) vecesCogido++;
  reposoZ += (z - reposoZ) * 0.05;

  bool tiron = fuerza > SACUDIDA_MS2;
  if (tiron && !enTiron) {
    if (ahora - primerTiron > VENTANA_SACUDIDA_MS) {
      primerTiron = ahora;
      tirones = 0;
    }
    if (++tirones >= SACUDIDAS && !mareado) {
      despertarPorAlguien();
      mareado = true;
      inicioMareo = ahora;
      sorprendido = false;
      observando = false;
      if (!hacerGesto(G_NO)) sonar(MAREO);   // lo agitan: que no
      Serial.println("¡Qué mareo!");
    }
  }
  enTiron = tiron;

  if (fuerza > MUEVE_MS2 || giro > MUEVE_GIRO) {
    if (!observando && !mareado && ahora - ultimoMovimiento >= REPOSO_MS) {
      observando = true;
      inicioObservado = ahora;
      muestrasMovidas = 0;
      tironMaximo = 0;
    }
    ultimoMovimiento = ahora;
    if (observando) {
      muestrasMovidas++;
      tironMaximo = max(tironMaximo, fuerza);
    }
  }
  if (observando && ahora - inicioObservado >= COGER_MS) {
    observando = false;
    if (muestrasMovidas >= MUESTRAS_COGER && !servosHacenRuido()) {
      despertarPorAlguien();
      sorprendido = true;
      inicioSorpresa = ahora;
      Serial.println("¡Me cogen!");
    } else if (tironMaximo > SACUDIDA_MS2) {
      Serial.println("Golpe");
    }
  }

  if (ahora - ultimoInformeMovimiento >= INFORMAR_MOVIMIENTO_MS) {
    ultimoInformeMovimiento = ahora;
    Serial.printf("Aceleración X %.1f  Y %.1f  Z %.1f\n", x, y, z);
  }
}

// Puntos que resbalan los ojos según la inclinación
float resbalar(float aceleracion) {
  if (fabs(aceleracion) < INCLINACION_MINIMA) return 0;
  return constrain(aceleracion * PUNTOS_POR_MS2,
                   (float)-RESBALA_TOPE, (float)RESBALA_TOPE);
}

void leerRadar() {
  unsigned long ahora = millis();
  bool detecta = (digitalRead(PIN_RADAR) == HIGH);

  if (detecta) {
    bool vuelve = !hayAlguien && ahora - ultimaPresencia > SALUDAR_TRAS_MS;
    dormidoPorSolo = false;
    if (vuelve && !dormidoPorOscuro) {
      dormido = false;            // despierta con el saludo
      saludando = true;
      inicioSaludo = ahora;
      if (!hacerGesto(G_SALUDO)) sonar(SALUDO);
      Serial.println("¡Hola!");
    }
    actualizarSueno();
    ultimaPresencia = ahora;
  } else if (!dormidoPorSolo && ahora - ultimaPresencia >= DORMIR_SIN_NADIE_MS) {
    dormidoPorSolo = true;
    actualizarSueno();
  }
  hayAlguien = detecta;
}

void leerTactil() {
  unsigned long ahora = millis();
  if (ahora < CALIBRADO_MS) return;

  bool toque = (digitalRead(PIN_TACTIL) == HIGH);
  if (toque && !tocando) {
    inicioCaricia = ahora;
    cariciaLargaHecha = false;
    caricias++;
    Serial.print("Caricia ");
    Serial.println(caricias);
    cortarHabla();                // una caricia lo calla
    terminarSeguir("me tocan");
    detener("me tocan");          // un toque siempre para
    acariciado = true;
    contandoOscuro = false;
    ultimaPresencia = ahora;    // quien acaricia está ahí
    if (dormido) {
      dormidoPorOscuro = false;
      dormidoPorSolo = false;
      dormidoPorOrden = false;
      actualizarSueno();        // con su propio sonido
      hacerGesto(G_SI);
    } else if (!hacerGesto(G_SI)) {   // le gusta: que sí
      sonar(CARICIA);
    }
  }
  if (toque && decideSolo.activo && !cariciaLargaHecha
      && ahora - inicioCaricia >= CARICIA_LARGA_MS) {
    cariciaLargaHecha = true;
    ponerSolo(false, "caricia larga");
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

  float lux;
  {
    CandadoBus candado;
    lux = sensorLuz.readLightLevel();
  }
  if (lux < 0) return;            // lectura fallida
  luzActual = lux;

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
    if (!dormidoPorOscuro && ahora - inicioOscuro >= OSCURO_MS) {
      dormidoPorOscuro = true;
      actualizarSueno();
    }
  } else {
    contandoOscuro = false;
    if (dormidoPorOscuro && lux > LUX_DESPERTAR) {
      dormidoPorOscuro = false;
      actualizarSueno();
    }
  }
}

void medirClima() {
  {
    CandadoBus candado;
    temperatura = sensorClima.readTemperature();
    humedad = sensorClima.readHumidity();
  }
  Serial.print("Temperatura: ");
  Serial.print(temperatura, 1);
  Serial.print(" C  Humedad: ");
  Serial.print(humedad, 0);
  Serial.println(" %");
}

void leerClima() {
  if (!hayClima) return;
  unsigned long ahora = millis();
  if (ahora - ultimoClima < LEER_CLIMA_MS) return;
  ultimoClima = ahora;
  medirClima();
}

// Solo lee cuando hay una medida lista, así no espera
void leerDistancia() {
  bool nuevaIzq, nuevaDer;
  {
    CandadoBus candado;
    nuevaIzq = leerSensor(distanciaIzquierda, SIN_OBJETO_MM, FALLOS_SIN_OBJETO);
    nuevaDer = leerSensor(distanciaDerecha, SIN_OBJETO_MM, FALLOS_SIN_OBJETO);
  }
  if (!nuevaIzq && !nuevaDer) return;

  // Para todo lo demás cuenta lo más cercano de los dos
  distanciaMm = SIN_OBJETO_MM;
  if (distanciaIzquierda.hay) {
    distanciaMm = min(distanciaMm, distanciaIzquierda.mm);
  }
  if (distanciaDerecha.hay) {
    distanciaMm = min(distanciaMm, distanciaDerecha.mm);
  }

  vigilarGolpe();             // acercarse de golpe: susto

  // Mientras hace un gesto, no cambia de opinión
  if (!asustado && distanciaMm < SUSTO_MM && !dormido
      && gestoActual == nullptr) {
    asustado = true;
    if (acariciado || millis() - finGesto < DESCANSO_GESTO_MS
        || !hacerGesto(G_NO)) {     // demasiado cerca: que no
      sonar(SUSTO);
    }
  } else if (asustado && gestoActual == nullptr
             && (distanciaMm > FIN_SUSTO_MM || dormido)) {
    asustado = false;
  }

  unsigned long ahora = millis();
  if (ahora - ultimaDistancia >= INFORMAR_DISTANCIA_MS) {
    ultimaDistancia = ahora;
    if (distanciaMm == SIN_OBJETO_MM) {
      Serial.println("Distancia: nada a la vista");
    } else {
      Serial.printf("Distancia: %.1f cm (izq %.1f  der %.1f)\n",
                    distanciaMm / 10.0, distanciaIzquierda.mm / 10.0,
                    distanciaDerecha.mm / 10.0);
    }
  }
}

// Acerca poco a poco el tamaño de los ojos a lo que toca
void suavizarOjos() {
  float objetivo = (LEJOS_MM - distanciaMm) / (float)(LEJOS_MM - SUSTO_MM);
  objetivo = constrain(objetivo, 0.0f, 1.0f);
  cercania += (objetivo - cercania) * SUAVIDAD;
  int separacion = (distanciaMm < BIZCO_MM) ? SEPARACION_BIZCO : SEPARACION;
  separacionActual += (separacion - separacionActual) * SUAVIDAD;
}

void animar() {
  unsigned long ahora = millis();
  if (ahora - ultimoFotograma < FOTOGRAMA_MS) return;
  ultimoFotograma = ahora;

  if ((long)(ahora - proximaMirada) >= 0) {
    miradaDestino = random(-MIRADA_TOPE, MIRADA_TOPE + 1);
    proximaMirada = ahora + random(MIRADA_MIN, MIRADA_MAX + 1);
  }
  // Si la cabeza gira, los ojos se adelantan hacia ese lado
  float falta = giroPedido - servos[CABEZA].actual;
  bool girando = hayServos && (giroPendiente || servos[CABEZA].moviendo);
  float mirar = girando ? constrain(falta * PUNTOS_POR_GRADO,
                                    (float)-MIRADA_TOPE, (float)MIRADA_TOPE)
                        : miradaDestino;
  miradaActual += (mirar - miradaActual) * SUAVIDAD;
  suavizarOjos();

  // Los ojos van hacia el lado que queda más bajo
  float haciaX = 0, haciaY = 0;
  if (!dormido && !mostrandoInfo && !mostrandoNombre && !altavoz.activo) {
    haciaX = resbalar(-inclinaX * SIGNO_X);
    haciaY = resbalar(inclinaY * SIGNO_Y);
    if (mirandoLados) {       // primero a un lado y luego al otro
      bool primero = ahora - inicioMirarLados < MIRAR_LADOS_MS / 2;
      haciaX = primero ? -MIRAR_LADOS_PUNTOS : MIRAR_LADOS_PUNTOS;
    }
  }
  resbalaX += (haciaX - resbalaX) * SUAVIDAD;
  resbalaY += (haciaY - resbalaY) * SUAVIDAD;

  if (!parpadeando && (long)(ahora - proximoParpadeo) >= 0) {
    parpadeando = true;
    inicioParpadeo = ahora;
  }

  dibujarCara(ahora);
}

// Apaga la placa. Ojo: el resto sigue conectado a la batería
void apagarPorBateria() {
  paseo = SIN_PASEO;
  pararMarcha();
  Serial.println("Batería agotada. Me apago: apaga el interruptor.");
  Serial.flush();
  for (int i = 0; i < TOTAL_SERVOS; i++) soltarServo(i);
  WiFi.disconnect(true);
  tft.fillScreen(ILI9341_BLACK);
  esp_deep_sleep_start();       // solo vuelve con RESET o al encender
}

void leerBateria() {
  unsigned long ahora = millis();
  if (ahora - ultimaBateria < LEER_BATERIA_MS) return;
  ultimaBateria = ahora;

  uint32_t suma = 0;
  for (int i = 0; i < MUESTRAS_BATERIA; i++) {
    suma += analogReadMilliVolts(PIN_BATERIA);
  }
  float v = suma / (float)MUESTRAS_BATERIA / 1000.0 * DIVISOR
            * CALIBRACION_BATERIA;

  if (v < SIN_BATERIA_V) {      // no hay nada que vigilar
    voltiosBateria = 0;
    bateriaBaja = contandoBaja = contandoCritica = contandoApagarPi = false;
    return;
  }
  voltiosBateria = v;

  if (ahora - ultimoInformeBateria >= INFORMAR_BATERIA_MS) {
    ultimoInformeBateria = ahora;
    Serial.printf("Batería: %.2f V  %d %%\n", v, porcentajeBateria(v));
  }

  // También en la base: si la carga no alcanza, la batería sigue bajando
  if (v <= APAGAR_PI_V) {
    if (!contandoApagarPi) {
      contandoApagarPi = true;
      inicioApagarPi = ahora;
    } else if (ahora - inicioApagarPi >= APAGAR_PI_MS) {
      pedirApagado("batería a 6,6 V");
    }
  } else {
    contandoApagarPi = false;
  }

  // La placa no se duerme mientras la Pi se está apagando
  if (v <= APAGAR_V && !enCuenta(apagado)) {
    if (!contandoCritica) {
      contandoCritica = true;
      inicioCritica = ahora;
    } else if (ahora - inicioCritica >= APAGAR_MS) {
      apagarPorBateria();
    }
  } else {
    contandoCritica = false;
  }

  if (v <= BAJA_V) {
    if (!contandoBaja) {
      contandoBaja = true;
      inicioBaja = ahora;
    }
    bool toca = !bateriaBaja ? ahora - inicioBaja >= BAJA_MS
                             : ahora - ultimoAvisoBateria >= AVISO_BATERIA_MS;
    if (toca) {
      bateriaBaja = true;
      ultimoAvisoBateria = ahora;
      sonar(AVISO_BATERIA);
      Serial.println("Batería baja");
    }
  } else {
    contandoBaja = false;
    if (v > RECUPERADA_V) bateriaBaja = false;
  }
}

// ---- Paso 29: la base ----
#include "casa.h"

// "casa": desde el monitor o el móvil
void ordenCasa() {
  detener("vuelta a la base");
  empezarCasa();
}

// ---- Paso 31: la Raspberry Pi ----
#include "enlace.h"

// ---- Paso 35: seguir a una persona ----
// Devuelve nullptr si empieza, o por qué no
const char *empezarSeguir() {
  if (seguimiento.activo) return nullptr;
  if (apagado.fase != ENCENDIDO) return "Apagando";
  if (casaActiva()) return "Volviendo a la base: manda parar";
  if (!hayServos) return "No hay PCA9685";
  terminarGuia("voy a seguir");
  detener("voy a seguir");
  if (!puedeAndar()) return motivo;
  despertarPorAlguien();
  gestoActual = nullptr;
  frenarServos();
  cabezaFija = cabezaFuera = giroPendiente = false;
  siguiendo = inclinaPedida = brazosPedidos = false;
  empezar(seguimiento, millis());
  Serial.println("Siguiendo: toca, pulsa o usa el móvil para parar");
  return nullptr;
}

void terminarSeguir(const char *porque) {
  terminarGuia(porque);        // lo que para el seguimiento, para también esto
  if (!seguimiento.activo) return;
  seguimiento.activo = false;
  if (conduciendo() && !casaActiva()) pararMarcha();
  moverServo(INCLINA, 0);
  mirarAlFrente(GIRO_CADA_MIN);
  Serial.printf("Dejo de seguir: %s\n", porque);
}

// En cada vuelta: la seguridad no espera a la siguiente orden
void atenderSeguir() {
  if (!seguimiento.activo) return;
  unsigned long ahora = millis();
  if (caducado(seguimiento, ahora)) return terminarSeguir("cinco minutos");
  if (!piViva()) return terminarSeguir("sin latido de la Pi");
  if (hayContacto() || borde != SIN_BORDE || paseo != SIN_PASEO
      || casa != SIN_CASA || bateriaBaja) {
    return terminarSeguir("no puedo seguir");
  }
  ultimaPresencia = ahora;             // no se duerme
  contandoOscuro = false;
  if (!conduciendo()) return;
  if (ordenVieja(seguimiento, ahora)) {
    pararMarcha();
  } else if (seguimiento.v > 0
             && avanceSeguro(seguimiento.v, distanciaIzquierda.mm,
                             distanciaDerecha.mm, verBajo()) == 0) {
    seguimiento.v = 0;
    marchaPi(0, seguimiento.w);        // demasiado cerca: solo gira
  }
}

// ---- Paso 39: conducir con el mapa de la Pi ----
// Devuelve nullptr si empieza, o por qué no
const char *empezarGuia() {
  if (guia.activa) return nullptr;
  if (apagado.fase != ENCENDIDO) return "Apagando";
  if (casaActiva()) return "Volviendo a la base: manda parar";
  terminarSeguir("voy a usar el mapa");
  detener("voy a usar el mapa");
  if (!puedeAndar()) return motivo;
  despertarPorAlguien();
  gestoActual = nullptr;
  frenarServos();              // quietos mientras anda
  cabezaFija = cabezaFuera = giroPendiente = false;
  siguiendo = inclinaPedida = brazosPedidos = false;
  empezar(guia, millis());
  Serial.println("Con el mapa: toca, pulsa o usa el móvil para parar");
  return nullptr;
}

void terminarGuia(const char *porque) {
  if (!guia.activa) return;
  guia.activa = false;
  if (conduciendo() && !casaActiva()) pararMarcha();
  mirarAlFrente(GIRO_CADA_MIN);
  Serial.printf("Dejo el mapa: %s\n", porque);
}

// En cada vuelta: la seguridad no espera a la siguiente orden
void atenderGuia() {
  if (!guia.activa) return;
  unsigned long ahora = millis();
  if (caducada(guia, ahora)) return terminarGuia("diez minutos");
  if (!piViva()) return terminarGuia("sin latido de la Pi");
  if (hayContacto() || borde != SIN_BORDE || paseo != SIN_PASEO
      || casa != SIN_CASA || bateriaBaja) {
    return terminarGuia("no puedo seguir");
  }
  ultimaPresencia = ahora;             // no se duerme
  contandoOscuro = false;
  if (conduciendo() && ordenVieja(guia, ahora)) pararMarcha();
}

// ---- Paso 40: el interruptor de "decide solo" ----
void ponerSolo(bool si, const char *porque) {
  if (si && apagado.fase != ENCENDIDO) return;
  if (si == decideSolo.activo) return;
  decideSolo.activo = si;
  Serial.printf("Decide solo: %s (%s)\n", si ? "SÍ" : "no", porque);
  motivo = si ? "Decido solo" : "Ya no decido solo";
  sonar(BOTON);
  if (!si) {                     // lo que hubiera empezado, se acaba
    terminarSeguir(porque);
    if (casaActiva() || marchaActiva()) detener(porque);
    gestoActual = nullptr;
  }
}

// ---- Paso 32: apagado limpio ----
void pedirApagado(const char *porque) {
  if (apagado.fase != ENCENDIDO) return;
  Serial.printf("Apagando la Pi: %s\n", porque);
  cortarHabla();
  ponerSolo(false, "apagado");
  terminarSeguir("apagado");
  detener("apagado");
  pararMarcha();
  gestoActual = nullptr;
  mostrandoInfo = false;
  for (int i = 0; i < TOTAL_SERVOS; i++) soltarServo(i);
  piConfirma = false;
  pedir(apagado, millis());
  sonar(DORMIR);
}

void atenderApagado() {
  Apagado antes = apagado.fase;
  unsigned long ahora = millis();
  avanzar(apagado, ahora, piVista, ahora - ultimoPi, piConfirma);
  if (apagado.fase == antes) return;
  Serial.printf("Estado: %s\n", estadoRobot());
  if (apagado.fase == YA_PUEDES) sonar(EN_PUNTO);
  if (apagado.fase == NO_RESPONDE || apagado.fase == MIRA_LA_PI) sonar(NEGAR);
}

// ---- Paso 28: el móvil ----

// Solo desde tu red y con el código. Cinco fallos: medio minuto cerrado
bool permitido() {
  uint32_t mascara = (uint32_t)WiFi.subnetMask();
  if (((uint32_t)web.client().remoteIP() & mascara)
      != ((uint32_t)WiFi.localIP() & mascara)) {
    web.send(403, "text/plain", "Solo desde tu red");
    return false;
  }
  if (fallosCodigo >= FALLOS_CODIGO) {
    if (millis() - inicioBloqueo < BLOQUEO_CODIGO_MS) {
      web.send(403, "text/plain", "Espera medio minuto");
      return false;
    }
    fallosCodigo = 0;
  }
  if (web.arg("c") != String(codigoWeb)) {
    if (++fallosCodigo >= FALLOS_CODIGO) inicioBloqueo = millis();
    web.send(403, "text/plain", "Código incorrecto");
    return false;
  }
  fallosCodigo = 0;
  return true;
}

// Lo que se enseña como estado: la subtensión de la Pi va por delante
const char *estadoRobot() {
  if (apagado.fase == NO_RESPONDE) return "La Pi no responde: no cortes";
  if (apagado.fase == YA_PUEDES) return "Ya puedes apagar el interruptor";
  if (apagado.fase == MIRA_LA_PI) return "Sin confirmar: mira la luz de la Pi";
  if (apagado.fase != ENCENDIDO) {
    static char cuenta[32];
    snprintf(cuenta, sizeof(cuenta), "Apaga al llegar a 0: %d s",
             segundosRestantes(apagado, millis()));
    return cuenta;
  }
  if (subtensionAhora(piThrottled)) return "Subtensión en la Pi";
  if (huboSubtension(piThrottled)) return "La Pi ha tenido subtensión";
  return motivo;
}

void responderEstado() {
  char texto[128];
  snprintf(texto, sizeof(texto), "{\"v\":%.2f,\"pc\":%d,\"e\":\"%s\"}",
           voltiosBateria, porcentajeBateria(voltiosBateria), estadoRobot());
  web.sendHeader("Cache-Control", "no-store");
  web.send(200, "application/json", texto);
}

// El joystick: x e y de -100 a 100. Hacia abajo no hace nada
void atenderMando(int x, int y) {
  x = constrain(x, -100, 100);
  y = constrain(y, -100, 100);
  float v = y > ZONA_MUERTA ? y * VEL_AVANCE / 100 : 0;
  float w = abs(x) > ZONA_MUERTA ? x * MANDO_GIRO / 100 : 0;
  if (v == 0 && w == 0) {                  // centrado
    mandoSuelto = true;
    // Un mando abierto y sin tocar no corta el seguimiento
    if (conduciendo() && !casaActiva() && !seguimiento.activo && !guia.activa) {
      pararMarcha();
    }
    return;
  }
  if (!mandoSuelto || borde != SIN_BORDE) return;
  ponerSolo(false, "mando del móvil");
  terminarSeguir("mando del móvil");
  if (casaActiva()) {
    detener("mando del móvil");
    mandoSuelto = true;
  }
  if (!conduciendo()) {
    detener("mando del móvil");            // el paseo, si lo había
    mandoSuelto = true;
    if (!puedeAndar()) {
      mandoSuelto = false;
      return;
    }
    prepararMarcha();
    porDeshacerMm = 0;
  }
  marcarOrigen(true);
  conducir(v, w, false);
}

// Lista cerrada de botones
void atenderBoton(const String &o) {
  if (o == "solo") {
    ponerSolo(!decideSolo.activo, "móvil");
    return;
  }
  if (o == "para" || o == "casa" || o == "pasea") ponerSolo(false, "móvil");
  terminarSeguir("móvil");
  if (o == "para") {
    detener("móvil");
    motivo = "Parado";
  } else if (o == "casa") {
    ordenCasa();
  } else if (o == "pasea") {
    ordenPasea();
  } else if (o.startsWith("gesto ")) {
    ordenGesto(o.substring(6).c_str());
  } else if (o.length() == 1 && o[0] >= '1' && o[0] <= '6') {
    despertarPorAlguien();
    ponerCara(o[0] - '1');
  }
}

void iniciarWeb() {
  codigoWeb = 1000 + esp_random() % 9000;
  web.on("/", []() { web.send_P(200, "text/html; charset=utf-8", PAGINA); });
  web.on("/entra", []() {
    if (permitido()) responderEstado();
  });
  web.on("/o", []() {
    if (!permitido()) return;
    ordenWeb = true;
    latidoWeb();
    atenderMando(web.arg("x").toInt(), web.arg("y").toInt());
    ordenWeb = false;
    responderEstado();
  });
  web.on("/cmd", []() {
    if (!permitido()) return;
    ordenWeb = true;
    latidoWeb();
    atenderBoton(web.arg("o"));
    ordenWeb = false;
    responderEstado();
  });
  web.begin();
}

// Se llama en cada vuelta. La tarea de marcha no espera a la web
void atenderWeb() {
  if (enBase) return;
  if (WiFi.status() == WL_CONNECTED && !webAnunciada && MDNS.begin(NOMBRE_RED)) {
    webAnunciada = true;
    MDNS.addService("http", "tcp", 80);
    Serial.printf("Web: http://%s.local o http://%s\n", NOMBRE_RED,
                  WiFi.localIP().toString().c_str());
  }
  web.handleClient();
  // La tarea de marcha ya corta a los 500 ms; aquí se cierra el paseo
  if ((paseo != SIN_PASEO || borde != SIN_BORDE || casa != SIN_CASA)
      && webCallada()) {
    detener("sin órdenes del móvil");
  }
}

void setup() {
  pararPinesMotor();                  // lo primero: quietos
  Serial.begin(115200);
  pinMode(PIN_BOTON, INPUT_PULLUP);   // resistencia interna: en alto
  pinMode(PIN_TACTIL, INPUT_PULLDOWN);  // sin sensor, se lee cero
  pinMode(PIN_RADAR, INPUT_PULLDOWN);   // sin radar, no hay nadie

  SPI.begin(PIN_SCK, -1, PIN_MOSI, PIN_CS);
  tft.begin(VELOCIDAD_SPI);
  tft.setRotation(1);    // horizontal: 320 x 240
  tft.fillScreen(ILI9341_BLACK);

  Wire.begin(PIN_SDA, PIN_SCL);
  crearCandadoBus();
  hayLuz = sensorLuz.begin(BH1750::CONTINUOUS_HIGH_RES_MODE,
                           LUZ_DIRECCION, &Wire);
  if (!hayLuz) {
    Serial.println("No encuentro el sensor de luz. Sigo sin él.");
  }

  // Prueba las dos direcciones posibles
  hayClima = sensorClima.begin(CLIMA_DIRECCION, &Wire)
             || sensorClima.begin(CLIMA_DIRECCION_2, &Wire);
  if (hayClima) medirClima();
  else Serial.println("No encuentro el sensor BME280. Sigo sin él.");

  iniciarDistancias(MEDIR_MS);
  distanciaIzquierda.mm = distanciaDerecha.mm = SIN_OBJETO_MM;
  if (!distanciaIzquierda.hay) Serial.println("Falta el sensor izquierdo.");
  if (!distanciaDerecha.hay) Serial.println("Falta el sensor derecho.");
  if (!hayExpansor) Serial.println("Falta el MCP23017.");
  if (!distanciaBajo.hay) Serial.println("Falta el sensor bajo: no andaré.");

  hayMovimiento = sensorMovimiento.begin(MOVIMIENTO_DIRECCION, &Wire);
  if (hayMovimiento) {
    sensorMovimiento.setAccelerometerRange(MPU6050_RANGE_8_G);
    sensorMovimiento.setGyroRange(MPU6050_RANGE_500_DEG);
    sensorMovimiento.setFilterBandwidth(MPU6050_BAND_44_HZ);
  } else {
    Serial.println("No encuentro el sensor de movimiento. Sigo sin él.");
  }

  iniciarServos();

  if (lienzo.getBuffer() == nullptr) {
    Serial.println("Sin memoria para el dibujo");
  }

  proximoParpadeo = millis() + random(PARPADEO_MIN, PARPADEO_MAX + 1);
  Serial.println("Escribe: pasea, recto, avanza 20, gira 90, para, nombre Pepe, volumen 6, ver, prueba, centro, cabeza 30, inclina 15, brazos 90 0, gesto baile, escucha si/no, o del 1 al 6");

  lienzo.setTextWrap(false);

  setenv("TZ", ZONA, 1);
  tzset();
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_NOMBRE, WIFI_CLAVE);   // no espera a que conecte
  WiFi.setSleep(false);                  // responde antes al móvil
  iniciarWeb();
  iniciarEnlace();

  cargarAjustes();
  verAjustes();
  iniciarMarcha();
  iniciarCasa();
  iniciarAudio();
  sonar(SALUDO);
  mostrandoNombre = true;
  inicioNombre = millis();
}

void loop() {
  leerOrdenes();
  guardarCara();
  leerBoton();
  actualizarCuenta();
  leerTactil();
  leerRadar();
  leerLuz();
  leerClima();
  leerDistancia();
  leerMovimiento();
  leerMicrofono();
  atenderVoz();
  leerWifi();
  atenderWeb();
  atenderEnlace();
  atenderSeguir();
  atenderGuia();
  atenderApagado();
  leerBateria();
  vigilarRegreso();
  if (paseo != SIN_PASEO || borde != SIN_BORDE || conduciendo()) {   // andando no se duerme
    ultimaPresencia = millis();
    contandoOscuro = false;
    if (bateriaBaja && casa == SIN_CASA) detener("batería baja");
  }
  atenderMarcha();
  actualizarBorde();
  mirarYElegir();
  volverACasa();
  atenderBase();
  // En la base o apagando, servos sueltos
  if (!enBase && apagado.fase == ENCENDIDO) {
    actualizarGesto();
    comportarCabeza();
    comportarBrazos();
    actualizarServos();
  }
  vigilarEnPunto();
  animar();
}
