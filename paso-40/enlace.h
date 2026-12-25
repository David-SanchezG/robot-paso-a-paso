// Enlace con la Raspberry Pi por el segundo puerto USB (pines 19 y 20).
// El monitor de depuración sigue en el puerto UART. La Pi pide; aquí se
// decide si es seguro. Protocolo: ver PROTOCOLO.md
#pragma once
#include <Arduino.h>
#include <HWCDC.h>
#include "cJSON.h"
#include "tramas.h"

const unsigned long TELEMETRIA_MS = 100;    // 10 veces por segundo
const float PI_V_MAXIMA = 150;              // mm/s; nunca hacia atrás
const float PI_W_MAXIMA = 70;               // grados por segundo
const size_t TEXTO_MAXIMO = 20;

HWCDC usbPi;                                // USB nativo (pines 19 y 20)
Analizador analizadorPi;
unsigned long inicioPendiente = 0;
uint32_t avanceVisto = 0;
unsigned long ultimoPi = 0;                 // último latido u orden válida
bool piVista = false;
unsigned long ultimaTelemetria = 0;

bool piViva() { return piVista && !piCallada(millis(), ultimoPi); }

// Si no cabe entera, no se envía: nunca media trama
bool enviarDatos(char tipo, const uint8_t *datos, size_t largo) {
  static uint8_t trama[TRAMA_MAX + TRAMA_SOBRA];
  size_t n = montarTrama(tipo, datos, largo, trama);
  if (n == 0 || usbPi.availableForWrite() < (int)n) return false;
  usbPi.write(trama, n);
  return true;
}

void enviarTrama(char tipo, const char *datos) {
  enviarDatos(tipo, (const uint8_t *)datos, strlen(datos));
}

// ---- Paso 37: la voz que llega de la Pi ----
const unsigned long INFORME_HABLA_MS = 40;
unsigned long ultimoInforme37 = 0;
bool informarFin = false;

void informarHabla() {
  uint8_t p[6];
  portENTER_CRITICAL(&candadoVoz);
  altavoz.informe(p);
  portEXIT_CRITICAL(&candadoVoz);
  enviarDatos('P', p, sizeof(p));
}

void cortarHabla() {
  portENTER_CRITICAL(&candadoVoz);
  altavoz.cortar();
  portEXIT_CRITICAL(&candadoVoz);
  informarHabla();
}

void llegaVoz(const uint8_t *datos, size_t largo) {
  if (colaSonidos == nullptr || apagado.fase != ENCENDIDO) return;
  portENTER_CRITICAL(&candadoVoz);
  bool vale = altavoz.recibir(datos, largo, millis());
  portEXIT_CRITICAL(&candadoVoz);
  if (vale) {
    sonando = true;               // deja de oír ya
    informarFin = true;
  }
}

// Cuánto lleva gastado: con esto la Pi no se adelanta
void atenderHabla() {
  if (!informarFin || millis() - ultimoInforme37 < INFORME_HABLA_MS) return;
  ultimoInforme37 = millis();
  informarFin = altavoz.activo;    // al acabar, un último aviso
  informarHabla();
}

// ---- Paso 36: el micrófono hacia la Pi ----
Empaquetador paqueteAudio;

void callarAudio() {
  paqueteAudio.vaciar();
  hayAudioEnviado = false;
}

// Aquí se decide: apagado de fábrica y callado mientras el robot suena
void mandarAudio(const int16_t *mono, int tramas) {
  if (apagado.fase != ENCENDIDO
      || !puedeOir(oidoActivado, piViva(), piEscucha, sonando,
                   millis() - finSonido, ECO_VOZ_MS)) {
    paqueteAudio.vaciar();
    return;
  }
  paqueteAudio.meter(mono, tramas, [](const uint8_t *d, size_t n) {
    if (!enviarDatos('A', d, n)) return;
    audioEnviado = millis();
    hayAudioEnviado = true;
  });
}

void responderPi(int id, const char *fallo) {
  char texto[160];
  snprintf(texto, sizeof(texto), "{\"id\":%d,\"ok\":%s,\"msg\":\"%s\"}", id,
           fallo == nullptr ? "true" : "false",
           fallo == nullptr ? "" : fallo);
  enviarTrama('R', texto);
}

void anotarPi() {
  ultimoPi = millis();
  piVista = true;
  latidoPi();                     // lo mira la tarea de marcha
}

bool numero(const cJSON *o, const char *clave, float &v) {
  const cJSON *x = cJSON_GetObjectItemCaseSensitive(o, clave);
  if (!cJSON_IsNumber(x)) return false;
  v = x->valuedouble;
  return isfinite(v);
}

const char *cadena(const cJSON *o, const char *clave) {
  const cJSON *x = cJSON_GetObjectItemCaseSensitive(o, clave);
  return cJSON_IsString(x) ? x->valuestring : "";
}

// Marcha continua: como el joystick del móvil
const char *marchaPi(float v, float w) {
  if (v < 0 || v > PI_V_MAXIMA || fabsf(w) > PI_W_MAXIMA) {
    return "v de 0 a 150 y w de -70 a 70";
  }
  if (v == 0 && w == 0) {
    if (conduciendo() && !casaActiva()) pararMarcha();
    return nullptr;
  }
  if (casaActiva()) return "Volviendo a la base: manda parar";
  if (borde != SIN_BORDE) return "Apartándome del borde";
  if (!conduciendo()) {
    detener("orden de la Pi");
    if (!puedeAndar()) return motivo;
    prepararMarcha();
    porDeshacerMm = 0;
  }
  marcarOrigen(false, true);
  // De grados por segundo a milímetros por segundo de cada rueda
  conducir(v, w * DEG_TO_RAD * SEPARACION_MM / 2, false);
  return nullptr;
}

const char *empezarSeguir();
const char *empezarGuia();

// La lista cerrada. Devuelve nullptr si la acepta, o por qué no
const char *ordenPi(const cJSON *j) {
  const char *o = cadena(j, "o");
  float a = 0, b = 0;
  if (!valeAuto(decideSolo, cJSON_IsTrue(
        cJSON_GetObjectItemCaseSensitive(j, "auto")))) {
    return "Decide solo está apagado";
  }
  if (strcmp(o, "solo") == 0) {      // solo lo manda la página de la Pi
    const cJSON *v = cJSON_GetObjectItemCaseSensitive(j, "v");
    if (!cJSON_IsBool(v)) return "Falta v";
    ponerSolo(cJSON_IsTrue(v), "página de la Pi");
    return nullptr;
  }
  if (strcmp(o, "escucha") == 0) {
    const cJSON *v = cJSON_GetObjectItemCaseSensitive(j, "v");
    if (!cJSON_IsBool(v)) return "Falta v";
    ponerEscucha(cJSON_IsTrue(v));
    return nullptr;
  }
  if (strcmp(o, "seguir") == 0) {
    if (cJSON_IsTrue(cJSON_GetObjectItemCaseSensitive(j, "v"))) {
      return empezarSeguir();
    }
    terminarSeguir("la Pi");
    return nullptr;
  }
  if (strcmp(o, "explorar") == 0) {
    if (cJSON_IsTrue(cJSON_GetObjectItemCaseSensitive(j, "v"))) {
      return empezarGuia();
    }
    terminarGuia("la Pi");
    return nullptr;
  }
  // Una marcha con el mapa lleva "explora": si ya se paró aquí, no vale
  bool explora = cJSON_IsTrue(cJSON_GetObjectItemCaseSensitive(j, "explora"));
  if (explora && !guia.activa) return "Ya no estoy explorando";
  if (guia.activa && !valeGuiando(o, explora && strcmp(o, "marcha") == 0)
      && strcmp(o, "seguir") != 0) {
    return "Usando el mapa: manda parar";
  }
  // Una marcha de seguimiento lleva "sigue": si ya se paró aquí, no vale
  bool sigue = cJSON_IsTrue(cJSON_GetObjectItemCaseSensitive(j, "sigue"));
  if (sigue && !seguimiento.activo) return "Ya no estoy siguiendo";
  if (seguimiento.activo && !sigue && strcmp(o, "parar") != 0
      && strcmp(o, "cabeza") != 0 && strcmp(o, "cara") != 0
      && strcmp(o, "texto") != 0 && strcmp(o, "volumen") != 0
      && strcmp(o, "escucha") != 0) {
    return "Siguiendo: manda parar";
  }
  if (strcmp(o, "parar") == 0) {
    cortarHabla();
    terminarSeguir("la Pi");
    detener("la Pi");
    frenarServos();
    gestoActual = nullptr;
    return nullptr;
  }
  if (strcmp(o, "marcha") == 0) {
    if (!numero(j, "v", a) || !numero(j, "w", b)) return "Faltan v y w";
    if (sigue) {
      a = avanceSeguro(a, distanciaIzquierda.mm, distanciaDerecha.mm,
                       verBajo());
      seguimiento.ultimaOrden = millis();
      seguimiento.v = a;
      seguimiento.w = b;
    }
    if (explora) guia.ultimaOrden = millis();
    return marchaPi(a, b);
  }
  if (strcmp(o, "avanzar") == 0 || strcmp(o, "girar") == 0) {
    bool avanzar = o[0] == 'a';
    if (!numero(j, avanzar ? "cm" : "grados", a) || a == 0) return "Falta cuánto";
    if (avanzar && (a < 0 || a > AVANCE_MAXIMO_CM)) return "cm de 1 a 100";
    if (!avanzar && fabsf(a) > GIRO_MAXIMO) return "grados de -360 a 360";
    detener("orden de la Pi");
    if (!puedeAndar()) return motivo;
    char texto[16];
    snprintf(texto, sizeof(texto), "%.1f", a);
    if (avanzar) ordenAvanza(texto);
    else ordenGira(texto);
    return marchaActiva() ? nullptr : motivo;
  }
  if (strcmp(o, "casa") == 0) {
    if (hayContacto()) return nullptr;
    ordenCasa();
    return casaActiva() ? nullptr : motivo;
  }
  if (strcmp(o, "cara") == 0) {
    for (int i = 0; i < TOTAL_CARAS; i++) {
      if (strcmp(cadena(j, "v"), NOMBRES[i]) != 0) continue;
      despertarPorAlguien();
      caraElegida = i;          // no se guarda en la memoria de la placa
      caraGuardada = i;
      return nullptr;
    }
    return "Cara desconocida";
  }
  if (strcmp(o, "volumen") == 0) {
    if (!numero(j, "n", a) || a < 0 || a > 10) return "n de 0 a 10";
    volumen = (int)a;           // tampoco se guarda
    return nullptr;
  }
  if (strcmp(o, "texto") == 0) {
    const char *s = cadena(j, "s");
    if (*s == '\0' || strlen(s) > TEXTO_MAXIMO) return "s de 1 a 20 letras";
    for (const char *p = s; *p; p++) {
      if (*p < 32 || *p > 126) return "Sin tildes ni signos raros";
    }
    strlcpy(textoPi, s, sizeof(textoPi));
    textoPiEn = millis();
    return nullptr;
  }
  if (strcmp(o, "dormir") == 0) {
    detener("a dormir");
    gestoActual = nullptr;
    frenarServos();
    dormidoPorOrden = true;
    actualizarSueno();
    return nullptr;
  }
  // Desde aquí, todo mueve servos
  if (hayContacto()) return "Estoy en la base";
  if (!hayServos) return "No hay PCA9685";
  if (strcmp(o, "gesto") == 0) {
    for (int i = 0; i < TOTAL_GESTOS; i++) {
      if (strcmp(cadena(j, "v"), GESTOS[i].nombre) != 0) continue;
      cabezaFija = false;
      despertarPorAlguien();
      gestoActual = nullptr;
      frenarServos();
      return hacerGesto(i) ? nullptr : "Andando no hago gestos";
    }
    return "Gesto desconocido";
  }
  if (strcmp(o, "cabeza") == 0) {
    bool hayGiro = numero(j, "giro", a), hayInclina = numero(j, "inclina", b);
    if (!hayGiro && !hayInclina) return "Falta giro o inclina";
    if ((hayGiro && fabsf(a) > CABEZA_LIMITE)
        || (hayInclina && fabsf(b) > INCLINA_LIMITE)) {
      return "giro de -60 a 60, inclina de -20 a 20";
    }
    despertarPorAlguien();
    cabezaFija = false;
    gestoActual = nullptr;
    siguiendo = false;
    if (seguimiento.activo) {       // muchas por segundo: directas al servo
      if (hayGiro) {
        giroPedido = a;
        moverServo(CABEZA, a);
      }
      if (hayInclina) moverServo(INCLINA, b);
      return nullptr;
    }
    if (hayGiro) {
      pedirGiro(a);
      cabezaFuera = true;
      proximoGiro = finOrdenCabeza = millis() + PAUSA_ORDEN_MS;
    }
    if (hayInclina) {
      inclinaPedida = true;
      inicioInclina = millis();
      moverServo(INCLINA, b);
    }
    return nullptr;
  }
  if (strcmp(o, "brazos") == 0) {
    if (!numero(j, "izq", a) || !numero(j, "der", b) || a < 0 || a > BRAZO_MAXIMO
        || b < 0 || b > BRAZO_MAXIMO) {
      return "izq y der de 0 a 120";
    }
    despertarPorAlguien();
    cabezaFija = false;
    gestoActual = nullptr;
    brazosPedidos = true;
    inicioBrazos = millis();
    ponerBrazos(a, b);
    return nullptr;
  }
  return "Orden desconocida";
}

// El latido trae el estado de la Pi:
// {"thr":0,"apagando":false,"camara":false,"oye":true}
void leerLatido(const uint8_t *datos, size_t largo) {
  cJSON *j = cJSON_ParseWithLength((const char *)datos, largo);
  if (j == nullptr) return;
  float thr;
  if (numero(j, "thr", thr) && thr >= 0) {
    bool antes = subtensionAhora(piThrottled);
    piThrottled = (uint32_t)thr;
    if (!antes && subtensionAhora(piThrottled)) {
      Serial.println("Subtensión en la Pi: revisa su cable");
      sonar(AVISO_BATERIA);
    }
  }
  const cJSON *a = cJSON_GetObjectItemCaseSensitive(j, "apagando");
  if (cJSON_IsBool(a)) piConfirma = cJSON_IsTrue(a);
  const cJSON *c = cJSON_GetObjectItemCaseSensitive(j, "camara");
  if (cJSON_IsBool(c)) camaraPi = cJSON_IsTrue(c);
  piEscucha = cJSON_IsTrue(cJSON_GetObjectItemCaseSensitive(j, "oye"));
  cJSON_Delete(j);
}

void llegaTrama(uint8_t tipo, const uint8_t *datos, size_t largo) {
  if (tipo == 'L') {
    anotarPi();
    leerLatido(datos, largo);
    return;
  }
  if (tipo == 'S') {
    llegaVoz(datos, largo);
    return;
  }
  if (tipo != 'C') return;
  cJSON *j = cJSON_ParseWithLength((const char *)datos, largo);
  float id = 0;
  if (j == nullptr || !numero(j, "id", id)) {
    responderPi(0, "JSON no válido");
  } else {
    // Cuenta como señal de vida si la orden existe, aunque no se pueda
    anotarPi();
    ordenDeLaPi = true;
    const char *fallo = apagado.fase == ENCENDIDO ? ordenPi(j) : "Apagando";
    ordenDeLaPi = false;
    responderPi((int)id, fallo);
  }
  cJSON_Delete(j);
}

const char *estadoRobot();

void enviarTelemetria() {
  long izq, der;
  leerCuentas(izq, der);
  float grados;
  {
    CandadoMarcha candado;
    grados = rumbo;
  }
  // Paso 39: milímetros de cada rueda desde que se encendió, con signo
  float mmIzq = izq * SIGNO_ENCODER_IZQ * ruedaIzq.mmPorCuenta;
  float mmDer = der * SIGNO_ENCODER_DER * ruedaDer.mmPorCuenta;
  Suelo suelo = verSuelo();
  // El nombre puede llevar comillas o barras: se escapan
  char quien[2 * NOMBRE_MAXIMO + 1];
  int k = 0;
  for (const char *p = nombre; *p; p++) {
    if (*p == '"' || *p == '\\') quien[k++] = '\\';
    quien[k++] = *p;
  }
  quien[k] = '\0';
  char hora[6] = "";
  struct tm t;
  if (horaActual(t)) strftime(hora, sizeof(hora), "%H:%M", &t);
  char calor[8] = "null";
  if (!isnan(temperatura)) snprintf(calor, sizeof(calor), "%.1f", temperatura);
  char texto[1024];
  snprintf(texto, sizeof(texto),
    "{\"bat\":%.2f,\"pc\":%d,\"dist\":{\"izq\":%d,\"der\":%d,\"bajo\":%d},"
    "\"suelo\":{\"ok\":%s,\"falta\":%d},\"base\":%s,\"mov\":\"%s\","
    "\"estado\":\"%s\",\"enc\":[%ld,%ld],\"rumbo\":%.1f,\"info\":%u,"
    "\"apagar\":%s,\"codigo\":%d,\"camara\":%s,\"cabeza\":%.1f,\"sigue\":%s,"
    "\"nombre\":\"%s\",\"escucha\":%s,\"despierto\":%s,\"hora\":\"%s\","
    "\"temp\":%s,\"vol\":%d,\"odo\":[%.1f,%.1f],\"guia\":%s,\"solo\":%s,\"alguien\":%s,\"lux\":%.0f,"
    "\"caricias\":%lu,\"cogido\":%lu}",
    voltiosBateria, porcentajeBateria(voltiosBateria),
    distanciaIzquierda.mm, distanciaDerecha.mm, verBajo(),
    suelo.contesta ? "true" : "false", suelo.falta,
    hayContacto() ? "true" : "false", marchaActiva() ? "marcha" : "quieto",
    estadoRobot(), izq, der, grados, (unsigned)pulsacionesLargas,
    apagado.fase == PIDIENDO || apagado.fase == NO_RESPONDE ? "true" : "false",
    codigoWeb, camaraPi ? "true" : "false", servos[CABEZA].actual,
    seguimiento.activo ? "true" : "false",
    quien, oidoActivado ? "true" : "false", escuchando ? "true" : "false",
    hora, calor, (int)volumen, mmIzq, mmDer, guia.activa ? "true" : "false", decideSolo.activo ? "true" : "false",
    digitalRead(PIN_RADAR) ? "true" : "false", luzActual, caricias,
    vecesCogido);
  enviarTrama('T', texto);
}

void iniciarEnlace() {
  usbPi.setRxBufferSize(16384);      // cabe todo lo que la Pi adelanta
  usbPi.setTxBufferSize(8192);       // caben varias tramas de audio
  usbPi.begin();
  usbPi.setTxTimeoutMs(2);    // sin Pi no se queda esperando
}

// Se llama en cada vuelta del bucle
void atenderEnlace() {
  uint8_t trozo[128];
  for (int vuelta = 0; vuelta < 128 && usbPi.available() > 0; vuelta++) {
    size_t n = usbPi.read(trozo, sizeof(trozo));
    analizadorPi.meter(trozo, n, llegaTrama);
  }
  atenderHabla();
  unsigned long ahora = millis();
  if (analizadorPi.n == 0 || analizadorPi.avance != avanceVisto) {
    avanceVisto = analizadorPi.avance;
    inicioPendiente = ahora;
  } else if (ahora - inicioPendiente > TRAMA_CADUCA_MS) {
    analizadorPi.caducar(llegaTrama);
  }
  // La tarea de marcha ya corta los motores; aquí se cierra lo demás
  if ((paseo != SIN_PASEO || borde != SIN_BORDE || casa != SIN_CASA)
      && piMuda()) {
    detener("sin latido de la Pi");
  }
  if (ahora - ultimaTelemetria >= TELEMETRIA_MS) {
    ultimaTelemetria = ahora;
    enviarTelemetria();
  }
}
