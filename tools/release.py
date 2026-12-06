"""03/12 : publie une nouvelle version de l'exe unique.

1. tools/build_bundle.py  -> native/payload/payload.zip
2. tools/make_icon.py      -> native/res (si l'icone manque)
3. cargo build --release --features bundle (dossier cible court : le chemin du dossier de travail est trop long pour link.exe)
4. copie dans %LOCALAPPDATA%\\GTA6SaveEditor\\updates\\GTA6 Editor.exe : l'app s'y met a jour toute seule au lancement suivant
   (--install <dossier> la copie aussi directement a cote de l'ancien exe, en renommant l'ancien en .old.exe)
Usage : python tools/release.py [--install "C:\\Games\\.Logiciels\\.GTA 6 Tools"]
"""
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable
TARGET = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'Temp' / 'gset'
UPD = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'GTA6SaveEditor' / 'updates'


def run(cmd, **kw):
    print('>', ' '.join(map(str, cmd)))
    subprocess.run(cmd, check=True, **kw)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--install', help='dossier ou remplacer GTA6 Editor.exe tout de suite')
    a = ap.parse_args()
    run([PY, ROOT / 'tools' / 'build_bundle.py'])
    if not (ROOT / 'native' / 'res' / 'app.ico').is_file():
        run([PY, ROOT / 'tools' / 'make_icon.py'])
    env = dict(os.environ, CARGO_TARGET_DIR=str(TARGET))
    run(['cargo', 'build', '--release', '--features', 'bundle', '--offline'], cwd=ROOT / 'native', env=env)
    exe = TARGET / 'release' / 'gta6-save-editor.exe'
    UPD.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(exe, UPD / 'GTA6 Editor.exe')
    print('mise a jour deposee :', UPD / 'GTA6 Editor.exe', '(%.1f Mo)' % (exe.stat().st_size / 1e6))
    if a.install:
        dst = Path(a.install) / 'GTA6 Editor.exe'
        old = dst.with_name('GTA6 Editor.old.exe')
        if dst.exists():
            if old.exists():
                try:
                    old.unlink()
                except PermissionError:     # l'ancien .old.exe tourne encore : on prend un autre nom
                    n = 2
                    while dst.with_name('GTA6 Editor.old%d.exe' % n).exists():
                        n += 1
                    old = dst.with_name('GTA6 Editor.old%d.exe' % n)
            dst.rename(old)                 # Windows permet de renommer un exe en cours d'execution
        shutil.copyfile(exe, dst)
        print('installe :', dst)


if __name__ == '__main__':
    main()
