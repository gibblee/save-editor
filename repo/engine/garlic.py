"""GarlicSaves（HTOS）接口：解密、加密、传输密钥推导。走 curl，因为 Cloudflare 会拦 Python 自带的 HTTP 指纹。"""
import json, subprocess, time, urllib.request, shutil, os, socket, threading, zipfile, tempfile
from pathlib import Path


def _short_dir():
    """curl.exe (System32) is not long-path aware: it cannot open files past 260 characters.
    Files that curl uploads or downloads go through a short temporary folder instead."""
    return tempfile.mkdtemp(prefix='gse')

DEFAULT_SERVER = 'https://garlicsaves.com'
# GarlicTransfer 0.3.7 内置的公共密钥（electron/config.cjs defaults.workerKey）。可在 data/config.json 里用 workerKey 覆盖。
DEFAULT_KEY = 'd398596b0dd4ad811173e3324a94d1cc90246a1c7f75b405a5696eed200b353e'
NOWIN = 0x08000000 if os.name == 'nt' else 0


class GarlicError(Exception):
    pass


class Garlic:
    def __init__(self, server=None, key=None, proxy=None):
        self.server = (server or DEFAULT_SERVER).rstrip('/')
        self.key = key or DEFAULT_KEY
        self.proxy = proxy if proxy is not None else self.detect_proxy()
        self.curl = shutil.which('curl') or 'curl'

    @staticmethod
    def detect_proxy():
        p = urllib.request.getproxies()
        v = p.get('https') or p.get('http') or ''
        if v and '://' not in v:
            v = 'http://' + v
        return v

    def _curl(self, args, timeout=320, binary_out=None):
        cmd = [self.curl, '-sS', '-m', str(timeout - 10)]
        if self.proxy:
            cmd += ['-x', self.proxy]
        cmd += ['-H', 'X-Worker-Key: ' + self.key, *args]
        r = subprocess.run(cmd, capture_output=True, timeout=timeout, creationflags=NOWIN)
        if r.returncode != 0:
            raise GarlicError('network: ' + r.stderr.decode('utf-8', 'replace').strip()[:200])
        return r.stdout

    def _json(self, args, **kw):
        out = self._curl(args, **kw)
        try:
            return json.loads(out)
        except ValueError:
            raise GarlicError('bad response: ' + out[:120].decode('utf-8', 'replace'))

    def reachable(self):
        try:
            # 12/12 : on teste l'API elle-meme (reponse JSON, meme « cle absente » ou « tache inconnue ») : la page d'accueil
            # du site demande maintenant une verification de navigateur et repondait 403 alors que le service marche
            cmd = [self.curl, '-sS', '-m', '10']
            if self.proxy:
                cmd += ['-x', self.proxy]
            r = subprocess.run(cmd + [self.server + '/api/v1/jobs/ping'], capture_output=True, timeout=15, creationflags=NOWIN)
            return r.returncode == 0 and isinstance(json.loads(r.stdout), dict)
        except Exception:
            return False

    @staticmethod
    def _tok(token):
        # GarlicSaves (GarlicTransfer 0.4.10+) returns a per-job token that must accompany status/result requests.
        return ['-H', 'X-Job-Token: ' + token] if token else []

    def _wait(self, job_id, token='', timeout=600, on_status=None):
        t0 = time.time(); last = None
        while time.time() - t0 < timeout:
            j = self._json(self._tok(token) + [self.server + '/api/v1/jobs/' + job_id], timeout=60)
            if j.get('status') != last and on_status:
                on_status(j.get('status'))
            last = j.get('status')
            if last == 'done':
                return j
            if last == 'failed':
                raise GarlicError(j.get('error') or 'job failed')
            time.sleep(1.5)
        raise GarlicError('job timed out')

    def _submit(self, fields, file_path, filename):
        tmp = _short_dir()
        try:
            short = os.path.join(tmp, 'upload.bin'); shutil.copyfile(file_path, short)
            args = ['-X', 'POST', self.server + '/api/v1/jobs']
            for k, v in fields.items():
                args += ['--form-string', '%s=%s' % (k, v)]
            args += ['-F', 'files=@%s;filename=%s;type=application/octet-stream' % (Path(short).as_posix(), filename)]
            last = None
            for attempt in range(4):                      # Cloudflare 偶发 5xx，重试
                try:
                    j = self._json(args)
                    if j.get('job_id'):
                        return j['job_id'], j.get('job_token') or ''
                    last = GarlicError(j.get('error') or 'no job id')
                except GarlicError as e:
                    last = e
                if 'rate limit' in str(last).lower():     # 02/12 : relancer pendant une limite la prolonge
                    raise last
                time.sleep(3 + attempt * 3)
            raise last
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def _fetch_result(self, job_id, token, dest):
        """Download a job result to dest (via a short temporary path, see _short_dir)."""
        tmp = _short_dir()
        try:
            short = os.path.join(tmp, 'result.zip')
            self._curl(self._tok(token) + [self.server + '/api/v1/jobs/%s/result' % job_id, '-o', short])
            shutil.move(short, dest)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def decrypt(self, image_path, out_dir, on_status=None):
        """加密镜像 -> 解压到 out_dir，返回解出的顶层目录。"""
        jid, tok = self._submit({'operation': 'decrypt', 'include_sce_sys': 'true', 'platform': 'ps5'}, image_path, os.path.basename(image_path))
        self._wait(jid, tok, on_status=on_status)
        z = os.path.join(out_dir, os.path.basename(image_path) + '.zip')
        os.makedirs(out_dir, exist_ok=True)
        self._fetch_result(jid, tok, z)
        with zipfile.ZipFile(z) as zf:
            for i in zf.infolist():                         # 防路径穿越
                n = i.filename.replace('\\', '/')
                if n.startswith('/') or '..' in n.split('/') or ':' in n:
                    raise GarlicError('unsafe archive')
            zf.extractall(out_dir)
            top = zf.infolist()[0].filename.split('/')[0]
        os.remove(z)
        return os.path.join(out_dir, top)

    def encrypt(self, workspace_zip, account_id_hex, out_path, on_status=None):
        jid, tok = self._submit({'operation': 'encrypt', 'account_id': account_id_hex, 'platform': 'ps5'}, workspace_zip, 'workspace.zip')
        self._wait(jid, tok, on_status=on_status)
        z = out_path + '.zip'
        self._fetch_result(jid, tok, z)
        with zipfile.ZipFile(z) as zf:
            files = [i for i in zf.infolist() if not i.is_dir()]
            if len(files) != 1:
                raise GarlicError('unexpected encrypt result')
            data = zf.read(files[0])
        os.remove(z)
        if len(data) < 0x1000 or data[:2] == b'PK':
            raise GarlicError('encrypt result is not a save image')
        with open(out_path, 'wb') as f:
            f.write(data)
        return out_path

    # ---- 传输密钥推导 ----
    # 06/12 : strategie de Save Garage 1.44.2 (GarlicSaves) : au plus HEDGES demandes pour une meme poignee de main PS5,
    # toutes sous la meme limite DERIVE_LIMIT. GarlicSaves sert sa file dans l'ordre et ne sait pas annuler : une demande
    # de plus n'aide que si la derniere tourne deja sur une console depuis HEDGE_AFTER s (console lente) ou a fini sans
    # cles (RETRY_AFTER s apres). Plus de nouvelle demande apres HEDGE_LAST s ; les demandes acceptees sont suivies jusqu'au bout.
    # Une demande refusee (limite de debit, cle coupee) arrete les envois.
    HEDGES, HEDGE_AFTER, HEDGE_LAST, RETRY_AFTER, DERIVE_LIMIT = 3, 7, 75, 3, 90

    def derive(self, client_hex, server_hex, timeout=None):
        """Cles de transfert (40 octets) pour une connexion PS5 : job ppr_derive sur GarlicSaves, relances selon HEDGES."""
        start = time.monotonic()
        deadline = start + (self.DERIVE_LIMIT if timeout is None else min(self.DERIVE_LIMIT, timeout))
        result = {}; done = threading.Event(); lock = threading.Lock()
        reqs = []                                # par demande : statut, depuis quand, fin sans cles

        def left():
            return deadline - time.monotonic()

        def call(args, limit=20):
            r = left()
            if r <= 0:
                raise GarlicError('key derivation expired')
            return self._json(args, timeout=int(10 + min(limit, r)) + 1)

        def one(req):
            try:
                j = call(['-X', 'POST', self.server + '/api/v1/jobs', '-F', 'operation=ppr_derive',
                          '-F', 'client_value=' + client_hex, '-F', 'server_value=' + server_hex], limit=30)
                if 'job_id' not in j:            # refus (limite de debit, cle coupee...) : plus aucun envoi
                    with lock:
                        result['refused'] = str(j.get('error') or j)[:120]
                    return
                jid, tk = j['job_id'], self._tok(j.get('job_token') or '')
                while not done.is_set() and left() > 0:
                    time.sleep(1.0)              # GarlicTransfer et Save Garage sondent chaque seconde
                    try:
                        st = call(tk + [self.server + '/api/v1/jobs/' + jid])
                    except GarlicError as e:
                        result.setdefault('err', str(e)); continue      # pas de reponse : le job continue, on redemande
                    s = st.get('status')
                    with lock:
                        if s and s != req['status']:
                            req['status'], req['since'] = s, time.monotonic()
                    if s == 'done':
                        r = call(tk + [self.server + '/api/v1/jobs/%s/result' % jid])
                        out = bytes.fromhex(r['key1'] + r['key2'] + r['nonce1'] + r['nonce2'])
                        if len(out) == 40 and left() > 0:
                            with lock:
                                result.setdefault('v', out)
                            done.set()
                        return
                    if s == 'failed':
                        break
            except Exception as e:
                result.setdefault('err', repr(e))
            with lock:
                req['ended'] = time.monotonic()

        def send():
            req = {'status': 'sent', 'since': time.monotonic(), 'ended': None}
            reqs.append(req)
            threading.Thread(target=one, args=(req,), daemon=True).start()

        send()
        while not done.wait(0.25) and left() > 0:
            now = time.monotonic()
            with lock:
                if len(reqs) >= self.HEDGES or now - start > self.HEDGE_LAST or 'refused' in result:
                    if all(r['ended'] for r in reqs):
                        break                    # plus rien a attendre
                    continue
                last = reqs[-1]
                again = (last['ended'] and now - last['ended'] >= self.RETRY_AFTER) or \
                        (not last['ended'] and last['status'] == 'running' and now - last['since'] >= self.HEDGE_AFTER)
            if again:
                send()
        if 'v' not in result:
            raise GarlicError('derive failed: ' + result.get('refused', result.get('err', 'timeout')))
        return result['v']


class OracleRelay:
    """本机端口：收 32 字节 -> 回 40 字节。vendor/poc 的传输代码把它当成本地 oracle。"""
    def __init__(self, garlic, log=lambda m: None):
        self.g = garlic; self.log = log
        self.sock = socket.socket(); self.sock.bind(('127.0.0.1', 0)); self.sock.listen(8)
        self.port = self.sock.getsockname()[1]
        threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self):
        while True:
            c, _ = self.sock.accept()
            threading.Thread(target=self._handle, args=(c,), daemon=True).start()

    def _handle(self, c):
        try:
            d = b''
            while len(d) < 32:
                x = c.recv(32 - len(d))
                if not x:
                    return
                d += x
            t0 = time.time()
            c.sendall(self.g.derive(d[:16].hex(), d[16:].hex()))
            self.log('key derived in %.1fs' % (time.time() - t0))
        except Exception as e:
            self.log('key derive failed: %r' % e)
        finally:
            c.close()
