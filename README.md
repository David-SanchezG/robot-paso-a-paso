# De pantalla a robot con IA

Código de la serie en vídeo que convierte una pantalla en un robot con inteligencia artificial en 40 pasos. Cada carpeta contiene el programa completo de un paso.

**Diseño no probado físicamente.** Todos los programas compilan, pero no se han cargado en una placa real.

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

El resto de pasos se añadirá a medida que se publiquen los vídeos.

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

`ESP_I2S`, `WiFi`, `Preferences`, `WebServer` y `ESPmDNS` ya vienen con las placas esp32.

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

La pantalla y los sensores se alimentan a 3,3 V. El amplificador, al pin de 5 V de la placa. Conecta siempre con el USB desenchufado.
