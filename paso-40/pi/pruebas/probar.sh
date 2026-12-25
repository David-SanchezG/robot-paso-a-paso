#!/bin/sh
# Todas las pruebas, sin robot ni Raspberry Pi
set -e
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
python3 hacer_vectores.py
g++ -std=c++17 -Wall -Wextra -o /tmp/prueba_tramas prueba_tramas.cpp
/tmp/prueba_tramas vectores.txt
python3 prueba_tramas.py
g++ -std=c++17 -Wall -Wextra -o /tmp/prueba_apagado prueba_apagado.cpp
/tmp/prueba_apagado
python3 prueba_enlace.py
python3 prueba_camara.py
python3 prueba_ojos.py
g++ -std=c++17 -Wall -Wextra -o /tmp/prueba_seguir prueba_seguir.cpp
/tmp/prueba_seguir
python3 prueba_seguir.py
g++ -std=c++17 -Wall -Wextra -o /tmp/prueba_oir prueba_oir.cpp
/tmp/prueba_oir
python3 prueba_reglas.py
python3 prueba_oido_enlace.py
python3 prueba_voz.py
python3 prueba_charla.py
python3 prueba_radar.py
g++ -std=c++17 -Wall -Wextra -o /tmp/prueba_guia prueba_guia.cpp
/tmp/prueba_guia
python3 prueba_explorar.py
python3 simulacion_mapa.py
python3 prueba_solo.py
python3 simulacion_situar.py
python3 simulacion_dia.py
