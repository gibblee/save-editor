"""03/12 : publie une nouvelle version de l'exe unique.

1. tools/build_bundle.py  -> native/payload/payload.zip
2. tools/make_icon.py      -> native/res (si l'icone manque)
3. cargo build --release --features bundle (dossier cible court : le chemin du dossier de travail est trop long pour link.exe)
4. copie dans %LOCALAPPDATA%\\GTA6SaveEditor\\updates\\GTA6 Editor.exe : l'app s'y met a jour toute seule au lancement suivant
   (--install <dossier> la copie aussi directement a cote de l'ancien exe, en renommant l'ancien en .old.exe, puis le supprime s'il ne tourne pas)
Usage : python tools/release.py [--install "C:\\Games\\.Logiciels\\.GTA 6 Tools"]
"""
import argparse
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable
TARGET = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'Temp' / 'gset'
UPD = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'GTA6SaveEditor' / 'updates'


def run(cmd, **kw):
    print('>', ' '.join(map(str, cmd)))
    subprocess.run(cmd, check=True, **kw)


def main():
    if sys.platform == 'darwin':    # 16/12 : l'exe unique est Windows ; l'app Mac se fabrique avec tools/build_mac.py
        raise SystemExit('release.py builds the Windows exe. On a Mac, run: python3 tools/build_mac.py')
    ap = argparse.ArgumentParser()
    ap.add_argument('--install', help='dossier ou remplacer GTA6 Editor.exe tout de suite')
    ap.add_argument('--no-push', action='store_true', help='ne pas committer / pousser sur GitHub')
    ap.add_argument('-m', '--message', help='message du commit GitHub')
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
        for x in sorted(dst.parent.glob('GTA6 Editor.old*.exe')):     # 12/12 : l'ancien exe ne reste pas a cote
            try:
                x.unlink()
                print('ancien exe supprime :', x.name)
            except PermissionError:
                print('ancien exe encore ouvert, supprime au prochain lancement :', x.name)
    if not a.no_push:
        push(a.message or 'Release %s (%.1f Mo)' % (time.strftime('%Y-%m-%d %H:%M'), exe.stat().st_size / 1e6))


def push(msg):
    """06/12 : chaque mise a jour part aussi sur GitHub (gibblee/save-editor, prive). Le .gitignore garde hors du repo
    les saves, sessions, cles et builds. Rien a committer : on pousse quand meme les commits deja faits."""
    if not (ROOT / '.git').is_dir():
        print('pas de repo git : rien pousse')
        return
    git = lambda *x: subprocess.run(['git', *x], cwd=ROOT, capture_output=True, text=True)
    git('config', 'core.longpaths', 'true')     # 12/12 : chemins de plus de 260 caracteres (dossier de travail profond)
    r = git('add', '-A')
    if r.returncode:
        raise SystemExit('GitHub : ECHEC de git add, rien pousse : ' + r.stderr.strip()[-300:])
    if git('diff', '--cached', '--quiet').returncode:
        r = git('commit', '-q', '-m', msg + '\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>')
        if r.returncode:
            raise SystemExit('GitHub : ECHEC du commit, rien pousse : ' + (r.stderr or r.stdout).strip()[-300:])
    r = git('push', '-q', 'origin', 'HEAD')
    print('GitHub :', 'pousse' if r.returncode == 0 else 'ECHEC ' + (r.stderr or r.stdout).strip()[-300:])


if __name__ == '__main__':
    main()
