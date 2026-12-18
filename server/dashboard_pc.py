#!/usr/bin/env python3
"""
TerraAvo Scout - panel en el portatil (solo biblioteca estandar de Python).

  python dashboard_pc.py            # abre el panel en http://localhost:5000
  python dashboard_pc.py --port 8000

La Pi manda cada lectura por POST a http://IP_DEL_PORTATIL:5000/api/lectura
(ver terraavo_pi.py --server). Los datos y las fotos se guardan en ./datos_dashboard/

Si una lectura llega dos veces con el mismo id_lectura (por ejemplo, la Pi la
reenvia tras un corte de red porque no le llego la respuesta), solo se guarda
la primera: asi no hay duplicados.
"""
import argparse
import base64
import json
import math
import os
import re
import socket
import threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "datos_dashboard")
PHOTOS = os.path.join(DATA, "fotos")
DB = os.path.join(DATA, "lecturas.json")
MAX_BODY = 12 * 1024 * 1024

lock = threading.Lock()
lecturas = []


def clean(v):
    """JSON valido: NaN/inf -> None."""
    if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
        return None
    return v


def load():
    global lecturas
    os.makedirs(PHOTOS, exist_ok=True)
    if os.path.exists(DB):
        try:
            with open(DB, encoding="utf-8") as f:
                lecturas = json.load(f)
        except Exception:
            lecturas = []


def save():
    with open(DB, "w", encoding="utf-8") as f:
        json.dump(lecturas, f, ensure_ascii=False, allow_nan=False)


def add_reading(d):
    """Guarda una lectura. Devuelve (lectura, nueva); nueva es False si ya estaba."""
    d = {k: clean(v) for k, v in d.items()}
    b64 = d.pop("foto_b64", None)
    with lock:
        ext_id = d.get("id_lectura")
        if ext_id:
            for x in lecturas:
                if x.get("id_lectura") == ext_id:
                    return x, False
        rid =(lecturas[-1]["id"] + 1) if lecturas else 1
        d["id"] = rid
        d["recibido"] = datetime.now().isoformat(timespec="seconds")
        d["foto_url"] = None
        if b64:
            name = f"{rid:04d}_estacion{d.get('estacion', 'x')}.jpg"
            with open(os.path.join(PHOTOS, name), "wb") as f:
                f.write(base64.b64decode(b64))
            d["foto_url"] = "/fotos/" + name
        d.pop("foto", None)   # ruta local de la Pi: no sirve aqui
        lecturas.append(d)
        save()
    return d, True


def local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "IP_DEL_PORTATIL"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in ("/", "/index.html"):
            self._send(200, PAGE, "text/html; charset=utf-8")
        elif path == "/api/lecturas":
            with lock:
                self._send(200, json.dumps(lecturas, ensure_ascii=False, allow_nan=False))
        elif re.fullmatch(r"/fotos/[\w.\-]+\.jpg", path):
            fp = os.path.join(PHOTOS, os.path.basename(path))
            if os.path.exists(fp):
                with open(fp, "rb") as f:
                    self._send(200, f.read(), "image/jpeg")
            else:
                self._send(404, "{}")
        else:
            self._send(404, "{}")

    def do_POST(self):
        path = self.path.split("?")[0]
        n = int(self.headers.get("Content-Length") or 0)
        if n > MAX_BODY:
            return self._send(413, '{"ok":false}')
        raw = self.rfile.read(n)
        if path == "/api/lectura":
            try:
                d = json.loads(raw.decode("utf-8"))
                if not isinstance(d, dict):
                    raise ValueError("no es un objeto")
                r, nueva = add_reading(d)
                if nueva:
                    print(f"[{r['recibido']}] estacion {r.get('estacion')}: {r.get('estado')} ({r.get('motivo')})")
                    self._send(200, '{"ok":true}')
                else:
                    print(f"lectura {r.get('id_lectura')} repetida: ya estaba guardada, se ignora")
                    self._send(200, '{"ok":true,"duplicada":true}')
            except Exception as e:
                print("lectura invalida:", e)
                self._send(400, '{"ok":false}')
        elif path == "/api/borrar":
            with lock:
                lecturas.clear()
                save()
                for f in os.listdir(PHOTOS):
                    if f.endswith(".jpg"):
                        os.remove(os.path.join(PHOTOS, f))
            self._send(200, '{"ok":true}')
        else:
            self._send(404, "{}")


PAGE = r"""<!doctype html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>TerraAvo Scout - Panel</title>
<style>
:root{--bg:#f6f7f4;--card:#fff;--ink:#1d2a1f;--ink2:#4b5a4d;--mut:#7a877c;--line:#dfe4dc;
--ok:#1f7a3d;--okbg:#e3f3e8;--warn:#a8480c;--warnbg:#fdebdc;--acc:#2f6b3a}
@media (prefers-color-scheme:dark){:root{--bg:#121813;--card:#1b231d;--ink:#e8eee9;--ink2:#b3c0b5;--mut:#8a978c;--line:#2c382e;
--ok:#6fd58f;--okbg:#1c3324;--warn:#f2a066;--warnbg:#3a2616;--acc:#7fc48e}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.45 system-ui,Segoe UI,Roboto,sans-serif}
.wrap{max-width:1000px;margin:0 auto;padding:20px 16px 40px}
header{display:flex;flex-wrap:wrap;gap:8px 16px;align-items:center;justify-content:space-between;margin-bottom:16px}
h1{font-size:22px;margin:0}h1 small{display:block;font-size:13px;font-weight:400;color:var(--mut)}
.conn{font-size:13px;color:var(--ink2);display:flex;align-items:center;gap:8px}
.dot{width:9px;height:9px;border-radius:50%;background:var(--mut)}.dot.live{background:var(--ok)}
.stats{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin-bottom:18px}
.stat{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px 14px}
.stat b{display:block;font-size:26px}.stat span{font-size:12px;color:var(--mut)}
h2{font-size:15px;margin:22px 0 10px;color:var(--ink2)}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(290px,1fr));gap:12px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;overflow:hidden}
.card img,.noimg{display:block;width:100%;aspect-ratio:4/3;object-fit:cover;background:var(--line)}
.noimg{display:flex;align-items:center;justify-content:center;color:var(--mut);font-size:13px}
.body{padding:12px 14px}.top{display:flex;justify-content:space-between;align-items:center;gap:8px}
.top strong{font-size:16px}
.chip{font-size:13px;font-weight:600;padding:3px 10px;border-radius:99px;white-space:nowrap}
.chip.ok{background:var(--okbg);color:var(--ok)}.chip.warn{background:var(--warnbg);color:var(--warn)}
.why{font-size:13px;color:var(--ink2);margin:4px 0 8px}
.m{display:grid;grid-template-columns:repeat(4,1fr);gap:6px;font-size:12px;color:var(--mut)}
.m b{display:block;font-size:15px;color:var(--ink)}
.time{font-size:12px;color:var(--mut);margin-top:8px}
table{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--line);border-radius:10px;overflow:hidden;font-size:13px}
th,td{padding:8px 10px;text-align:left;border-bottom:1px solid var(--line)}th{color:var(--mut);font-weight:600;font-size:12px}
.scroll{overflow-x:auto}.empty{padding:30px;text-align:center;color:var(--mut);background:var(--card);border:1px dashed var(--line);border-radius:12px}
button{font:inherit;font-size:13px;padding:6px 12px;border-radius:8px;border:1px solid var(--line);background:var(--card);color:var(--ink2);cursor:pointer}
</style></head><body><div class="wrap">
<header><h1>TerraAvo Scout<small>Panel de inspeccion del prototipo</small></h1>
<div class="conn"><span class="dot" id="dot"></span><span id="conn">Esperando datos...</span>
<button onclick="clearAll()">Borrar datos</button></div></header>
<div class="stats"><div class="stat"><b id="sN">0</b><span>Lecturas</span></div>
<div class="stat"><b id="sOk">0</b><span>Normal</span></div>
<div class="stat"><b id="sWarn">0</b><span>Revisar</span></div></div>
<h2>Ultima lectura de cada estacion</h2><div id="cards"></div>
<h2>Historial</h2><div class="scroll" id="hist"></div>
</div><script>
const $=id=>document.getElementById(id);
const fmt=(v,d=1)=>v==null?'-':Number(v).toFixed(d);
const esc=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const hora=s=>s?new Date(s).toLocaleString('es-ES'):'';
function chip(e){return e==='Revisar'?'<span class="chip warn">&#9888; Revisar</span>':'<span class="chip ok">&#10003; Normal</span>'}
function render(L){
 $('sN').textContent=L.length;
 $('sOk').textContent=L.filter(x=>x.estado==='Normal').length;
 $('sWarn').textContent=L.filter(x=>x.estado==='Revisar').length;
 if(!L.length){$('cards').innerHTML='<div class="empty">Aun no ha llegado ninguna lectura. Lanza la mision desde la Pi.</div>';$('hist').innerHTML='';return}
 const last={};L.forEach(x=>last[x.estacion]=x);
 $('cards').innerHTML='<div class="cards">'+Object.keys(last).sort().map(k=>{const x=last[k];
  return `<div class="card">${x.foto_url?`<img src="${x.foto_url}" alt="Foto estacion ${esc(x.estacion)}">`:'<div class="noimg">Sin foto</div>'}
  <div class="body"><div class="top"><strong>Estacion ${esc(x.estacion)}</strong>${chip(x.estado)}</div>
  <div class="why">${esc(x.motivo)}</div>
  <div class="m"><div><b>${fmt(x.humedad_suelo_pct,0)}%</b>Suelo</div><div><b>${x.temp_c==null?'-':fmt(x.temp_c)+'&deg;'}</b>Temp.</div>
  <div><b>${x.hr_pct==null?'-':fmt(x.hr_pct,0)+'%'}</b>HR aire</div><div><b>${fmt(x.dpv_kpa,2)}</b>DPV kPa</div></div>
  <div class="time">${hora(x.fecha_hora||x.recibido)}${x.uid?' &middot; chip '+esc(x.uid):''}</div></div></div>`}).join('')+'</div>';
 $('hist').innerHTML='<table><thead><tr><th>Hora</th><th>Estacion</th><th>Estado</th><th>Suelo %</th><th>Temp</th><th>HR %</th><th>DPV</th><th>Motivo</th></tr></thead><tbody>'+
  L.slice().reverse().map(x=>`<tr><td>${hora(x.fecha_hora||x.recibido)}</td><td>${esc(x.estacion)}</td><td>${chip(x.estado)}</td><td>${fmt(x.humedad_suelo_pct,0)}</td><td>${fmt(x.temp_c)}</td><td>${fmt(x.hr_pct,0)}</td><td>${fmt(x.dpv_kpa,2)}</td><td>${esc(x.motivo)}</td></tr>`).join('')+'</tbody></table>';
}
let lastRecv=null;
async function tick(){
 try{const L=await (await fetch('/api/lecturas')).json();render(L);
  lastRecv=L.length?new Date(L[L.length-1].recibido):null;
 }catch(e){$('conn').textContent='Sin conexion con el servidor';$('dot').className='dot'}
 if(lastRecv){const s=Math.round((Date.now()-lastRecv)/1000);
  $('conn').textContent='Ultima lectura hace '+(s<90?s+' s':Math.round(s/60)+' min');$('dot').className='dot'+(s<120?' live':'')}
}
async function clearAll(){if(confirm('Borrar todas las lecturas y fotos del panel?')){await fetch('/api/borrar',{method:'POST'});tick()}}
tick();setInterval(tick,2000);
</script></body></html>"""

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=5000)
    a = ap.parse_args()
    load()
    srv = ThreadingHTTPServer(("0.0.0.0", a.port), Handler)
    print(f"Panel:  http://localhost:{a.port}")
    print(f"En la Pi:  python3 terraavo_pi.py --server http://{local_ip()}:{a.port}/api/lectura")
    print("Ctrl+C para parar.")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nCerrado.")
