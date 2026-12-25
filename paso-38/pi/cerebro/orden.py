"""Manda una orden al servicio:  python -m cerebro.orden '{"o":"parar"}'"""
import argparse
import os
import socket
import sys

from .__main__ import SOCKET


def main():
    p = argparse.ArgumentParser(prog="cerebro.orden")
    p.add_argument("orden", help="orden en JSON, sin id")
    p.add_argument("--socket",
                   default=os.environ.get("CEREBRO_SOCKET", SOCKET))
    a = p.parse_args()
    s = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
    s.bind("")                    # dirección automática para la respuesta
    s.settimeout(2)
    try:
        s.sendto(a.orden.encode(), a.socket)
        print(s.recv(2048).decode())
    except OSError as e:
        sys.exit(f"Sin respuesta del servicio: {e}")


if __name__ == "__main__":
    main()
