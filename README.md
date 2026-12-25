# De pantalla a robot con IA

Código de la serie en vídeo que convierte una pantalla en un robot con inteligencia artificial en 40 pasos. Cada carpeta contiene el programa completo de un paso.

**Diseño no probado físicamente.** Los programas de la placa compilan, pero no se han cargado en una placa real.

## Pasos

| Paso | Qué hace | Piezas nuevas |
|---|---|---|
| 1 | [La pantalla se enciende](paso-01/paso-01.ino) | Placa, pantalla, protoboard, 8 cables, USB y cargador |
| 2 | [Tiene ojos](paso-02/paso-02.ino) | — |
| 3 | [Parpadea y mira a los lados](paso-03/paso-03.ino) | — |
| 4 | [Muestra emociones](paso-04/paso-04.ino) | — |
| 5 | [Responde a un botón](paso-05/paso-05.ino) | Pulsador |
| 6 | [Siente caricias](paso-06/paso-06.ino) | Sensor táctil TTP223 |
| 7 | [Se duerme a oscuras](paso-07/paso-07.ino) | Sensor de luz BH1750 |
| 8 | [Hace sonidos](paso-08/paso-08.ino) | Amplificador MAX98357A y altavoz de 4 Ω y 3 W |
| 9 | [Da la hora](paso-09/paso-09.ino) | — |
| 10 | [Mide la temperatura y la humedad](paso-10/paso-10.ino) | Sensor BME280 |
| 11 | [Detecta si estás](paso-11/paso-11.ino) | Radar HLK-LD2410C |
| 12 | [Mide distancias](paso-12/paso-12.ino) | Sensor láser VL53L1X |
| 13 | [Nota si lo mueves](paso-13/paso-13.ino) | Sensor MPU-6050 |
| 14 | [Oye palmadas](paso-14/paso-14.ino) | Micrófono INMP441 |
| 15 | [Recuerda sus ajustes](paso-15/paso-15.ino) | — |
| 16 | [Estrena carcasa](paso-16/paso-16.ino) | Piezas impresas, insertos M3 y tornillos |
| 17 | [Funciona sin cable](paso-17/paso-17.ino) | Batería 2S con protección, cargador 2S, convertidor de 5 V y 5 A, fusibles e interruptor |
| 18 | [Pasa a placa soldada](paso-18/paso-18.ino) | Placa perforada, zócalos, conectores JST-XH y borneras |
| 19 | [Gira la cabeza](paso-19/paso-19.ino) | PCA9685, servo MG90S y condensador de 1000 µF |
| 20 | [Asiente](paso-20/paso-20.ino) | Segundo servo MG90S |
| 21 | [Sigue tu mano](paso-21/paso-21.ino) | Segundo VL53L1X |
| 22 | [Mueve los brazos](paso-22/paso-22.ino) | 2 servos MG90S y 2 brazos impresos |
| 23 | [Combina gestos](paso-23/paso-23.ino) | — |
| 24 | [Rueda](paso-24/paso-24.ino) | 2 motores Pololu 5139, TB6612FNG, 2 ruedas y 2 bolas locas |
| 25 | [Avanza recto](paso-25/paso-25.ino) | — |
| 26 | [Esquiva obstáculos](paso-26/paso-26.ino) | Tercer VL53L1X y expansor MCP23017 |
| 27 | [No se cae de la mesa](paso-27/paso-27.ino) | 3 módulos TCRT5000 |
| 28 | [Se maneja con el móvil](paso-28/paso-28.ino) | — |
| 29 | [Vuelve a cargar](paso-29/paso-29.ino) | 2 TSOP38238 y estación de carga con ESP32-C3 |
| 30 | [Responde a su palabra](paso-30/paso-30.ino) | — |
| 31 | [Estrena cerebro](paso-31/paso-31.ino) | Raspberry Pi 5 de 8 GB, ventilador, microSD y fuente |
| 32 | [Alimenta los dos cerebros](paso-32/paso-32.ino) | Batería 2S de 6000 mAh y segundo convertidor |
| 33 | [Ve](paso-33/paso-33.ino) | Camera Module 3 |
| 34 | [Reconoce lo que ve](paso-34/paso-34.ino) | Raspberry Pi AI HAT+ 2 |
| 35 | [Sigue a una persona](paso-35/paso-35.ino) | — |
| 36 | [Entiende español](paso-36/paso-36.ino) | — |
| 37 | [Habla](paso-37/paso-37.ino) | — |
| 38 | [Conversa sin internet](paso-38/paso-38.ino) | — |
| 39 | [Hace un mapa](paso-39/paso-39.ino) | RPLIDAR C1 |
| 40 | [Decide solo](paso-40/paso-40.ino) | — |

Los pasos 31 a 40 incluyen la carpeta `pi/`, con el programa de la Raspberry Pi. Esa parte se ha probado con simuladores en un ordenador, no en una Raspberry Pi real.

## Cómo usarlo

1. En Arduino, abre Preferencias y añade esta dirección de placas: `https://espressif.github.io/arduino-esp32/package_esp32_index.json`
2. En el gestor de placas, instala **esp32** y elige **ESP32S3 Dev Module**.
3. En el gestor de bibliotecas, instala las que use el paso.
4. Abre el archivo `.ino` del paso, enchufa la placa por el puerto marcado como UART y carga el programa.

Desde el paso 9, escribe tu wifi en `secretos.h` antes de cargar. **No subas ese archivo a internet con tu clave real.**

| Biblioteca | Versión con la que compila | Pasos |
|---|---|---|
| esp32 (placas) | 4.0.0 | Todos |
| Adafruit ILI9341 | 1.7.1 | Todos |
| Adafruit GFX Library | 2.0.1 | Todos |
| Adafruit BusIO | 1.17.4 | Todos |
| BH1750, de Christopher Laws | 1.3.0 | Desde el 7 |
| Adafruit BME280 Library | 2.3.0 | Desde el 10 |
| VL53L1X, de Pololu | 1.3.1 | Desde el 12 |
| Adafruit MPU6050 | 2.2.9 | Desde el 13 |
| Adafruit PWM Servo Driver Library | 3.0.3 | Desde el 19 |
| Adafruit MCP23017 Arduino Library | 2.3.2 | Desde el 26 |

`ESP_I2S`, `WiFi`, `Preferences`, `WebServer` y `ESPmDNS` ya vienen con las placas esp32.

## Carcasa

Las piezas para imprimir están en [`carcasa/stl`](carcasa/stl) y las medidas se cambian en [`carcasa/carcasa.py`](carcasa/carcasa.py). El encaje se ha comprobado por ordenador, sin imprimirlo. La pieza mayor mide 160 × 160 × 90 mm.

![Robot montado](carcasa/carcasa.png)

## Seguridad

- Compra la batería ya montada y con protección. No sueldes celdas.
- Cárgala con el robot apagado y vigilándola.
- Comprueba la polaridad y los 5 V con un multímetro antes de conectar la placa.
- Del paso 17 al 30, quita el puente del pin 5V antes de enchufar el USB del ordenador. Para volver a usar la batería, desenchufa primero el USB y pon después el puente.
- Haz las primeras pruebas de movimiento en el suelo y lejos de escaleras.

## Pines

| Pin | Conexión | Desde el paso |
|---|---|---|
| 9 | Pantalla, DC | 1 |
| 10 | Pantalla, CS | 1 |
| 11 | Pantalla, MOSI | 1 |
| 12 | Pantalla, SCK | 1 |
| RST | Pantalla, RESET | 1 |
| 14 | Pulsador, con la otra pata a masa | 5 |
| 48 | Sensor táctil, señal | 6 |
| 8 | Sensor de luz, SDA | 7 |
| 18 | Sensor de luz, SCL | 7 |
| 5 | Amplificador, BCLK | 8 |
| 6 | Amplificador, LRC | 8 |
| 7 | Amplificador, DIN | 8 |
| 5V | Fila de 5 V: amplificador y radar | 11 |
| 38 | Radar, OUT | 11 |
| 15 | Micrófono, SD (comparte los pines 5 y 6 con el amplificador) | 14 |
| 1 | Tensión de la batería, con divisor de 100 kΩ y 47 kΩ | 17 |
| 17 | XSHUT del sensor de distancia derecho | 21 |
| 21 y 47 | Motor izquierdo, AIN1 y AIN2 | 24 |
| 13 y 16 | Motor derecho, BIN1 y BIN2 | 24 |
| 41 y 42 | Encoder izquierdo | 24 |
| 39 y 40 | Encoder derecho | 24 |
| 4 y 2 | Receptores infrarrojos izquierdo y derecho | 29 |
| 19 y 20 | USB hacia la Raspberry Pi | 31 |

La pantalla y los sensores se alimentan a 3,3 V. El amplificador, al pin de 5 V de la placa. Conecta siempre con el USB desenchufado.
