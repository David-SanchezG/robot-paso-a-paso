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
<p><a href="/mapa" style="color:#7df0e3">Ver el mapa</a> ·
<a href="/solo" style="color:#7df0e3">Decide solo</a></p>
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


PAGINA_MAPA = """<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>El mapa del robot</title>
<style>
body{margin:0;padding:12px;background:#111;color:#eee;font:16px sans-serif;text-align:center}
button,input{font:inherit;margin:3px;padding:10px 12px;border:0;border-radius:8px}
button{background:#333;color:#eee}input{width:6em;text-align:center}
canvas{width:100%;max-width:640px;image-rendering:pixelated;background:#222}
#parar{background:#b00020}[hidden]{display:none}
</style></head><body>
<div id="entrada"><p>Escribe el código de la pantalla del robot</p>
<input id="codigo" inputmode="numeric" maxlength="4"><button id="entrar">Entrar</button></div>
<div id="panel" hidden>
<p><button data-o="radar">Encender radar</button><button data-o="explorar">Explorar</button>
<button data-o="parar" id="parar">PARAR</button></p>
<p><button data-o="guardar">Guardar</button><button data-o="cargar">Cargar</button>
<button data-o="nuevo">Mapa nuevo</button></p>
<canvas id="mapa" width="240" height="240"></canvas><p id="estado"></p></div>
<p id="aviso"></p>
<script>
const $ = id => document.getElementById(id);
const N = 240, lienzo = $("mapa").getContext("2d");
let codigo = "";
async function pedir(ruta) {
  const r = await fetch(ruta, {cache: "no-store"});
  if (!r.ok) throw new Error(await r.text());
  return r;
}
async function mirar() {
  try {
    const d = await (await pedir("/mapa/estado?c=" + codigo)).json();
    const b = new Uint8Array(await (await pedir("/mapa/casillas?c=" + codigo)).arrayBuffer());
    const img = lienzo.createImageData(N, N);
    for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
      const v = [40, 200, 0][b[(N - 1 - y) * N + x]], i = 4 * (y * N + x);
      img.data.set([v, v, v, 255], i);
    }
    lienzo.putImageData(img, 0, 0);
    lienzo.fillStyle = "#f2b33d";
    for (const [x, y] of d.camino) lienzo.fillRect(x, N - 1 - y, 1, 1);
    const [x, y, a] = d.robot;
    lienzo.fillStyle = lienzo.strokeStyle = "#e4572e";
    lienzo.beginPath(); lienzo.arc(x, N - 1 - y, 2, 0, 7); lienzo.fill();
    lienzo.beginPath(); lienzo.moveTo(x, N - 1 - y);
    lienzo.lineTo(x + 6 * Math.cos(a), N - 1 - y - 6 * Math.sin(a)); lienzo.stroke();
    $("estado").textContent = d.mensaje;
    $("aviso").textContent = "";
  } catch (e) { $("aviso").textContent = e.message; }
  setTimeout(mirar, 700);
}
$("entrar").onclick = async () => {
  codigo = encodeURIComponent($("codigo").value.trim());
  try {
    await pedir("/mapa/estado?c=" + codigo);
    $("entrada").hidden = true; $("panel").hidden = false; mirar();
  } catch (e) { $("aviso").textContent = e.message; }
};
for (const b of document.querySelectorAll("button[data-o]"))
  b.onclick = () => pedir("/mapa/orden?c=" + codigo + "&o=" + b.dataset.o)
    .catch(e => $("aviso").textContent = e.message);
</script></body></html>
"""


PAGINA_SOLO = """<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Qué hace y por qué</title>
<style>
body{margin:0;padding:12px;background:#111;color:#eee;font:16px sans-serif;text-align:center}
button,input{font:inherit;margin:3px;padding:10px 12px;border:0;border-radius:8px}
button{background:#333;color:#eee}input{width:6em;text-align:center}
#no{background:#b00020}[hidden]{display:none}
td{padding:3px 6px;border-bottom:1px solid #333;text-align:left}table{margin:auto}
</style></head><body>
<div id="entrada"><p>Escribe el código de la pantalla del robot</p>
<input id="codigo" inputmode="numeric" maxlength="4"><button id="entrar">Entrar</button></div>
<div id="panel" hidden><p id="modo"></p>
<p><button id="si">Decide solo</button><button id="no">Apagar el modo</button></p>
<table id="registro"></table></div>
<p id="aviso"></p>
<script>
const $ = id => document.getElementById(id);
let codigo = "";
async function pedir(ruta) {
  const r = await fetch(ruta, {cache: "no-store"});
  if (!r.ok) throw new Error(await r.text());
  return r.json();
}
async function mirar() {
  try {
    const d = await pedir("/solo/estado?c=" + codigo);
    $("modo").textContent = d.activo ? "Decidiendo solo" : "Apagado";
    $("registro").replaceChildren(...d.registro.reverse().map(f => {
      const tr = document.createElement("tr");
      for (const t of [f.hora, f.accion, f.motivo, f.quien])
        tr.insertCell().textContent = t;
      return tr;
    }));
    $("aviso").textContent = "";
  } catch (e) { $("aviso").textContent = e.message; }
  setTimeout(mirar, 2000);
}
$("entrar").onclick = async () => {
  codigo = encodeURIComponent($("codigo").value.trim());
  try {
    await pedir("/solo/estado?c=" + codigo);
    $("entrada").hidden = true; $("panel").hidden = false; mirar();
  } catch (e) { $("aviso").textContent = e.message; }
};
for (const v of ["si", "no"])
  $(v).onclick = () => pedir("/solo/poner?c=" + codigo + "&v=" + v)
    .catch(e => $("aviso").textContent = e.message);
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
            if url.path == "/mapa":
                return self.responder("text/html; charset=utf-8",
                                      PAGINA_MAPA.encode())
            if url.path == "/solo":
                return self.responder("text/html; charset=utf-8",
                                      PAGINA_SOLO.encode())
            bueno = (cerebro.telemetria or {}).get("codigo")
            motivo = puerta.probar(q.get("c"), bueno)
            if motivo:
                return self.negar(motivo)
            if url.path.startswith("/mapa/"):
                return self.mapa(url.path, q)
            if url.path.startswith("/solo/"):
                return self.solo(url.path, q)
            if url.path == "/video":
                return self.video()
            if url.path == "/cam" and q.get("v") in ("0", "1"):
                cerebro.vista.pedir(q["v"] == "1")
            elif url.path != "/estado":
                return self.responder("text/plain", b"No existe", 404)
            estado = {"encendida": cerebro.vista.encendida,
                      "fps": round(cerebro.buzon.por_segundo())}
            self.responder("application/json", json.dumps(estado).encode())

        def solo(self, camino, q):
            a = cerebro.autonomo
            if camino == "/solo/poner" and q.get("v") in ("si", "no"):
                cerebro.pedidos.put({"o": "solo", "v": q["v"] == "si"})
            elif camino != "/solo/estado":
                return self.responder("text/plain", b"No existe", 404)
            self.responder("application/json", json.dumps(
                {"activo": a.activo, "registro": list(a.registro)}).encode())

        def mapa(self, camino, q):
            c = cerebro.cartografo
            if camino == "/mapa/casillas":
                return self.responder("application/octet-stream",
                                      c.mapa.dibujo())
            if camino == "/mapa/orden":
                c.pedir(q.get("o"))
            elif camino != "/mapa/estado":
                return self.responder("text/plain", b"No existe", 404)
            self.responder("application/json", json.dumps(c.estado()).encode())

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
