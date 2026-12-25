// El analizador de la ESP32 contra vectores.txt, en el ordenador
#include <cstdio>
#include <fstream>
#include <sstream>
#include <string>
#include <vector>
#include "../../tramas.h"

static std::string hexa(const uint8_t *d, size_t n) {
  std::string s;
  char x[3];
  for (size_t i = 0; i < n; i++) {
    snprintf(x, sizeof(x), "%02x", d[i]);
    s += x;
  }
  return s;
}

int main(int argc, char **argv) {
  int fallos = 0, total = 0;
  auto mal = [&](const std::string &que) {
    printf("  MAL %s\n", que.c_str());
    fallos++;
  };
  const uint8_t ref[] = "123456789";
  if (crc16(ref, 9) != 0x29B1) mal("crc de referencia");
  if (piCallada(1499, 1000) || !piCallada(1500, 1000)) mal("500 ms");
  if (piCallada(100, 0xFFFFFF00u)) mal("vuelta del contador");

  std::ifstream f(argc > 1 ? argv[1] : "vectores.txt");
  std::string linea;
  while (std::getline(f, linea)) {
    size_t a = linea.find(';'), b = linea.rfind(';');
    std::string nombre = linea.substr(0, a), salida, trozo;
    std::stringstream trozos(linea.substr(a + 1, b - a - 1));
    Analizador an;
    auto anotar = [&](uint8_t tipo, const uint8_t *d, size_t n) {
      if (!salida.empty()) salida += ",";
      salida += std::string(1, (char)tipo) + ":" + hexa(d, n);
      // Lo mismo, montado aquí, debe dar la misma trama
      uint8_t t[TRAMA_MAX + TRAMA_SOBRA];
      size_t m = montarTrama(tipo, d, n, t);
      Analizador otro;
      bool igual = false;
      otro.meter(t, m, [&](uint8_t tp, const uint8_t *dd, size_t nn) {
        igual = tp == tipo && nn == n && memcmp(dd, d, n) == 0;
      });
      if (!igual) mal(nombre + ": montar");
    };
    while (std::getline(trozos, trozo, '|')) {
      if (trozo == "!") {
        an.caducar(anotar);
        continue;
      }
      std::vector<uint8_t> d;
      for (size_t i = 0; i < trozo.size(); i += 2) {
        d.push_back(std::stoi(trozo.substr(i, 2), nullptr, 16));
      }
      an.meter(d.data(), d.size(), anotar);
    }
    total++;
    if (salida != linea.substr(b + 1)) mal(nombre);
  }
  printf("C++: %d vectores, %d fallos\n", total, fallos);
  return fallos || total == 0;
}
