# Cerebro del robot (Raspberry Pi 5)

Probado solo con un simulador en un ordenador, **no en una Raspberry Pi real**.

Copia esta carpeta a `/home/robot/pi` (usuario `robot`) y, en la Pi:

```bash
cd /home/robot/pi
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
sudo cp cerebro.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now cerebro
journalctl -u cerebro -f
```

Mandar órdenes (ver `PROTOCOLO.md`):

```bash
.venv/bin/python -m cerebro.orden '{"o":"estado"}'
.venv/bin/python -m cerebro.orden '{"o":"avanzar","cm":100}'
sudo systemctl stop cerebro      # los motores deben pararse solos
```

Pruebas, sin robot (necesitan `g++` y `pyserial`): `sh pruebas/probar.sh`
