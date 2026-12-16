"""03/12 : fabrique native/payload/payload.zip pour l'exe unique (cargo build --release --features bundle).

Contenu (rien de telecharge : le Python est celui deja installe sur le PC) :
  python/   Python 3.14 du PC sans doc, tests, tkinter, idle, pip ; + cryptography / cffi du .venv
  app/repo  moteur, interface, Save Garage, save d'exemple du bouton Preview (sans repo/data = donnees du joueur)
  app/tools, app/hashdb (sans community = sources deja compilees dans vehicle_parts.tsv)
  app/travail  seulement ce que le moteur et les outils lisent : xeno_data, save donneuse, et les saves
               dechiffrees d'origine (SARC*, memory.dat) qui servent a l'historique et aux restaurations
Usage : python tools/build_bundle.py
"""
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = Path(sys.base_prefix)
VENV_SP = ROOT / '.venv' / 'Lib' / 'site-packages'
OUT = ROOT / 'native' / 'payload' / 'payload.zip'

SKIP_LIB = {'test', 'idlelib', 'tkinter', 'turtledemo', 'ensurepip', 'site-packages', '__pycache__', 'venv', 'lib2to3', 'pydoc_data'}
SKIP_DLL = ('_tkinter', 'tcl', 'tk')


def files():
    for f in ('python.exe', 'pythonw.exe', 'python3.dll', 'python314.dll', 'vcruntime140.dll', 'vcruntime140_1.dll', 'LICENSE.txt'):
        if (PY / f).is_file():
            yield PY / f, 'python/' + f
    for f in (PY / 'DLLs').iterdir():
        if f.is_file() and not f.name.lower().startswith(SKIP_DLL):
            yield f, 'python/DLLs/' + f.name
    for f in (PY / 'Lib').rglob('*'):
        rel = f.relative_to(PY / 'Lib')
        if f.is_file() and not SKIP_LIB & set(rel.parts) and f.suffix != '.pyc':
            yield f, 'python/Lib/' + rel.as_posix()
    for f in VENV_SP.rglob('*'):
        rel = f.relative_to(VENV_SP)
        if f.is_file() and rel.parts[0].split('-')[0].lower() in ('cryptography', 'cffi', 'pycparser', '_cffi_backend.cp314') and '__pycache__' not in rel.parts:
            yield f, 'python/Lib/site-packages/' + rel.as_posix()
    yield from app_files()


def app_files():
    """Moteur, interface, outils et donnees du jeu (chemins sous app/). Aussi utilise par tools/build_mac.py."""
    repo = ROOT / 'repo'
    for sub in ('engine', 'ui', 'vendor/save-garage', 'vendor/poc', 'preview'):
        for f in (repo / sub).rglob('*'):
            rel = f.relative_to(repo)
            if f.is_file() and '__pycache__' not in rel.parts and '.git' not in rel.parts and not f.name.endswith(('.pyc',)) and '.avant' not in f.name:
                yield f, 'app/repo/' + rel.as_posix()
    for f in ('LICENSE', 'README.md', 'vendor/README.md'):
        if (repo / f).is_file():
            yield repo / f, 'app/repo/' + f
    for f in (ROOT / 'tools').rglob('*'):
        rel = f.relative_to(ROOT / 'tools')
        if f.is_file() and '__pycache__' not in rel.parts and '.avant' not in f.name:
            yield f, 'app/tools/' + rel.as_posix()
    for f in (ROOT / 'hashdb').rglob('*'):
        rel = f.relative_to(ROOT / 'hashdb')
        if f.is_file() and rel.parts[0] not in ('community', 'avant_maj_3011'):
            yield f, 'app/hashdb/' + rel.as_posix()
    w = ROOT / 'travail'
    for f in (w / 'xeno_data').rglob('*'):
        if f.is_file():
            yield f, 'app/travail/' + f.relative_to(w).as_posix()
    for f in [w / 'test' / 'final_0112' / 'fin.sav', w / 'test' / 'ids_mascot_head.txt']:
        if f.is_file():
            yield f, 'app/travail/' + f.relative_to(w).as_posix()
    for f in w.glob('*/dec/**/*'):
        if f.is_file() and (f.name == 'memory.dat' or (f.name.startswith('SARC') and f.parent.name.endswith(f.name))):
            yield f, 'app/travail/' + f.relative_to(w).as_posix()


def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    n = raw = 0
    with zipfile.ZipFile(OUT, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        seen = set()
        for src, arc in files():
            if arc in seen:
                continue
            seen.add(arc)
            z.write(src, arc)
            n += 1
            raw += src.stat().st_size
    print('%d files, %.1f MB raw -> %.1f MB zip : %s' % (n, raw / 1e6, OUT.stat().st_size / 1e6, OUT))


if __name__ == '__main__':
    main()
