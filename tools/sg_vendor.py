"""12/12 : installe une version de Save Garage dans repo/vendor/save-garage (moteur + interface complete, non modifies).

Les images et cartes tirees du jeu (ui/art, ui/map) et les langues autres que le francais ne sont pas copiees : leur
empreinte SHA-256 va dans ui-remote.json, et tools/sg_embed.py les prend au besoin dans la version officielle sur GitHub.
L'ancienne version est gardee a cote (save-garage.<version>, hors du repo).
Usage : python tools/sg_vendor.py <dossier des sources> <version, ex. 1.55.0> [--repo HelloMoon-1/save-garage]
"""
import argparse, hashlib, json, shutil
from pathlib import Path

DST = Path(__file__).resolve().parents[1] / 'repo' / 'vendor' / 'save-garage'
KEEP_ART = {'pictures.js', 'CREDITS.md'}


def remote(rel):
    """Vrai pour un fichier d'interface laisse sur GitHub."""
    p = rel.parts
    return (p[0] == 'art' and rel.name not in KEEP_ART) or p[0] == 'map' or (p[0] == 'i18n' and rel.name != 'fr.json')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src'); ap.add_argument('version'); ap.add_argument('--repo', default='HelloMoon-1/save-garage')
    a = ap.parse_args()
    src = Path(a.src).resolve()
    if not (src / 'engine' / 'app.py').is_file() or not (src / 'ui' / 'app.js').is_file():
        raise SystemExit('pas un dossier de sources Save Garage : %s' % src)
    if ("VERSION = '%s'" % a.version) not in (src / 'engine' / 'app.py').read_text('utf-8'):
        raise SystemExit('la version ne correspond pas a engine/app.py')
    if DST.exists():
        old = (DST / 'VERSION.txt').read_text('utf-8').strip() if (DST / 'VERSION.txt').is_file() else 'ancien'
        bak = DST.with_name('save-garage.' + old)
        n = 2
        while bak.exists():
            bak = DST.with_name('save-garage.%s.%d' % (old, n)); n += 1
        DST.rename(bak)
        print('ancienne version :', bak.name)
    DST.mkdir()
    for d in ('engine', 'vendor', 'docs'):
        shutil.copytree(src / d, DST / d, ignore=shutil.ignore_patterns('__pycache__', 'media'))
    for f in ('LICENSE', 'NOTICE', 'CREDITS.md', 'README.md'):
        shutil.copyfile(src / f, DST / f)
    files, kept = {}, 0
    for f in sorted((src / 'ui').rglob('*')):
        if not f.is_file():
            continue
        rel = f.relative_to(src / 'ui')
        if remote(rel):
            files[rel.as_posix()] = hashlib.sha256(f.read_bytes()).hexdigest()
        else:
            (DST / 'ui' / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(f, DST / 'ui' / rel); kept += 1
    (DST / 'ui-remote.json').write_text(json.dumps({'base': 'https://raw.githubusercontent.com/%s/v%s/ui/' % (a.repo, a.version), 'files': files},
                                                   indent=0), encoding='utf-8')
    (DST / 'VERSION.txt').write_text(a.version + '\n', encoding='utf-8')
    print('Save Garage %s installe : %d fichiers d\'interface copies, %d pris sur GitHub au besoin' % (a.version, kept, len(files)))


if __name__ == '__main__':
    main()
