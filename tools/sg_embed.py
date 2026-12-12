"""12/12 : lance le service Save Garage (repo/vendor/save-garage, non modifie) pour l'onglet « Save Garage » de l'app.

Trois ajouts, faits ici sans toucher a ses fichiers :
  - sa page peut s'afficher dans la notre (frame-ancestors limite a ce PC) ;
  - ses images, cartes et langues laissees sur GitHub (ui-remote.json) sont telechargees a la premiere demande dans
    <cache>, seulement si leur empreinte SHA-256 est celle de la version officielle ;
  - les commandes PS5 et mise a jour, en double avec notre app, sont masquees.
Lance par engine/sgbridge.py, qui regle SAVEGARAGE_PORT et LOCALAPPDATA. Usage : python tools/sg_embed.py <cache>
"""
import hashlib, json, os, sys, tempfile, threading, urllib.request
from pathlib import Path
from urllib.parse import unquote, urlsplit

SG = Path(__file__).resolve().parents[1] / 'repo' / 'vendor' / 'save-garage'
CACHE = Path(sys.argv[1]).resolve()
sys.argv = [str(SG / 'engine' / 'main.py')]
sys.path = [str(SG / 'engine'), str(SG / 'engine' / 'workers'), str(SG / 'vendor')] + [p for p in sys.path if Path(p or '.').resolve() != Path(__file__).resolve().parent]
import app, models3d  # noqa: E402  (ceux de Save Garage)

R = json.loads((SG / 'ui-remote.json').read_text('utf-8'))
LOCKS, GUARD = {}, threading.Lock()

_csp = models3d.page_csp
models3d.page_csp = lambda *a, **k: _csp(*a, **k).replace("frame-ancestors 'none'", 'frame-ancestors http://127.0.0.1:* http://localhost:*')


def remote(rel):
    """Octets d'un fichier d'interface laisse sur GitHub, ou None."""
    want = R['files'].get(rel)
    if not want:
        return None
    f = CACHE / want[:2] / want
    with GUARD:
        lock = LOCKS.setdefault(want, threading.Lock())
    with lock:
        if f.is_file():
            data = f.read_bytes()
            if hashlib.sha256(data).hexdigest() == want:
                return data
        try:
            with urllib.request.urlopen(urllib.request.Request(R['base'] + rel, headers={'User-Agent': 'gta6-save-editor'}), timeout=30) as r:
                data = r.read(16 << 20)
        except (OSError, ValueError):
            return None
        if hashlib.sha256(data).hexdigest() != want:
            return None
        f.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=str(f.parent))
        with os.fdopen(fd, 'wb') as h:
            h.write(data)
        os.replace(tmp, f)
        return data


# dans notre onglet, l'import, l'envoi a la PS5 et la version se gerent dans notre app : ces commandes sont masquees (les
# credits, l'aide et le soutien a Save Garage restent visibles)
HIDE = (b'<style>#route,#update-pill,#update,#quit,[data-act="local-return"],[data-act="local-close"],[data-act="update-check"]'
        b'{display:none!important}</style></head>')
_send = app.H._send


def send(self, code, obj=None, raw=None, ctype='application/json; charset=utf-8', headers=None):
    if raw is not None and ctype.startswith('text/html'):
        raw = raw.replace(b'</head>', HIDE, 1)
    return _send(self, code, obj, raw, ctype, headers)


app.H._send = send
_get = app.H.do_GET


def do_GET(self):
    rel = unquote(urlsplit(self.path).path).lstrip('/')
    if rel in R['files'] and self._local_only():
        data = remote(rel)
        if data is not None:
            ctype = app.STATIC_TYPES.get(Path(rel).suffix.lower()) or app.mimetypes.guess_type(rel)[0] or 'application/octet-stream'
            return self._send(200, raw=data, ctype=ctype, headers={'X-Content-Type-Options': 'nosniff'})
    return _get(self)


app.H.do_GET = do_GET
app.mimetypes.add_type('text/javascript', '.js')
if __name__ == '__main__':
    app.main()
