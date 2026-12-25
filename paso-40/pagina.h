// La página que sirve el robot (paso 28). Sin nada de fuera: ni
// bibliotecas ni imágenes, para que pese poco.
#pragma once
#include <Arduino.h>

const char PAGINA[] PROGMEM = R"HTML(<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,user-scalable=no">
<title>Robot</title>
<style>
body{margin:0;padding:12px;background:#111;color:#eee;font:16px sans-serif;text-align:center;user-select:none}
button,input{font:inherit;margin:3px;padding:10px 12px;border:0;border-radius:8px}
button{background:#333;color:#eee}
input{width:6em;text-align:center}
#mando{width:220px;height:220px;margin:10px auto;border-radius:50%;background:#222;position:relative;touch-action:none}
#bola{width:70px;height:70px;border-radius:50%;background:#7df0e3;position:absolute;left:75px;top:75px;pointer-events:none}
#parar{background:#b00020;width:90%;font-size:22px}
[hidden]{display:none}
</style>
</head>
<body>
<div id="entrada">
<p>Escribe el código de la pantalla del robot</p>
<input id="codigo" inputmode="numeric" maxlength="4">
<button id="entrar">Entrar</button>
</div>
<div id="panel" hidden>
<div id="mando"><div id="bola"></div></div>
<button id="parar">PARAR</button>
<div><button data-o="pasea">Pasear</button><button data-o="casa">A la base</button><button id="bateria">Batería</button><button data-o="solo">Decide solo</button></div>
<div><button data-o="gesto saludo">Saludo</button><button data-o="gesto si">Sí</button><button data-o="gesto no">No</button><button data-o="gesto baile">Baile</button><button data-o="gesto susto">Susto</button></div>
<div><button data-o="1">Normal</button><button data-o="2">Feliz</button><button data-o="3">Triste</button><button data-o="4">Enfadado</button><button data-o="5">Sorpresa</button><button data-o="6">Sueño</button></div>
<p id="carga"></p>
</div>
<p id="estado"></p>
<script>
const $ = id => document.getElementById(id);
let codigo = "", x = 0, y = 0, ocupado = false, ultima = null;

async function pedir(ruta) {
  const corte = new AbortController();
  const reloj = setTimeout(() => corte.abort(), 400);
  try {
    const r = await fetch(ruta, { cache: "no-store", signal: corte.signal });
    if (r.status === 403) throw new Error("Código incorrecto o demasiados intentos");
    if (!r.ok) throw new Error("El robot no acepta la orden");
    return await r.json();
  } finally {
    clearTimeout(reloj);
  }
}

function mostrar(d) {
  ultima = d;
  $("estado").textContent = d.e;
}

function fallo(e) {
  centrar();
  $("estado").textContent = e.name === "Error" ? e.message : "Sin conexión con el robot";
}

async function orden(o) {
  try {
    mostrar(await pedir("/cmd?c=" + codigo + "&o=" + encodeURIComponent(o)));
  } catch (e) {
    fallo(e);
  }
}

// Diez veces por segundo, aunque el mando esté quieto
async function latido() {
  if (!codigo || ocupado || document.hidden) return;
  ocupado = true;
  try {
    mostrar(await pedir("/o?c=" + codigo + "&x=" + x + "&y=" + y));
  } catch (e) {
    fallo(e);
  }
  ocupado = false;
}

function centrar() {
  x = y = 0;
  $("bola").style.left = $("bola").style.top = "75px";
}

function mover(ev) {
  const c = $("mando").getBoundingClientRect();
  let dx = (ev.clientX - c.left - 110) / 75;
  let dy = (ev.clientY - c.top - 110) / 75;
  const largo = Math.hypot(dx, dy);
  if (largo > 1) {
    dx /= largo;
    dy /= largo;
  }
  $("bola").style.left = 75 + dx * 75 + "px";
  $("bola").style.top = 75 + dy * 75 + "px";
  x = Math.round(dx * 100);
  y = Math.round(-dy * 100);
}

let dedo = null;
$("mando").onpointerdown = ev => {
  dedo = ev.pointerId;
  $("mando").setPointerCapture(dedo);
  mover(ev);
};
$("mando").onpointermove = ev => {
  if (ev.pointerId === dedo) mover(ev);
};
$("mando").onpointerup = $("mando").onpointercancel = () => {
  dedo = null;
  centrar();
};
document.addEventListener("visibilitychange", centrar);

$("entrar").onclick = async () => {
  const c = $("codigo").value.trim();
  try {
    mostrar(await pedir("/entra?c=" + encodeURIComponent(c)));
    codigo = c;
    $("entrada").hidden = true;
    $("panel").hidden = false;
  } catch (e) {
    fallo(e);
  }
};
$("parar").onclick = () => {
  centrar();
  orden("para");
};
$("bateria").onclick = () => {
  if (!ultima) return;
  $("carga").textContent = ultima.v > 0 ? ultima.v.toFixed(2) + " V, " + ultima.pc + " %" : "Sin lectura de batería";
};
for (const b of document.querySelectorAll("[data-o]")) b.onclick = () => orden(b.dataset.o);
setInterval(latido, 100);
</script>
</body>
</html>
)HTML";
