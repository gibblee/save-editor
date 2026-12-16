"""12/12 : pont avec Save Garage (onglet « Save Garage » : toute son interface, sur notre copie de travail).

Son service tourne a cote (tools/sg_embed.py), sur ce PC seulement, avec son propre dossier de donnees (<data>/sg).
  open(slot)  -> lui donne la derniere version de la copie (son mode « fichier local » : ni PS5, ni GarlicSaves)
  status()    -> dit si l'utilisateur a enregistre quelque chose dans Save Garage depuis
  pull()      -> reprend le fichier enregistre comme nouvelle version de la copie (annulable comme les autres)
Rien n'est envoye a la PS5 : « Preparer l'envoi » reste dans notre app, avec ses controles.
"""
import hashlib, json, os, shutil, socket, subprocess, sys, threading, time, urllib.error, urllib.request
from pathlib import Path

PORT0 = 46611                                   # port fixe si possible : Save Garage garde ses reglages par adresse


class Bridge:
    def __init__(self, app):
        self.app, self.lock = app, threading.RLock()
        self.proc = self.port = self.slot = self.base = self.sha = self.ro = None

    # ---------- service ----------
    def _url(self, path):
        return 'http://127.0.0.1:%d%s' % (self.port, path)

    def _req(self, path, data=None, ctype='application/json', timeout=60):
        h = {'Content-Type': ctype, 'Origin': self._url('')} if data is not None else {}
        op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        try:
            with op.open(urllib.request.Request(self._url(path), data=data, headers=h), timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            raise self.app.Fail('sg_failed', e.read()[:200].decode('utf-8', 'replace'))
        except OSError as e:
            raise self.app.Fail('sg_failed', str(e))

    def _state(self):
        return json.loads(self._req('/api/state', timeout=20))

    def alive(self):
        return self.proc is not None and self.proc.poll() is None

    def start(self):
        if self.alive():
            return
        import editor_data as ED
        self.slot = self.base = self.sha = None
        for p in [PORT0, PORT0 + 1, PORT0 + 2, 0]:
            s = socket.socket()
            try:
                s.bind(('127.0.0.1', p)); self.port = s.getsockname()[1]; break
            except OSError:
                continue
            finally:
                s.close()
        home = self.app.DATA / 'sg'
        # 16/12 : son dossier de donnees est %LOCALAPPDATA%\\MoonSlot sous Windows, ~/Library/Application Support/MoonSlot sur Mac
        # (LOCALAPPDATA n'y compte pas) : sur Mac on lui donne aussi HOME, pour qu'il reste dans <data>/sg et pas dans le sien
        mac = sys.platform == 'darwin'
        moon = home / 'Library' / 'Application Support' / 'MoonSlot' if mac else home / 'MoonSlot'
        moon.mkdir(parents=True, exist_ok=True)
        cfg = moon / 'config.json'
        try:
            c = json.loads(cfg.read_text('utf-8'))
        except (OSError, ValueError):
            c = {}
        if c.get('autoUpdate') is not False:    # sa version est celle fournie avec l'app : pas de mise a jour a part
            cfg.write_text(json.dumps(dict(c, autoUpdate=False)), encoding='utf-8')
        env = dict(os.environ, SAVEGARAGE_PORT=str(self.port), SAVEGARAGE_NO_BROWSER='1', SAVEGARAGE_DESKTOP='1', SAVEGARAGE_LIFELINE='stdin',
                   LOCALAPPDATA=str(home), PYTHONIOENCODING='utf-8', PYTHONDONTWRITEBYTECODE='1')
        env.pop('SAVEGARAGE_TOKEN', None)
        if mac:
            env['HOME'] = str(home)
        if os.environ.get('PYTHONPYCACHEPREFIX'):    # app Mac : bytecode dans le dossier utilisateur, pas dans l'app signee
            env.pop('PYTHONDONTWRITEBYTECODE')
        self.log = open(home / 'service.log', 'ab')
        self.proc = subprocess.Popen([sys.executable, str(ED.TOOLS / 'sg_embed.py'), str(home / 'ui-cache')], env=env, stdin=subprocess.PIPE,
                                     stdout=self.log, stderr=self.log, cwd=str(home), creationflags=0x08000000 if os.name == 'nt' else 0)
        for _ in range(80):
            if not self.alive():
                raise self.app.Fail('sg_failed', 'Save Garage stopped at start-up')
            try:
                self._state(); return
            except self.app.Fail:
                time.sleep(0.25)
        raise self.app.Fail('sg_failed', 'Save Garage did not answer')

    def stop(self):
        if self.alive():
            self.proc.kill()

    # ---------- copie de travail ----------
    def _source(self, name):
        """(fichier a ouvrir, nom du jeu, lecture seule)."""
        ed = self.app.EDITOR
        if name == 'preview':
            if not (self.app.PREVIEW_SAVE and self.app.PREVIEW_ON):
                raise self.app.Fail('no_session')
            return Path(self.app.PREVIEW_SAVE), 'SARC0014', True
        s = ed.slot(name)
        return Path(ed.current(name)), s['inner'], False

    def open(self, name):
        with self.lock:
            f, inner, ro = self._source(name)
            self.start()
            base = (str(f), f.stat().st_mtime_ns)
            if self.slot == name and self.base == base and self._state().get('localEdit'):
                return self.status()            # deja ouvert sur la meme version : la page garde ses choix en cours
            if inner != 'memory.dat' and not inner.startswith('SARC'):
                raise self.app.Fail('sg_failed', 'not a story save')
            st = self._state()
            if st.get('localEdit'):
                self._req('/api/local-close', json.dumps({'selectionId': st['selectionId']}).encode())
            self._req('/api/local-open?name=' + inner, f.read_bytes(), 'application/octet-stream')
            self.slot, self.base, self.ro = name, base, ro
            self.sha = hashlib.sha256(self._file()).hexdigest()
            return self.status()

    def _file(self):
        return self._req('/api/local-file?selectionId=' + str(self._state().get('selectionId')))

    def _stale(self):
        """La copie a change dans nos pages (annulation, autre modif) depuis l'ouverture."""
        try:
            f = self._source(self.slot)[0]
            return (str(f), f.stat().st_mtime_ns) != self.base
        except Exception:
            return False

    def status(self):
        with self.lock:
            if not self.alive() or not self.slot:
                return {'running': False}
            st = self._state()
            ok = bool(st.get('localEdit'))
            changed = ok and (st.get('job') or {}).get('status') != 'running' and hashlib.sha256(self._file()).hexdigest() != self.sha
            stale = not changed and self._stale()
            return {'running': True, 'stale': stale, 'url': self._url('/'), 'slot': self.slot, 'open': ok, 'changed': changed, 'readOnly': self.ro, 'version': st.get('version')}

    def pull(self):
        with self.lock:
            s = self.status()
            if not s.get('changed'):
                return {'ok': True, 'label': ''}
            if self.ro:
                raise self.app.Fail('read_only')
            ed, name = self.app.EDITOR, self.slot
            f = Path(ed.current(name))
            if (str(f), f.stat().st_mtime_ns) != self.base:
                raise self.app.Fail('sg_stale')  # la copie a change entre-temps dans nos pages : on n'ecrase pas
            data = self._file()
            src = Path(ed.slot(name)['dir']) / ed.slot(name)['inner']
            self.app.check_patched_file(src.read_bytes(), data, allow_money=True, trusted=True)
            slot = (self._state().get('slots') or [{}])[0]
            what = []
            for c in slot.get('changes') or []:
                t = str(c.get('label') or c.get('what') or c.get('kind') or '')
                if t and t not in what:
                    what.append(t)
            label = 'Save Garage: ' + (', '.join(what[:5]) + (' and %d more' % (len(what) - 5) if len(what) > 5 else '') if what else 'edits')
            d = ed.wdir(name); d.mkdir(parents=True, exist_ok=True)
            vs = ed.versions(name)
            if not vs:
                shutil.copyfile(src, d / 'v0.sav'); vs = ed.versions(name)
            ed._clear_redo(name)
            dst = d / ('v%d.sav' % (int(vs[-1].stem[1:]) + 1))
            dst.write_bytes(data)
            log = ed.log(name)
            log.append({'op': 'save_garage', 'label': label, 't': time.time(), 'detail': ''})
            (d / 'edits.json').write_text(json.dumps(log, ensure_ascii=False), encoding='utf-8')
            self.base, self.sha = (str(dst), dst.stat().st_mtime_ns), hashlib.sha256(data).hexdigest()
            return {'ok': True, 'label': label}
