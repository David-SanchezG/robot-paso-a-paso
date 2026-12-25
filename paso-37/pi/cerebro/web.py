"""La página de la cámara: http://IP_DE_LA_PI:8080

Solo desde tu red, con el mismo código de 4 cifras que enseña el robot.
Va sin cifrar. No guarda ninguna imagen.
"""
import ipaddress
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

PUERTO_WEB = 8080
FALLOS_CODIGO = 5
BLOQUEO_S = 30

PAGINA = """<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Lo que ve el robot</title>
<style>
body{margin:0;padding:12px;background:#111;color:#eee;font:16px sans-serif;text-align:center}
button,input{font:inherit;margin:3px;padding:10px 12px;border:0;border-radius:8px}
button{background:#333;color:#eee}input{width:6em;text-align:center}
img{width:100%;max-width:640px}[hidden]{display:none}
</style></head><body>
<div id="entrada"><p>Escribe el código de la pantalla del robot</p>
<input id="codigo" inputmode="numeric" maxlength="4"><button id="entrar">Entrar</button></div>
<div id="panel" hidden>
<p><button id="si">Encender cámara</button><button id="no">Apagar cámara</button></p>
<img id="video" alt="" hidden><p id="estado"></p></div>
<p id="aviso"></p>
<script>
const $ = id => document.getElementById(id);
let codigo = "", viendo = false;
async function pedir(ruta) {
  const r = await fetch(ruta, {cache: "no-store"});
  if (!r.ok) throw new Error(await r.text());
  return r.json();
}
async function mirar() {
  try {
    const d = await pedir("/estado?c=" + codigo);
    $("estado").textContent = d.encendida ?
      "Encendida, " + d.fps + " imágenes por segundo" : "Apagada";
    if (d.encendida !== viendo) {
      viendo = d.encendida;
      $("video").hidden = !viendo;
      if (viendo) $("video").src = "/video?c=" + codigo + "&t=" + Date.now();
      else $("video").removeAttribute("src");
    }
    $("aviso").textContent = "";
  } catch (e) { $("aviso").textContent = e.message; }
}
$("entrar").onclick = async () => {
  codigo = encodeURIComponent($("codigo").value.trim());
  try {
    await pedir("/estado?c=" + codigo);
    $("entrada").hidden = true; $("panel").hidden = false;
    $("aviso").textContent = "";
    setInterval(mirar, 1000); mirar();
  } catch (e) { $("aviso").textContent = e.message; }
};
$("si").onclick = () => pedir("/cam?c=" + codigo + "&v=1").then(mirar);
$("no").onclick = () => pedir("/cam?c=" + codigo + "&v=0").then(mirar);
</script></body></html>
"""


def de_la_red(ip):
    """Direcciones de casa: nada que venga de internet."""
    return ipaddress.ip_address(ip.split("%")[0]).is_private


class Puerta:
    """El código de 4 cifras. Cinco fallos: medio minuto cerrada."""

    def __init__(self):
        self.fallos = 0
        self.desde = 0.0
        self.candado = threading.Lock()

    def probar(self, dado, bueno):
        """Devuelve None si pasa, o por qué no."""
        with self.candado:
            if bueno is None:
                return "Aún no sé el código: ¿está conectado el robot?"
            if self.fallos >= FALLOS_CODIGO:
                if time.monotonic() - self.desde < BLOQUEO_S:
                    return "Espera medio minuto"
                self.fallos = 0
            if dado != str(bueno):
                self.fallos += 1
                self.desde = time.monotonic()
                return "Código incorrecto"
            self.fallos = 0
            return None


def servir(cerebro, puerto):
    puerta = Puerta()

    class Peticion(BaseHTTPRequestHandler):
        timeout = 10

        def log_message(self, *args):      # el código no va al registro
            pass

        def responder(self, tipo, cuerpo, codigo=200):
            self.send_response(codigo)
            self.send_header("Content-Type", tipo)
            self.send_header("Content-Length", str(len(cuerpo)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(cuerpo)

        def negar(self, motivo):
            self.responder("text/plain; charset=utf-8", motivo.encode(), 403)

        def do_GET(self):
            url = urlsplit(self.path)
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            if not de_la_red(self.client_address[0]):
                return self.negar("Solo desde tu red")
            if url.path == "/":
                return self.responder("text/html; charset=utf-8",
                                      PAGINA.encode())
            bueno = (cerebro.telemetria or {}).get("codigo")
            motivo = puerta.probar(q.get("c"), bueno)
            if motivo:
                return self.negar(motivo)
            if url.path == "/video":
                return self.video()
            if url.path == "/cam" and q.get("v") in ("0", "1"):
                cerebro.vista.pedir(q["v"] == "1")
            elif url.path != "/estado":
                return self.responder("text/plain", b"No existe", 404)
            estado = {"encendida": cerebro.vista.encendida,
                      "fps": round(cerebro.buzon.por_segundo())}
            self.responder("application/json", json.dumps(estado).encode())

        def video(self):
            """MJPEG: una foto detrás de otra mientras siga encendida."""
            self.send_response(200)
            self.send_header("Content-Type",
                             "multipart/x-mixed-replace; boundary=foto")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            visto = 0
            try:
                while cerebro.vista.encendida and cerebro.vista.pedida:
                    numero, foto = cerebro.buzon.esperar(visto)
                    if foto is None or numero == visto:
                        continue
                    visto = numero
                    self.wfile.write(
                        b"--foto\r\nContent-Type: image/jpeg\r\n"
                        + f"Content-Length: {len(foto)}\r\n\r\n".encode()
                        + foto + b"\r\n")
            except OSError:
                pass                       # han cerrado la página

    servidor = ThreadingHTTPServer(("0.0.0.0", puerto), Peticion)
    servidor.daemon_threads = True
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    print(f"Página de la cámara en el puerto {servidor.server_address[1]}")
    return servidor
