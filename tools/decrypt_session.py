"""Dechiffre (via GarlicSaves, comme l'app) les slots d'une session deja telechargee, sans refaire de download.

Usage : python tools/decrypt_session.py <repo> <dossier session>
Ecrit dans <session>/dec/<sdimg_...>/ ; ne touche ni a lib/ ni a orig/. Les slots deja dechiffres sont sautes.
"""
import sys, time
from pathlib import Path

repo, sess = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
sys.path.insert(0, str(repo / 'engine'))
import app  # noqa: E402  (charge data/config.json -> cle GarlicSaves)

save_dirs = list((sess / 'lib' / 'Saves').glob('*/*'))
if len(save_dirs) != 1:
    raise SystemExit('attendu un seul dossier Saves/<user>/<titre>, trouve %d' % len(save_dirs))
imgs = sorted(f for f in save_dirs[0].glob('sdimg_*') if app.SLOT_RE.fullmatch(f.name))
print('%d slots a dechiffrer' % len(imgs), flush=True)
for f in imgs:
    if (sess / 'dec' / f.name).is_dir():
        s = app.read_slot(f.name, sess / 'dec' / f.name)
        print('deja fait  %-26s %s' % (f.name, s['subtitle']), flush=True)
        continue
    t0 = time.time()
    try:
        s = app.load_slot(sess, f.name, f)
    except Exception as e:
        print('ECHEC      %-26s %s' % (f.name, str(e)[:160]), flush=True)
        continue
    money = ', '.join('%s=%s' % (i['kind'], i['value']) for i in s['items'])
    print('OK %5.0fs  %-26s %s | %s' % (time.time() - t0, f.name, s['subtitle'], money), flush=True)
