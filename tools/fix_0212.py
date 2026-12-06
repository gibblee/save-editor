"""Correctif du 02/12 sur une save fraichement importee (COPIE a chaque etape) :
  1. drapeaux de deblocage des vetements recopies depuis la save 100 % (tools/unlock_copy.py, garde-robe seulement) :
     vetements presents mais caches (0) -> 14/15 comme dans la save 100 % (masques Senator / Caricature probables,
     lunettes de Raul possibles) ;
  2. tete de mascotte (0xb6f2da7a) ajoutee a la garde-robe de Jason (test 1 vetement : qu'elle reste quand on change de tenue) ;
  3. la tenue « masque seul » remise dans un emplacement vide si elle a disparu.
Usage : python tools/fix_0212.py <src> <outdir>
"""
import subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
PY = str(ROOT / '.venv' / 'Scripts' / 'python.exe')
sys.path.insert(0, str(ROOT / 'tools'))
from chain_chap1 import free_slots, SAVED  # noqa: E402


def run(*a):
    r = subprocess.run([PY, *map(str, a)], cwd=str(ROOT), capture_output=True, text=True)
    print('   ' + '\n   '.join((r.stdout + r.stderr).strip().splitlines()[-3:]))
    if r.returncode:
        raise SystemExit('etape refusee')


def has_head_outfit(path):
    import json, jsav_edit as JE, money
    ents, secs = JE.sections(str(path))
    root = json.loads(secs[money._sec(ents, JE.SEC_APP)])['$0x7a47cb05']['$0x9653b39d']
    lk = next(k for k, v in root.items() if isinstance(v, list))
    ch = next(c for c in root[lk] if c.get('$key') == JE.PERSO_KEY['charjason'])
    sk = next(k for k, v in ch.items() if isinstance(v, list) and v and isinstance(v[0], dict) and JE.OUTFIT_PARTS in v[0])
    return any([p[JE.OUTFIT_GARMENT]['$data'].lower() for p in o.get(JE.OUTFIT_PARTS) or []] == ['0xb6f2da7a'] for o in ch[sk])


def main():
    src, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    out.mkdir(parents=True, exist_ok=False)
    print('1. drapeaux de deblocage (garde-robe)')
    run('tools/unlock_copy.py', src, out / 'f1.sav', '--from', ROOT / 'travail/test/final_0112/fin.sav')
    print('2. tete de mascotte dans la garde-robe de Jason')
    run('tools/wardrobe_all.py', out / 'f1.sav', out / 'f2.sav', '--ids', ROOT / 'travail/test/ids_mascot_head.txt')
    cur = out / 'f2.sav'
    print('3. tenue masque seul')
    if has_head_outfit(cur):
        print('   deja la')
    else:
        free = free_slots(cur)['jason']
        if not free:
            print('   PAS DE PLACE')
        else:
            run('tools/xeno_outfit.py', cur, out / 'f3.sav', '--char', 'jason', '--target', free[0], '--pack', '0x3cb9fd4b', '--only', '0xb6f2da7a')
            cur = out / 'f3.sav'
    (out / 'final.sav').write_bytes(cur.read_bytes())
    sys.path.insert(0, str(ROOT / 'repo' / 'engine'))
    import app, money
    print('controle app :', app.check_patched_file(src.read_bytes(), (out / 'final.sav').read_bytes(), False))
    print('FINAL', out / 'final.sav')


if __name__ == '__main__':
    main()
