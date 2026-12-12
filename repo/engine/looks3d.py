"""12/12 : vignettes et modeles 3D des vetements, lus chez Save Garage (https://savegarage.dev/assets3d/, acces public).
Rien n'est fourni avec l'app : chaque fichier est demande la premiere fois qu'on l'affiche, puis garde dans
<data>/sg3d (les fichiers publies ne changent pas de contenu). Seul le chemin du fichier (hash du vetement) part dans la
requete : ni save, ni compte, ni identifiant.

  thumbs()            -> {'lucia': [hash...], 'jason': [...]} des vignettes disponibles
  look(who, ids)      -> corps, coiffure de base et pieces 3D d'une tenue ; 'missing' = pieces sans modele
  fetch(chemin)       -> fichier local (webp, glb, json), telecharge au besoin
"""
import json, os, re, tempfile, threading, time, urllib.error, urllib.request
from pathlib import Path

BASE = 'https://savegarage.dev/assets3d/'
PATH = re.compile(r'^(?:[A-Za-z0-9_][A-Za-z0-9._-]*/){0,6}[A-Za-z0-9_][A-Za-z0-9._-]*\.(?:webp|glb|json)$')
HEX8 = re.compile(r'^[0-9a-f]{8}$')
MAX_BYTES = 64 << 20
MANIFEST_AGE = 24 * 3600                        # les manifestes seuls changent : relus une fois par jour
WHO = ('lucia', 'jason')


class Offline(Exception):
    """Serveur injoignable et fichier jamais telecharge."""


class NotFound(Exception):
    pass


class Looks:
    def __init__(self, cache):
        self.cache = Path(cache)
        self.locks, self.guard = {}, threading.Lock()
        self.mem = {}                           # manifeste compact : {'stamp':, 'chars':, 'items':}

    def _lock(self, key):
        with self.guard:
            return self.locks.setdefault(key, threading.Lock())

    def fetch(self, path, max_age=None):
        if not PATH.match(path) or '..' in path:
            raise NotFound(path)
        f = self.cache / path
        with self._lock(path):
            if f.is_file() and (max_age is None or time.time() - f.stat().st_mtime < max_age):
                return f
            try:
                req = urllib.request.Request(BASE + path, headers={'User-Agent': 'gta6-save-editor', 'Accept-Encoding': 'identity'})
                with urllib.request.urlopen(req, timeout=60) as r:
                    data = r.read(MAX_BYTES + 1)
                if len(data) > MAX_BYTES:
                    raise NotFound(path)
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    raise NotFound(path)
                if f.is_file():
                    return f
                raise Offline(str(e))
            except (OSError, ValueError) as e:
                if f.is_file():                 # hors ligne : l'ancienne copie sert encore
                    return f
                raise Offline(str(e))
            f.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=str(f.parent))
            with os.fdopen(fd, 'wb') as h:
                h.write(data)
            os.replace(tmp, f)
            return f

    def thumbs(self):
        j = json.loads(self.fetch('thumbs/manifest.json', MANIFEST_AGE).read_text('utf-8'))
        return {w: [x for x in j.get('items', {}).get(w, []) if isinstance(x, str) and HEX8.match(x)] for w in WHO}

    @staticmethod
    def _src(x):
        """Fichier d'une entree : version detaillee si elle existe, sinon la legere."""
        for v in ((x or {}).get('hd'), x):
            if isinstance(v, dict) and isinstance(v.get('file'), str) and PATH.match(v['file']):
                return {'file': v['file'], 'bytes': int(v.get('bytes') or 0)}
        return None

    def _index(self):
        f = self.fetch('manifest.json', MANIFEST_AGE)
        stamp = f.stat().st_mtime
        with self._lock('index'):
            if self.mem.get('stamp') != stamp:
                j = json.loads(f.read_text('utf-8'))
                G, items = j.get('garments') or [], {}
                for key, idx in (j.get('garments_by_item') or {}).items():
                    who, _, h = key.partition(':')
                    if who not in WHO or not HEX8.match(h):
                        continue
                    e = [G[i] for i in idx if isinstance(i, int) and 0 <= i < len(G) and G[i].get('character') == who and self._src(G[i])]
                    if not e:
                        continue
                    e = max(e, key=lambda g: g.get('bytes') or 0) if e[0].get('slot') == 'hair' else e[0]     # coupe entiere, pas l'amorce
                    items[(who, h)] = {'id': h, 'src': self._src(e), 'slot': e.get('slot') or '', 'layer': e.get('layer') or '', 'hides': e.get('hides') or [],
                                       'tint': e.get('preset_rgb') if e.get('colours_baked') is False else None,
                                       'hair': bool(e.get('strand_hair')) and e.get('slot') == 'hair', 'similar': e.get('stand_in') is True}
                chars = {}
                for who in WHO:
                    c = (j.get('characters') or {}).get(who) or {}
                    chars[who] = {'base': self._src(c.get('base')), 'layers': (c.get('base') or {}).get('mesh_layers') or {}, 'hair': self._src(c.get('hair'))}
                self.mem = {'stamp': stamp, 'chars': chars, 'items': items}
            return self.mem

    def look(self, who, ids):
        if who not in WHO:
            raise ValueError('who')
        ids = [i for i in dict.fromkeys(ids) if HEX8.match(i)][:40]
        m = self._index()
        pieces = [m['items'][(who, i)] for i in ids if (who, i) in m['items']]
        have = {p['id'] for p in pieces}
        return dict(m['chars'][who], pieces=pieces, missing=[i for i in ids if i not in have])
