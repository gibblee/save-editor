"""16/12 : fabrique l'app Mac : native/dist/<arch>/GTA6 Save Editor.app et native/dist/GTA6SaveEditor-mac-<arch>.zip.

Meme application que l'exe Windows (tools/build_bundle.py + tools/release.py), rangee comme une app Mac :
  Contents/MacOS/gta6-save-editor   la fenetre native (native/, cargo build --release --features bundle)
  Contents/Resources/python         Python 3.14 autonome (python-build-standalone, verifie par SHA-256) + cryptography / cffi
  Contents/Resources/app            moteur, interface, Save Garage, outils, hashdb, travail : la meme liste que app/ de l'exe
                                    Windows (build_bundle.app_files). Lu sur place, rien n'est extrait au lancement.
  Contents/Resources/app.icns       icone (tools/make_icon.py --mac)
Les donnees du joueur vont dans ~/Library/Application Support/GTA6SaveEditor/data, comme %LOCALAPPDATA% sous Windows.

Usage, sur un Mac avec Rust (rustup) et les outils en ligne de commande de Xcode (xcode-select --install) :
  python3 tools/build_mac.py                      app pour le processeur de ce Mac
  python3 tools/build_mac.py --arch x86_64        app pour les Mac Intel (se fabrique aussi sur un Mac Apple Silicon)
  python3 tools/build_mac.py --sign "Developer ID Application: ..." --notary-profile NOM
                                                  signee et notariee : s'ouvre sans avertissement chez les autres
Sans --sign, l'app est signee « ad hoc » : au premier lancement, macOS demande de l'autoriser dans
Reglages Systeme > Confidentialite et securite > Ouvrir quand meme.
--skip-native : assemble seulement Python et les fichiers (possible hors Mac, pour verifier le contenu).
"""
import argparse
import hashlib
import os
import platform
import plistlib
import shutil
import subprocess
import sys
import tarfile
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_bundle  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT / 'native'
DIST = NATIVE / 'dist'
CACHE = NATIVE / 'payload' / 'mac-cache'
APP_NAME = 'GTA6 Save Editor'
EXE = 'gta6-save-editor'                       # nom du binaire cargo
BUNDLE_ID = 'io.github.gibblee.gta6saveeditor'
MIN_MACOS = '11.0'

# Python autonome et deplacable (https://github.com/astral-sh/python-build-standalone). Pour changer de version : prendre
# les lignes « *-apple-darwin-install_only_stripped.tar.gz » du fichier SHA256SUMS de la nouvelle version.
PBS_TAG, PY_VER = '20261215', '3.14.11'
PY_SHORT = '.'.join(PY_VER.split('.')[:2])
PBS = {
    'arm64': ('aarch64-apple-darwin', '31560ea435133f1f81691492e56a84471e618ce242a835eb87e24c79c57c993c'),
    'x86_64': ('x86_64-apple-darwin', '9e108fdb39f20ebcd1e618c3ece8d34e9b98731429e5f81729c867e94604b191'),
}
# meme tri que l'exe Windows (build_bundle.SKIP_LIB), plus Tcl/Tk, les en-tetes et les commandes inutiles
SKIP_LIB = {'test', 'idlelib', 'tkinter', 'turtledemo', 'ensurepip', 'venv', 'lib2to3', 'pydoc_data', '__pycache__'}
SKIP_TOP = ('include/', 'share/', 'lib/pkgconfig/', 'lib/libpython',   # python3.14 est lie statiquement
            'lib/itcl', 'lib/tcl', 'lib/tk', 'lib/thread', 'lib/libtcl', 'lib/libtk')
KEEP_BIN = {'python3', 'python' + PY_SHORT}

INFO = {
    'CFBundleName': APP_NAME,
    'CFBundleDisplayName': APP_NAME,
    'CFBundleIdentifier': BUNDLE_ID,
    'CFBundleExecutable': EXE,
    'CFBundleIconFile': 'app',
    'CFBundlePackageType': 'APPL',
    'CFBundleInfoDictionaryVersion': '6.0',
    'LSMinimumSystemVersion': MIN_MACOS,
    'LSApplicationCategoryType': 'public.app-category.utilities',
    'NSHighResolutionCapable': True,
    'NSSupportsAutomaticGraphicsSwitching': True,
    'NSHumanReadableCopyright': 'GPL-3.0. Unofficial tool, not affiliated with Rockstar Games or Sony.',
    # PS5 : decouverte, appairage et transfert sur le reseau local (demande d'acces au reseau local, macOS 15+)
    'NSLocalNetworkUsageDescription': 'Finds your PS5 and moves your save over your home network.',
    'NSDocumentsFolderUsageDescription': 'Reads the vehicle and clothing models you exported to Documents/GTA 6 Data.',
    'NSDownloadsFolderUsageDescription': 'Saves the files you export, such as 3D models, to Downloads.',
    # la page vient du moteur local (http://127.0.0.1) ; l'onglet Save Garage aussi
    'NSAppTransportSecurity': {'NSAllowsLocalNetworking': True},
}


def run(cmd, **kw):
    print('>', ' '.join(map(str, cmd)), flush=True)
    subprocess.run(list(map(str, cmd)), check=True, **kw)


def sha256(f):
    h = hashlib.sha256()
    with open(f, 'rb') as fh:
        for b in iter(lambda: fh.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def python_tarball(arch):
    triple, want = PBS[arch]
    name = 'cpython-%s+%s-%s-install_only_stripped.tar.gz' % (PY_VER, PBS_TAG, triple)
    f = CACHE / name
    if not (f.is_file() and sha256(f) == want):
        CACHE.mkdir(parents=True, exist_ok=True)
        url = 'https://github.com/astral-sh/python-build-standalone/releases/download/%s/%s' % (PBS_TAG, name.replace('+', '%2B'))
        print('telechargement', url, flush=True)
        tmp = f.with_suffix('.part')
        with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'gta6-save-editor-build'}), timeout=300) as r, open(tmp, 'wb') as out:
            shutil.copyfileobj(r, out)
        got = sha256(tmp)
        if got != want:
            tmp.unlink()
            raise SystemExit('Python %s : empreinte inattendue (%s), rien installe' % (name, got))
        tmp.replace(f)
    return f


def keep(rel):
    """rel : chemin sous python/ dans l'archive."""
    if rel.startswith(SKIP_TOP):
        return False
    parts = rel.split('/')
    if parts[0] == 'bin' and len(parts) > 1:
        return parts[1] in KEEP_BIN
    if parts[:2] == ['lib', 'python' + PY_SHORT] and len(parts) > 2:
        if SKIP_LIB & set(parts[2:]) or parts[2] == 'site-packages' or parts[2].startswith('config-'):
            return False
        if parts[2] == 'lib-dynload' and len(parts) > 3 and parts[3].startswith('_tkinter'):
            return False
    return True


def install_python(arch, res):
    dest = res / 'python'
    with tarfile.open(python_tarball(arch)) as t:
        members = [m for m in t.getmembers() if m.name == 'python' or (m.name.startswith('python/') and keep(m.name[7:]))]
        kw = {'filter': 'data'} if hasattr(tarfile, 'data_filter') else {}
        t.extractall(res, members=members, **kw)
    sp = dest / 'lib' / ('python' + PY_SHORT) / 'site-packages'
    sp.mkdir(parents=True, exist_ok=True)
    # roues Mac de cryptography / cffi pour ce processeur, installees depuis n'importe quel systeme
    run([sys.executable, '-m', 'pip', 'install', '--quiet', '--disable-pip-version-check', '--no-compile', '--target', sp,
         '--platform', 'macosx_%s_%s' % (MIN_MACOS.replace('.', '_'), arch), '--python-version', PY_SHORT, '--implementation', 'cp',
         '--only-binary=:all:', '-r', ROOT / 'repo' / 'requirements.txt'])
    shutil.rmtree(sp / 'bin', ignore_errors=True)
    exe = dest / 'bin' / 'python3'
    if not exe.exists():
        raise SystemExit('python3 absent de ' + str(dest))
    return exe


def copy_app(res):
    n = 0
    for src, arc in build_bundle.app_files():
        dst = res / arc
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        n += 1
    return n


def build_native(arch):
    triple = PBS[arch][0]
    if shutil.which('rustup'):
        run(['rustup', 'target', 'add', triple])
    env = dict(os.environ, MACOSX_DEPLOYMENT_TARGET=MIN_MACOS)
    env.setdefault('CARGO_TARGET_DIR', str(NATIVE / 'target'))
    run(['cargo', 'build', '--release', '--features', 'bundle', '--target', triple], cwd=NATIVE, env=env)
    return Path(env['CARGO_TARGET_DIR']) / triple / 'release' / EXE


MACHO = {b'\xcf\xfa\xed\xfe', b'\xce\xfa\xed\xfe', b'\xca\xfe\xba\xbe', b'\xbe\xba\xfe\xca'}


def is_macho(f):
    if f.is_symlink() or not f.is_file():
        return False
    with open(f, 'rb') as fh:
        return fh.read(4) in MACHO


def sign(app, identity):
    """Chaque binaire du Python embarque, puis l'app. Avec une vraie identite : runtime renforce + horodatage (notarisation)."""
    real = identity != '-'
    base = ['codesign', '--force', '--sign', identity]
    if real:
        base += ['--timestamp', '--options', 'runtime', '--entitlements', NATIVE / 'res' / 'mac.entitlements']
    inner = sorted((f for f in (app / 'Contents' / 'Resources').rglob('*') if is_macho(f)), key=lambda f: -len(f.parts))
    for i in range(0, len(inner), 50):
        run(base + inner[i:i + 50])
    run(base + [app])
    run(['codesign', '--verify', '--deep', '--strict', app])


def zip_app(app, out):
    out.unlink(missing_ok=True)
    run(['ditto', '-c', '-k', '--sequesterRsrc', '--keepParent', app, out])


def main():
    host = {'arm64': 'arm64', 'aarch64': 'arm64', 'x86_64': 'x86_64'}.get(platform.machine(), 'arm64')
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--arch', choices=sorted(PBS), default=host)
    ap.add_argument('--sign', default=os.environ.get('MAC_SIGN_IDENTITY') or '-', help='identite codesign (defaut : ad hoc)')
    ap.add_argument('--notary-profile', default=os.environ.get('MAC_NOTARY_PROFILE'), help='profil xcrun notarytool (avec --sign)')
    ap.add_argument('--skip-native', action='store_true', help='sans cargo, signature ni zip (hors Mac)')
    a = ap.parse_args()
    mac = sys.platform == 'darwin'
    if not mac and not a.skip_native:
        raise SystemExit("l'app Mac se fabrique sur un Mac (ailleurs : --skip-native pour assembler seulement le contenu)")
    if a.notary_profile and a.sign == '-':
        raise SystemExit('--notary-profile demande --sign (une identite Developer ID)')

    app = DIST / a.arch / (APP_NAME + '.app')
    shutil.rmtree(app, ignore_errors=True)
    contents = app / 'Contents'
    res = contents / 'Resources'
    (contents / 'MacOS').mkdir(parents=True)
    res.mkdir()

    install_python(a.arch, res)
    print('%d fichiers de l\'app copies' % copy_app(res), flush=True)
    icns = NATIVE / 'res' / 'app.icns'
    if not icns.is_file():
        run([sys.executable, ROOT / 'tools' / 'make_icon.py', '--mac'])
    shutil.copy2(icns, res / 'app.icns')
    version = time.strftime('%Y.%m.%d')
    info = dict(INFO, CFBundleShortVersionString=version, CFBundleVersion=time.strftime('%Y%m%d.%H%M'))
    with open(contents / 'Info.plist', 'wb') as fh:
        plistlib.dump(info, fh)
    (contents / 'PkgInfo').write_bytes(b'APPL????')

    if a.skip_native:
        print('contenu assemble (sans binaire natif ni signature) :', app)
        return
    shutil.copy2(build_native(a.arch), contents / 'MacOS' / EXE)
    sign(app, a.sign)
    out = DIST / ('GTA6SaveEditor-mac-%s.zip' % a.arch)
    zip_app(app, out)
    if a.notary_profile:
        run(['xcrun', 'notarytool', 'submit', out, '--keychain-profile', a.notary_profile, '--wait'])
        run(['xcrun', 'stapler', 'staple', app])
        zip_app(app, out)
    size = sum(f.stat().st_size for f in app.rglob('*') if f.is_file() and not f.is_symlink())
    print('app : %s (%.0f Mo)\nzip : %s (%.0f Mo)' % (app, size / 1e6, out, out.stat().st_size / 1e6))


if __name__ == '__main__':
    main()
