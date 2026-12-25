#!/bin/sh
# Todas las pruebas, sin robot ni Raspberry Pi
set -e
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
python3 hacer_vectores.py
g++ -std=c++17 -Wall -Wextra -o /tmp/prueba_tramas prueba_tramas.cpp
/tmp/prueba_tramas vectores.txt
python3 prueba_tramas.py
python3 prueba_enlace.py
