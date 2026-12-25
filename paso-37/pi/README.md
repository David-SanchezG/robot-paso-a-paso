# Cerebro del robot (Raspberry Pi 5)

Probado solo con simuladores en un ordenador, **no en una Raspberry Pi real**.

Copia esta carpeta a `/home/robot/pi` (usuario `robot`) y, en la Pi:

```bash
cd /home/robot/pi
python3 -m venv --system-site-packages .venv   # para usar picamera2
.venv/bin/pip install -r requirements.txt
sudo cp cerebro.service /etc/systemd/system/
sudo visudo -c -f cerebro.sudoers          # debe decir que está bien
sudo install -m 440 cerebro.sudoers /etc/sudoers.d/cerebro
sudo systemctl daemon-reload
sudo systemctl enable --now cerebro
journalctl -u cerebro -f
```

Solo si la línea A da de verdad 5 A (ver la ficha del paso 32):
`usb_max_current_enable=1` en `/boot/firmware/config.txt`, y con
`sudo rpi-eeprom-config --edit`, `PSU_MAX_CURRENT=5000` y
`POWER_OFF_ON_HALT=1`.

Cámara (paso 33): compruébala con `rpicam-hello --list-cameras`. Se enciende
desde `http://IP_DE_LA_PI:8080` (la IP, con `hostname -I`) o con
`.venv/bin/python -m cerebro.orden '{"o":"camara","v":true}'`. No guarda imágenes.
Si ya tenías un `.venv` sin `--system-site-packages`, bórralo tú y créalo de nuevo.

Reconocimiento (paso 34, AI HAT+ 2), en Raspberry Pi OS Trixie de 64 bits:

```bash
sudo apt update && sudo apt full-upgrade
sudo rpi-eeprom-update -a
sudo reboot
sudo apt install dkms
sudo apt install hailo-h10-all      # hailo-all es del modelo anterior: no pueden convivir
sudo reboot
hailortcli fw-control identify      # debe decir HAILO10H
ls /usr/share/hailo-models          # tiene que haber un *yolov8*h10*.hef
```

Seguir a una persona (paso 35):

```bash
.venv/bin/python -m cerebro.orden '{"o":"seguir","v":true}'
.venv/bin/python -m cerebro.orden '{"o":"seguir","v":false}'
```

Para también con una caricia, el botón, el móvil, "Apagar cámara" o a los
5 minutos. Antes, mide `ALTO_A_3M` (`cerebro/seguir.py`).

Entender español (paso 36). El modelo se descarga **una vez**, con internet:

```bash
.venv/bin/pip install -r requirements.txt
.venv/bin/python -c "from faster_whisper.utils import download_model; download_model('small', output_dir='modelos/small')"
.venv/bin/python -m cerebro.orden '{"o":"escucha","v":true}'    # "false" para quitarla
```

Para usar otra carpeta, `CEREBRO_WHISPER`. Si con tu micrófono no detecta la
voz, o salta solo, cambia `CEREBRO_MINIMO_RMS` (25).

Hablar (paso 37). La voz se descarga **una vez**, con internet:

```bash
.venv/bin/pip install -r requirements.txt
mkdir -p voces && cd voces
../.venv/bin/python -m piper.download_voices es_ES-davefx-medium
cd .. && sudo systemctl restart cerebro
```

Piper (`piper-tts`, de OHF-Voice/piper1-gpl) es GPL-3.0. Para usar otra voz,
`CEREBRO_VOZ` con la ruta del `.onnx`.

Mandar órdenes (ver `PROTOCOLO.md`):

```bash
.venv/bin/python -m cerebro.orden '{"o":"estado"}'
.venv/bin/python -m cerebro.orden '{"o":"avanzar","cm":100}'
sudo systemctl stop cerebro      # los motores deben pararse solos
```

Pruebas, sin robot (necesitan `g++` y `pyserial`): `sh pruebas/probar.sh`
