// El búfer de voz y las tramas de la ESP32, como biblioteca para
// prueba_voz.py (que pone el reloj y el USB)
#include "../../altavoz.h"
#include "../../tramas.h"

static Altavoz altavoz;
static Analizador analizador;
static size_t maximo = 0;

extern "C" {
void reiniciar() {
  altavoz = Altavoz();
  analizador = Analizador();
  maximo = 0;
}
void meter(const uint8_t *d, size_t n, uint32_t ahora) {
  analizador.meter(d, n, [&](uint8_t tipo, const uint8_t *dd, size_t largo) {
    if (tipo == 'S') altavoz.recibir(dd, largo, ahora);
    if (altavoz.n > maximo) maximo = altavoz.n;
  });
}
size_t sacar(int16_t *s, size_t max, uint32_t ahora) {
  return altavoz.sacar(s, max, ahora);
}
void cortar() { altavoz.cortar(); }
void informe(uint8_t *p) { altavoz.informe(p); }
int activo() { return altavoz.activo; }
int arrancado() { return altavoz.arrancado; }
uint32_t huecos() { return altavoz.huecos; }
uint32_t perdidas() { return altavoz.perdidas; }
uint32_t malas() { return analizador.tiradas; }
size_t lleno() { return maximo; }
}
