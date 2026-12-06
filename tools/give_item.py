"""Donne un vetement du catalogue du jeu (export OpenVI-CE, hashdb/ov_names.json) a Jason ou Lucia, sur une COPIE.

Methode validee en jeu le 30/11 (memoire gta6-reserved-items-unlock) :
  1. ligne de garde-robe : tools/wardrobe.py add-new, en copiant la ligne d'un vetement possede du meme type
     (ex. MASKSNOVELTY pour un masque), si le vetement n'est pas deja dans la garde-robe ;
  2. drapeau Unlock a 14 (tools/unlock_flag.py) si le vetement a une entree Unlock a 0.
Refuse : objet hors vetements, mauvaise coupe (MR1 = Jason, FR1 = Lucia), aucun modele du meme type possede,
vetement deja possede et deja debloque.
Usage : python tools/give_item.py <src> <dst> --who jason --item 88da602e
"""
import argparse, json, shutil, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).parent))
import wardrobe as W  # noqa: E402
import money  # noqa: E402

INV, FIT = {'lucia': 0, 'jason': 1}, {'lucia': 'FR1', 'jason': 'MR1'}
UNL = (0x6df5d2cf, 0x7f587594)


def kind(name):
    """GARMENT_S01_MASKSNOVELTY_MR1_063_001 -> ('MASKSNOVELTY', 'MR1')."""
    p = name.split('_')
    return (p[2], p[3]) if len(p) > 4 and p[0] == 'GARMENT' else (None, None)


def run(*args):
    r = subprocess.run([sys.executable, *map(str, args)], cwd=str(ROOT), capture_output=True, text=True)
    print((r.stdout + r.stderr).strip())
    if r.returncode:
        raise SystemExit('etape refusee : %s' % Path(str(args[0])).name)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src'); ap.add_argument('dst')
    ap.add_argument('--who', required=True, choices=list(INV)); ap.add_argument('--item', required=True)
    a = ap.parse_args()
    src, dst = Path(a.src), Path(a.dst)
    if dst.exists():
        raise SystemExit('destination existe deja')
    item = int(a.item.lower().replace('0x', ''), 16)
    ov = json.loads((ROOT / 'hashdb' / 'ov_names.json').read_text(encoding='utf-8'))['items']
    g = ov.get('%08x' % item)
    if not g or g[3] != 'Clothing':
        raise SystemExit('%08x : pas un vetement du catalogue du jeu' % item)
    typ, fit = kind(g[2])
    if fit != FIT[a.who]:
        raise SystemExit('%s (%s) : coupe %s, pas pour %s' % (g[0], g[2], fit, a.who))
    ents, secs, *_ = money._load(src.read_bytes())
    rows = W.wardrobe(W.inventories(secs[money._sec(ents, money.SEC_INV)])[INV[a.who]]) or []
    owned = {r[W.ITEM] & 0xffffffff for r in rows}
    flags = []
    for bb in UNL:
        j = json.loads(secs[money._sec(ents, bb)])['$0x7a47cb05']['$0x%08x' % bb]
        flags += [p for h, p in zip(j['$0xc17a88eb']['$data'], j['$0xd681b464']['$data']) if h & 0xffffffff == item]
    need_flag = bool(flags) and all(p == 0 for p in flags)
    if item in owned and not need_flag:
        raise SystemExit('%s : deja dans la garde-robe et debloque' % g[0])
    print('%s %s · %s (%s) ; garde-robe : %s ; drapeau Unlock : %s' % (a.who, g[0], g[1], g[2], 'deja' if item in owned else 'a ajouter',
                                                                     flags or 'aucune entree'))
    cur = src
    tmp = dst.with_name('tmp-give-' + dst.name)    # hors du motif v*.sav des copies de travail de l'editeur
    if tmp.exists():
        tmp.unlink()
    try:
        if item not in owned:
            like = next((h for h in owned if kind((ov.get('%08x' % h) or ['', '', ''])[2]) == (typ, fit)), None)
            if like is None:
                raise SystemExit('aucun vetement %s possede par %s pour servir de modele (emplacement inconnu)' % (typ, a.who))
            run(ROOT / 'tools' / 'wardrobe.py', 'add-new', cur, tmp, '--inv', INV[a.who], '--like', '%08x' % like, '--item', '%08x' % item)
            cur = tmp
        if need_flag:
            run(ROOT / 'tools' / 'unlock_flag.py', cur, dst, '--name', g[2].lower(), '--value', '14')
        else:
            shutil.copyfile(cur, dst)
    finally:
        for f in (tmp, tmp.with_name(tmp.name + '.ECHEC')):
            if f.exists():
                f.unlink()
    print('OK : %s' % dst)


if __name__ == '__main__':
    main()
