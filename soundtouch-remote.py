#!/usr/bin/env python3
"""
SoundTouch web remote — zero dependencies (stdlib only).

Serves a small web remote at http://localhost:8095/ that talks to a Bose
SoundTouch speaker's local WebAPI on port 8090. Runs a tiny proxy so the
browser never hits the speaker directly (the speaker sends no CORS headers).

Usage:
    python3 soundtouch-remote.py                # uses SPEAKER below
    SPEAKER=192.168.66.146 python3 soundtouch-remote.py
"""
import os
import urllib.request
import urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SPEAKER = os.environ.get("SPEAKER", "192.168.66.146")
SPEAKER_PORT = 8090
LISTEN_PORT = int(os.environ.get("PORT", "8095"))


def speaker_request(method, path, body=None):
    url = f"http://{SPEAKER}:{SPEAKER_PORT}/{path.lstrip('/')}"
    req = urllib.request.Request(url, data=body, method=method)
    try:
        with urllib.request.urlopen(req, timeout=6) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except Exception as e:  # noqa: BLE001
        return 502, f"<error>{e}</error>".encode()


def key_press(name):
    """Most SoundTouch actions are a press then release of a named key."""
    body_press = f'<key state="press" sender="Gabbo">{name}</key>'.encode()
    body_release = f'<key state="release" sender="Gabbo">{name}</key>'.encode()
    speaker_request("POST", "key", body_press)
    return speaker_request("POST", "key", body_release)


HTML = """<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>SoundTouch Remote</title>
<style>
  :root{color-scheme:dark}
  *{box-sizing:border-box}
  body{margin:0;font-family:-apple-system,system-ui,sans-serif;background:#0b0d10;color:#e7ecf2;
       display:flex;justify-content:center;padding:20px}
  .wrap{width:100%;max-width:440px}
  h1{font-size:15px;letter-spacing:.5px;font-weight:600;color:#8aa0b6;text-transform:uppercase;margin:0 0 14px}
  .card{background:#151a20;border:1px solid #232b34;border-radius:16px;padding:18px;margin-bottom:14px}
  .np{display:flex;gap:14px;align-items:center;min-height:64px}
  .np img{width:64px;height:64px;border-radius:10px;object-fit:cover;background:#222;flex:none}
  .np .meta{min-width:0}
  .np .t{font-weight:600;font-size:16px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  .np .a{color:#8aa0b6;font-size:13px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  .src{font-size:11px;color:#5c7c97;text-transform:uppercase;letter-spacing:.5px}
  .row{display:flex;gap:10px}
  button{flex:1;background:#1d242c;color:#e7ecf2;border:1px solid #2c3742;border-radius:12px;
         padding:14px 0;font-size:18px;cursor:pointer;transition:.08s}
  button:hover{background:#27313b}
  button:active{transform:scale(.96)}
  .primary{background:#2b6cff;border-color:#2b6cff}
  .primary:hover{background:#3a78ff}
  .hint{font-size:13px;line-height:1.5;color:#9fb2c4}
  .hint b{color:#cdd9e5}
  .vol{display:flex;align-items:center;gap:12px}
  input[type=range]{flex:1;accent-color:#2b6cff}
  .vnum{width:34px;text-align:right;color:#8aa0b6;font-variant-numeric:tabular-nums}
  .dim{color:#5c7c97;font-size:12px;text-align:center;margin-top:8px}
</style></head><body><div class="wrap">
  <h1 id="title">SoundTouch</h1>

  <div class="card">
    <div class="np">
      <img id="art" alt="" style="display:none">
      <div class="meta">
        <div class="src" id="src">—</div>
        <div class="t" id="track">Standby</div>
        <div class="a" id="artist"></div>
      </div>
    </div>
  </div>

  <div class="card">
    <div class="row" style="margin-bottom:10px">
      <button onclick="press('PREV_TRACK')">⏮</button>
      <button class="primary" onclick="press('PLAY_PAUSE')">⏯</button>
      <button onclick="press('NEXT_TRACK')">⏭</button>
    </div>
    <div class="vol">
      <button style="flex:none;width:54px" onclick="press('MUTE')">🔇</button>
      <input id="vol" type="range" min="0" max="100" value="0"
             oninput="vnum.textContent=this.value" onchange="setVol(this.value)">
      <span class="vnum" id="vnum">0</span>
    </div>
    <div class="row" style="margin-top:10px">
      <button onclick="press('POWER')">⏻ Power</button>
      <button onclick="press('AUX_INPUT')">AUX</button>
    </div>
  </div>

  <div class="card hint">
    📻 <b>Web radio:</b> Bose shut down SoundTouch's TuneIn cloud, so on-device presets
    no longer play. Play radio in any app on your phone/Mac (TuneIn, a browser,
    radio.garden…) and <b>AirPlay it to this speaker</b>. Music → Spotify Connect.
  </div>
  <div class="dim" id="status"></div>
</div>
<script>
const $ = id => document.getElementById(id);
async function api(path){ const r = await fetch('/st/'+path); return r.ok ? r.text() : ''; }
async function press(k){ await fetch('/press/'+k,{method:'POST'}); setTimeout(refresh, 350); }
async function setVol(v){ await fetch('/volume/'+v,{method:'POST'}); }

function px(xml){ return new DOMParser().parseFromString(xml,'text/xml'); }
function txt(doc,tag){ const e=doc.getElementsByTagName(tag)[0]; return e?e.textContent:''; }

async function loadName(){
  const doc = px(await api('info'));
  const n = txt(doc,'name'); if(n){ $('title').textContent=n; document.title=n; }
}
async function refresh(){
  const npx = await api('now_playing');
  if(npx){
    const doc = px(npx);
    const np  = doc.getElementsByTagName('nowPlaying')[0];
    const src = np ? np.getAttribute('source') : '';
    $('src').textContent = src || '—';
    const track = txt(doc,'track') || txt(doc,'stationName') || txt(doc,'itemName') || (src==='STANDBY'?'Standby':'—');
    const artist= txt(doc,'artist') || txt(doc,'stationLocation') || '';
    $('track').textContent = track;
    $('artist').textContent= artist;
    const art = txt(doc,'art');
    if(art && art.startsWith('http')){ $('art').src=art; $('art').style.display='block'; }
    else { $('art').style.display='none'; }
  }
  const vx = await api('volume');
  if(vx){ const v = txt(px(vx),'actualvolume'); if(v!==''){ $('vol').value=v; $('vnum').textContent=v; } }
  $('status').textContent = 'connected · '+new Date().toLocaleTimeString();
}
loadName(); refresh();
setInterval(refresh, 3000);
</script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):  # quiet
        pass

    def _send(self, status, body, ctype="text/html; charset=utf-8"):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/" or self.path == "/index.html":
            return self._send(200, HTML.encode())
        if self.path.startswith("/st/"):
            status, body = speaker_request("GET", self.path[4:])
            return self._send(status, body, "application/xml")
        self._send(404, b"not found")

    def do_POST(self):
        if self.path.startswith("/press/"):
            status, body = key_press(self.path[len("/press/"):])
            return self._send(status, body, "application/xml")
        if self.path.startswith("/volume/"):
            vol = self.path[len("/volume/"):]
            status, body = speaker_request("POST", "volume", f"<volume>{vol}</volume>".encode())
            return self._send(status, body, "application/xml")
        self._send(404, b"not found")


if __name__ == "__main__":
    print(f"SoundTouch remote → speaker {SPEAKER}:{SPEAKER_PORT}")
    print(f"Open  http://localhost:{LISTEN_PORT}/  (Ctrl-C to stop)")
    ThreadingHTTPServer(("127.0.0.1", LISTEN_PORT), Handler).serve_forever()
