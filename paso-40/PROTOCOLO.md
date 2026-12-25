# Protocolo entre el ESP32 y la Raspberry Pi (paso 40)

Va por el segundo puerto USB de la ESP32 (USB nativo, pines 19 y 20), que en la Pi aparece como un puerto serie. El monitor de depuración sigue en el puerto UART.

## Trama

| Campo | Bytes | Contenido |
|---|---|---|
| Cabecera | 2 | `0xA5 0x5A` |
| Tipo | 1 | Una letra |
| Longitud | 2 | De los datos, little endian, 1024 como mucho |
| Datos | 0 a 1024 | Según el tipo |
| CRC | 2 | CRC-16/CCITT-FALSE de tipo, longitud y datos, little endian |

CRC: polinomio `0x1021`, valor inicial `0xFFFF`, sin invertir. El de `123456789` es `0x29B1`.

**Errores:** si la cabecera, la longitud o el CRC no valen, se descarta **un byte** y se vuelve a buscar. Una trama a medias que no avanza en 100 ms se abandona igual.

## Tipos

| Tipo | Sentido | Datos |
|---|---|---|
| `T` | ESP32 a Pi | Telemetría JSON, 10 veces por segundo |
| `C` | Pi a ESP32 | Orden JSON |
| `R` | ESP32 a Pi | Respuesta JSON: `{"id":1,"ok":false,"msg":"..."}` |
| `L` | Pi a ESP32 | Latido, cada 200 ms: `{"apagando":false,"camara":false,"oye":true,"thr":0}` (`thr` es `vcgencmd get_throttled`; falta si no se puede leer) |
| `A` | ESP32 a Pi | Audio del micrófono, PCM 16 bits, 16 kHz, mono, little endian, en tramas de 960 bytes (30 ms). Solo con la escucha activada (ver "Escucha") |
| `S` | Pi a ESP32 | Voz para el altavoz: `turno` (1 byte), `banderas` (1 última, 2 primera) y PCM como el de `A`, 320 muestras (20 ms) como mucho |

## Telemetría

```json
{"bat":7.52,"pc":62,"dist":{"izq":2000,"der":430,"bajo":2000},
 "suelo":{"ok":true,"falta":0},"base":false,"mov":"quieto",
 "estado":"Listo","enc":[0,0],"rumbo":0.0,"info":0,"apagar":false,
 "codigo":4821,"camara":false,"cabeza":0.0,"sigue":false,
 "nombre":"Robot","escucha":true,"despierto":false,"hora":"12:45",
 "temp":21.6,"vol":5}
```

- `bat` en voltios (0: sin lectura), `pc` en tanto por ciento, distancias en milímetros.
- `suelo.falta`: un bit por sensor que no ve suelo (1 izquierdo, 2 centro, 4 derecho).
- `mov`: `quieto` o `marcha`. `enc`: cuentas de los dos motores. `rumbo`: grados, positivo a la derecha.
- `info`: cambia cada vez que se mantiene el botón. La Pi contesta con su temperatura.
- `apagar`: la ESP32 pide a la Pi que se apague (botón 5 s o batería a 6,6 V).
- `estado` avisa de la subtensión de la Pi y de cómo va el apagado.

- `codigo`: las 4 cifras que enseña el robot; la página de la cámara usa las mismas.
- `camara`: la ESP32 confirma que está enseñando el punto rojo.
- `cabeza`: giro actual en grados, positivo a la izquierda del robot.
- `sigue`: está en modo seguimiento. Si pasa a `false`, la Pi deja de pedir.
- `nombre` y `vol`: los ajustes del paso 15. `temp`: °C del BME280, o `null`.
- `hora`: la de la placa si la ha cogido de internet; si no, `""`.
- `escucha`: el usuario ha activado el micrófono hacia la Pi.
- `despierto`: acaba de oír "Hi ESP"; la siguiente frase no necesita el nombre.

## Habla

| Tipo | Sentido | Datos |
|---|---|---|
| `P` | ESP32 a Pi | 6 bytes: `turno`, estado (0 hablando, 1 terminado, 2 cortado) y muestras usadas (uint32 little endian). Cada 40 ms mientras habla |

- La Pi no tiene nunca más de 4800 muestras (300 ms) mandadas y sin usar.
- La ESP32 guarda hasta 500 ms y empieza a sonar con 150 ms (o la frase entera).
- Caricia o botón cortan: avisa con estado 2 y descarta lo que quede de ese turno.
- Sin tramas durante 1 s a media frase, la da por acabada; la Pi, sin `P` durante 2 s, abandona.
- Mientras habla no manda audio `A` ni oye "Hi ESP".

## Escucha

La placa manda `A` solo si se cumple todo: escucha activada (`escucha si` en el monitor, u orden `escucha`; se recuerda y viene apagada de fábrica), latido reciente con `oye: true` y el altavoz callado (más 150 ms). Mientras sale audio, la pantalla dibuja un micrófono. La Pi no guarda el audio en disco.

## Cámara y punto rojo

1. La Pi late con `camara: true`.
2. La ESP32 pinta el punto y responde con `camara: true` en la telemetría. Solo entonces la Pi enciende la cámara.
3. Para apagarla, primero se para la cámara y después se late `camara: false`.
4. Sin confirmación durante 2 s, la Pi la apaga. Si la Pi enmudece, el punto se queda.

La orden `{"o":"camara","v":true}` es local: la atiende la Pi y no llega a la ESP32.

## Órdenes (lista cerrada)

Todas llevan `"id"` (número) y `"o"`.

| `o` | Campos | Límites |
|---|---|---|
| `cara` | `v`: normal, feliz, triste, enfadado, sorpresa, sueño | |
| `gesto` | `v`: saludo, si, no, baile, susto | |
| `cabeza` | `giro`, `inclina` (uno o los dos) | -60 a 60 y -20 a 20 grados |
| `brazos` | `izq`, `der` | 0 a 120 grados |
| `marcha` | `v`, `w` | `v` 0 a 150 mm/s (sin marcha atrás); `w` -70 a 70 grados/s |
| `girar` | `grados` | -360 a 360, positivo a la derecha |
| `avanzar` | `cm` | más de 0 y hasta 100 |
| `parar` | | |
| `casa` | | |
| `volumen` | `n` | 0 a 10 |
| `escucha` | `v`: true o false | Activa el micrófono hacia la Pi |
| `dormir` | | Para y cierra los ojos; una caricia u otra orden lo despierta |
| `texto` | `s` | 20 caracteres sin tildes |

Una orden fuera de la lista o de los límites no se cumple y la respuesta dice por qué.

## Seguir a una persona

- `{"o":"seguir","v":true}` entra en el modo y `false` sale. Entre programas locales y la Pi es la misma orden.
- Cada marcha del seguimiento lleva `"sigue": true`. Si el modo ya no está activo, se rechaza.
- En el modo solo se aceptan `parar`, `seguir`, `cabeza`, `cara`, `texto`, `volumen`, `escucha` y esas marchas; `cabeza` va directa al servo.
- La ESP32 sale sola con caricia, botón, móvil, voz, monitor, 5 minutos, borde, base, batería baja o sin latido.
- Con algún sensor de distancia a menos de 60 cm no avanza; sin marcha nueva en 500 ms, se para.

## Seguridad

- **La ESP32 decide siempre.** Suelo, obstáculos, base y batería mandan sobre cualquier orden.
- Lo que la Pi ha puesto en marcha **se para si pasan 500 ms sin latido ni orden**.
- `marcha` se mantiene mientras lleguen latidos; `v` y `w` a cero la paran.

## Apagado limpio

Al apagarse, la Pi puede dejar sin corriente a la ESP32, así que el aviso va antes.

1. La telemetría lleva `apagar: true` y la pantalla enseña ya una cuenta atrás de 20 s: "Apaga al llegar a 0". Las ruedas y los servos quedan parados y las órdenes se rechazan.
2. La Pi late con `apagando: true` y ejecuta `systemctl poweroff`.
3. Al llegar a 0, si la Pi confirmó y lleva 3 s sin latir: "Ya puedes apagar el interruptor".
4. Si la Pi calla sin haber confirmado, la pantalla pide mirar su luz. Si a cero sigue latiendo, pide no cortar.

## Conducir con el mapa (paso 39)

- El radar láser va por USB directo a la Pi; no pasa por este protocolo.
- La telemetría añade `odo` (milímetros de la rueda izquierda y derecha desde que arrancó la placa, con signo) y `guia` (está conduciendo con el mapa).
- `{"o":"explorar","v":true}` entra en el modo y `false` sale. Cada marcha lleva `"explora": true`; fuera del modo se rechaza.
- En el modo solo se aceptan esas marchas, `parar`, `explorar`, `seguir`, `cabeza`, `cara`, `texto`, `volumen` y `escucha`.
- La ESP32 sale sola con caricia, botón, móvil, voz, monitor, 10 minutos, borde, base, batería baja o sin latido; sin marcha nueva en 500 ms, se para. El suelo y el sensor bajo mandan igual que siempre.

## Decide solo (paso 40)

- El interruptor vive en la ESP32: apagado al encender. Se activa con la página del robot, la de la Pi (orden `{"o":"solo","v":true}`) o `solo si` en el monitor. El planificador nunca manda esa orden.
- Se apaga con el botón, una caricia de 2 s, el móvil (parar, casa, pasear, mando o "Decide solo"), `para` o `solo no` en el monitor, o al apagar.
- Lo que el planificador mueve lleva `"auto": true`; con el modo apagado, la placa lo rechaza.
- La telemetría añade `solo`, `alguien` (radar de presencia), `lux` (-1 sin lectura), `caricias` y `cogido` (contadores).
