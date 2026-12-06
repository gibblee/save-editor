"""Autorise cette installation de l'editeur aupres de GarlicSaves (meme flux que GarlicTransfer 0.4.10,
electron/device_auth.cjs) et range la cle dans repo/data/config.json. La cle n'est jamais affichee.

Usage : python tools/authorize_garlic.py [chemin/vers/repo]

1. POST /api/v1/device/code -> code a approuver dans le navigateur, avec ton compte GarlicSaves.
2. POST /api/v1/device/token en boucle jusqu'a l'approbation.
3. La cle (worker_key) est ecrite dans data/config.json sous "workerKey" ; les autres reglages sont gardes.

Passe par curl, comme engine/garlic.py : Cloudflare bloque le client HTTP de Python.
"""
import json, shutil, subprocess, sys, time, webbrowser
from pathlib import Path
from urllib.parse import urlparse

SERVER = 'https://garlicsaves.com'
NAME = 'GTA6 Save Editor'
TIMEOUT_S = 10 * 60
CURL = shutil.which('curl') or 'curl'


def post_json(path, payload):
    """POST JSON via curl (corps passe sur stdin, pas en argument). Retourne (code HTTP, objet JSON)."""
    r = subprocess.run([CURL, '-sS', '-m', '30', '-X', 'POST', SERVER + path,
                        '-H', 'Content-Type: application/json', '-H', 'Accept: application/json',
                        '--data-binary', '@-', '-w', '\n%{http_code}'],
                       input=json.dumps(payload).encode(), capture_output=True, timeout=40)
    if r.returncode != 0:
        raise SystemExit('reseau : ' + r.stderr.decode('utf-8', 'replace').strip()[:200])
    body, _, code = r.stdout.decode('utf-8', 'replace').rpartition('\n')
    try:
        return int(code), json.loads(body)
    except ValueError:
        raise SystemExit('reponse invalide (HTTP %s)' % code)


def main():
    repo = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / 'repo'
    cfg_path = repo / 'data' / 'config.json'
    if not (repo / 'engine' / 'garlic.py').is_file():
        raise SystemExit('repo introuvable : ' + str(repo))

    code, created = post_json('/api/v1/device/code', {'name': NAME})
    if not 200 <= code < 300 or not all(created.get(k) for k in ('device_code', 'user_code', 'verification_uri')):
        raise SystemExit('demande refusee (HTTP %d) : %s' % (code, created.get('error', '?')))
    uri = created['verification_uri']
    u = urlparse(uri)
    if u.scheme != 'https' or u.hostname not in ('garlicsaves.com', 'www.garlicsaves.com'):
        raise SystemExit('URL d\'autorisation inattendue, abandon : ' + uri)

    print('CODE A VERIFIER : %s' % created['user_code'], flush=True)
    print('PAGE : %s' % uri, flush=True)
    print('Connecte-toi a GarlicSaves, verifie que le code est le meme, puis approuve.', flush=True)
    webbrowser.open(uri)

    interval = max(3, int(created.get('interval') or 3))
    deadline = time.time() + min(TIMEOUT_S, int(created.get('expires_in') or TIMEOUT_S))
    while time.time() < deadline:
        time.sleep(interval)
        code, res = post_json('/api/v1/device/token', {'device_code': created['device_code']})
        if (code == 202 and res.get('status') == 'authorization_pending') or code == 429:
            continue
        if not 200 <= code < 300:
            raise SystemExit('autorisation echouee (HTTP %d) : %s' % (code, res.get('error', '?')))
        if res.get('status') != 'authorized' or not res.get('worker_key') or not res.get('installation_id'):
            raise SystemExit('reponse incomplete du serveur')
        cfg = json.loads(cfg_path.read_text('utf-8')) if cfg_path.is_file() else {}
        cfg.update(workerKey=res['worker_key'], installationId=res['installation_id'])
        cfg_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = cfg_path.with_suffix('.tmp')
        tmp.write_text(json.dumps(cfg, indent=2), 'utf-8')
        tmp.replace(cfg_path)
        print('AUTORISE. Cle enregistree dans data/config.json (non affichee).', flush=True)
        return
    raise SystemExit('delai depasse : relance le script')


if __name__ == '__main__':
    main()
