// Vuelta a la base y carga (paso 29). Se incluye desde main.ino cuando ya
// están declaradas la marcha, los servos, la web y la batería.
#pragma once
#include "faros.h"
#include "rumbo_casa.h"

const int PIN_IR_IZQ = 4, PIN_IR_DER = 2;       // TSOP38238
const unsigned long FARO_VALE_MS = 250;         // cuánto dura una visión
const float CASA_BUSCA = 35.0;                  // mm/s al girar buscando
const float CASA_VEL = 100.0;                   // 0,1 m/s
const float CASA_VEL_FINAL = 40.0;              // 0,04 m/s
const int TRAMO_FINAL_MM = 150;                 // según el sensor bajo
const unsigned long BUSCAR_MS = 20000;          // algo más de una vuelta
const unsigned long ACERCAR_MS = 30000;
const unsigned long FINAL_MS = 8000;
const unsigned long CONTACTO_MS = 1000;         // espera los 5 V
const int INTENTOS_CASA = 3;
const float SEPARARSE_MM = 100;                 // al fallar y al salir
const float CARGADA_V = 8.35;
const unsigned long CARGADA_MS = 30UL * 60 * 1000;
const unsigned long CARGA_MAXIMA_MS = 8UL * 60 * 60 * 1000;   // 6000 mAh
const unsigned long REINTENTO_CASA_MS = 10000;
const uint16_t COLOR_TENUE = 0x18E3;            // casi negro

int intentos = 0;
unsigned long inicioFase = 0;
unsigned long ultimoFaroMs = 0;
bool bordeEnCasa = false;
unsigned long ultimoAutoCasa = 0;
bool autoCasaHecho = false;

// En la base
bool enBase = false;
bool saliendoDeBase = false;
bool cargaTerminada = false;
float rastroBase = 0;                // camino para salir; 0: puesto a mano
unsigned long inicioCarga = 0;
unsigned long inicioLlena = 0;

// Lo escriben las interrupciones: cuándo vio cada receptor cada faro
volatile unsigned long faroVisto[2][3] = {{0}};
Receptor receptorIzq = {0, 0}, receptorDer = {0, 0};

void IRAM_ATTR flancoIzq() {
  int faro = flancoFaro(receptorIzq, micros());
  if (faro) faroVisto[0][faro] = millis();
}

void IRAM_ATTR flancoDer() {
  int faro = flancoFaro(receptorDer, micros());
  if (faro) faroVisto[1][faro] = millis();
}

void iniciarCasa() {
  pinMode(PIN_IR_IZQ, INPUT_PULLUP);
  pinMode(PIN_IR_DER, INPUT_PULLUP);
  attachInterrupt(PIN_IR_IZQ, flancoIzq, FALLING);
  attachInterrupt(PIN_IR_DER, flancoDer, FALLING);
}

bool faroReciente(int receptor, int faro) {
  unsigned long t = faroVisto[receptor][faro];
  return t != 0 && millis() - t < FARO_VALE_MS;
}

Visto verFaros() {
  bool ii = faroReciente(0, FARO_IZQUIERDO), id = faroReciente(0, FARO_DERECHO);
  bool di = faroReciente(1, FARO_IZQUIERDO), dd = faroReciente(1, FARO_DERECHO);
  return {ii || id, di || dd, ii || di, id || dd};
}

bool casaActiva() { return casa != SIN_CASA; }
void cancelarCasa() { casa = SIN_CASA; }

void cambiarFase(int fase) {
  casa = fase;
  inicioFase = millis();
}

// No se puede: quieto y avisando
void rendirseCasa(const char *porque) {
  casa = SIN_CASA;
  pararMarcha();
  motivo = porque;
  finAyuda = millis() + AYUDA_MS;
  sonar(NEGAR);
  Serial.println(porque);
}

void empezarCasa() {
  if (casa != SIN_CASA || enBase) return;
  if (!puedeAndar(true)) return;
  prepararMarcha();
  cabezaFija = false;
  porDeshacerMm = 0;
  intentos = 1;
  bordeEnCasa = false;
  cambiarFase(BUSCANDO);
  motivo = "Volviendo a la base";
  Serial.println(motivo);
}

// Un intento menos. Si queda alguno, se separa y vuelve a buscar
void fallarIntento() {
  pararMarcha();
  if (intentos >= INTENTOS_CASA) {
    rendirseCasa("No encuentro la base: ayúdame");
    return;
  }
  intentos++;
  Suelo suelo = verSuelo();
  float atras = min(SEPARARSE_MM, suelo.rastroMm);
  if (casa != BUSCANDO && atras > 5) {
    desandarRuedas(atras, 0);
    cambiarFase(SEPARANDOSE);
  } else {
    cambiarFase(BUSCANDO);
  }
}

void volverACasa() {
  if (casa == SIN_CASA) return;
  ultimaPresencia = millis();
  if (hayContacto()) return;         // ya está: lo recoge atenderBase
  if (borde != SIN_BORDE) {          // primero, el borde
    bordeEnCasa = true;
    return;
  }
  if (bordeEnCasa) {                 // ya apartado: otro intento
    bordeEnCasa = false;
    cambiarFase(BUSCANDO);
    if (++intentos > INTENTOS_CASA) rendirseCasa("No encuentro la base: ayúdame");
    return;
  }
  unsigned long t = millis() - inicioFase;
  Visto v = verFaros();
  if (v.receptorIzq || v.receptorDer) ultimoFaroMs = millis();
  Mando m = haciaCasa(v);
  int bajo = verBajo();

  if (casa == BUSCANDO) {
    if (!m.nada) cambiarFase(ACERCANDO);
    else if (t >= BUSCAR_MS) fallarIntento();
    else conducir(0, CASA_BUSCA, false);
  } else if (casa == ACERCANDO) {
    if (bajo <= TRAMO_FINAL_MM && millis() - ultimoFaroMs < 500) {
      cambiarFase(TRAMO_FINAL);
    } else if (t >= ACERCAR_MS || millis() - ultimoFaroMs >= 2000) {
      fallarIntento();
    } else {                  // si no ve nada, espera quieto
      conducir(m.avanzar ? CASA_VEL : 0, m.giro, false);
    }
  } else if (casa == TRAMO_FINAL) {
    // Aquí no frena por obstáculo: lo que tiene delante es la base
    if (t >= FINAL_MS) fallarIntento();
    else conducir(CASA_VEL_FINAL, m.avanzar ? m.giro : 0, true);
  } else if (casa == TOCANDO) {
    if (t >= CONTACTO_MS) fallarIntento();
  } else if (casa == SEPARANDOSE) {
    if (!marchaActiva()) cambiarFase(BUSCANDO);
  }
}

void apagarWifi() {
  web.stop();
  MDNS.end();
  webAnunciada = false;
  WiFi.disconnect(true);
  WiFi.mode(WIFI_OFF);
}

void encenderWifi() {
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_NOMBRE, WIFI_CLAVE);
  WiFi.setSleep(false);
  ultimoIntentoWifi = millis();
  web.begin();
}

void entrarEnBase() {
  enBase = true;
  // Solo si ha llegado solo hay un camino que desandar
  rastroBase = casa != SIN_CASA ? verSuelo().rastroMm : 0;
  casa = SIN_CASA;
  detener("en la base");
  borde = SIN_BORDE;
  gestoActual = nullptr;
  cargaTerminada = false;
  inicioCarga = millis();
  inicioLlena = 0;
  apagarWifi();
  sonar(EN_PUNTO);
  motivo = "En la base";
  Serial.println("En la base: cargando. Motores, servos y wifi apagados");
}

void dejarBase() {
  enBase = saliendoDeBase = false;
  permitirSalida(false);
  rastroBase = 0;
  olvidarRastro();
  encenderWifi();
  Serial.println("Fuera de la base");
}

// Carga completa: sale por donde ha venido
void salirCargado() {
  cargaTerminada = true;
  float atras = min(SEPARARSE_MM, rastroBase);
  Suelo suelo = verSuelo();
  if (atras <= 5 || !suelo.contesta || suelo.falta) {
    Serial.println("Cargado. No sé salir sin ir a ciegas: sácame tú");
    return;
  }
  saliendoDeBase = true;
  permitirSalida(true);
  marcarOrigen(false);
  desandarRuedas(atras, 0);
  Serial.println("Cargado: salgo de la base");
}

void atenderBase() {
  bool contacto = hayContacto();
  if (!enBase) {
    if (contacto) entrarEnBase();
    return;
  }
  for (int i = 0; i < TOTAL_SERVOS; i++) soltarServo(i);
  if (saliendoDeBase) {
    if (marchaActiva()) return;
    saliendoDeBase = false;
    permitirSalida(false);
    if (!contacto) dejarBase();
    return;
  }
  if (!contacto) {              // lo han quitado a mano
    dejarBase();
    return;
  }
  if (cargaTerminada) return;
  if (voltiosBateria < CARGADA_V) inicioLlena = 0;
  else if (inicioLlena == 0) inicioLlena = millis();
  bool llena = inicioLlena != 0 && millis() - inicioLlena >= CARGADA_MS;
  if (llena || millis() - inicioCarga >= CARGA_MAXIMA_MS) salirCargado();
}

// A 6,8 V vuelve solo, una vez por cada aviso
void vigilarRegreso() {
  if (!bateriaBaja) {
    autoCasaHecho = false;
    return;
  }
  if (autoCasaHecho || enBase || casa != SIN_CASA || borde != SIN_BORDE) return;
  if (millis() - ultimoAutoCasa < REINTENTO_CASA_MS) return;
  ultimoAutoCasa = millis();
  detener("batería baja");
  marcarOrigen(false);
  empezarCasa();
  autoCasaHecho = casa != SIN_CASA;
}

// Pantalla en la base: casi negra, con la carga
void dibujarBase() {
  int y = CENTRO_Y - LIENZO_Y;
  for (int lado = -1; lado <= 1; lado += 2) {
    lienzo.fillRect(CENTRO_X + lado * SEPARACION - LIENZO_X - OJO_ANCHO / 2, y,
                    OJO_ANCHO, OJO_ALTO_CERRADO, COLOR_TENUE);
  }
  if (voltiosBateria <= 0) return;
  lienzo.setTextSize(2);
  lienzo.setTextColor(COLOR_TENUE);
  lienzo.setCursor(CENTRO_X - LIENZO_X - 18, y + 22);
  lienzo.printf("%d %%", porcentajeBateria(voltiosBateria));
}
