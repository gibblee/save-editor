"""Pack « tout debloquer » : pour chaque vetement donne, drapeau Unlock -> 14 (s'il existe) + ligne de garde-robe.

Methode validee en jeu le 30/11 (unlock2 : masque chirurgical + combi hazmat). mr1 -> Jason (inv 1), fr1 -> Lucia (inv 0).
Modele de ligne : un vetement possede du MEME TYPE dans le meme inventaire ; sinon un vetement possede du meme
emplacement (slot connu par hashdb/garderobe_noms.tsv) ; sinon l'objet est saute (liste affichee).
Usage : python tools/unlock_pack.py <src> <dst> --names fichier.txt   (un nom garment_s01_... par ligne)
"""
import argparse, json, re, shutil, subprocess, sys, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import wardrobe as W  # noqa: E402
import jsav_edit as JE  # noqa: E402
import money  # noqa: E402
from name_garments import joaat  # noqa: E402

INV = {'mr1': 1, 'fr1': 0}
# (prefixe du type voulu, prefixe du type modele) : familles qui partagent un emplacement d'apres garderobe_noms.tsv
FAMILY = [('masks', 'masks'), ('shades', 'shades'), ('shades', 'specs'), ('watch', 'watch'), ('tshirt', 'tshirt'),
          ('undies', 'undies'), ('helmet', 'hat'), ('hat', 'hat'), ('bracelet', 'bracelet'),
          ('fullbody', 'pantsjeans'), ('costume', 'pantsjeans')]   # combinaisons <- jean : valide en jeu (hazmat, 30/11) ; casque <- chapeau : suppose


def type_of(n):
    m = re.match(r'garment_s01_([a-z]+)_([mf]r1)_', n)
    return (m.group(1), m.group(2)) if m else (None, None)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src'); ap.add_argument('dst'); ap.add_argument('--names', required=True)
    a = ap.parse_args()
    if Path(a.dst).exists():
        raise SystemExit('destination existe deja')
    wanted = [l.strip() for l in Path(a.names).read_text(encoding='utf-8').splitlines() if l.strip().startswith('garment_s01_')]
    gn = {}
    for line in (W.ROOT / 'hashdb' / 'garderobe_noms.tsv').read_text(encoding='utf-8').splitlines()[1:]:
        c = line.split('\t')
        gn[int(c[0]) & 0xffffffff] = c[2]
    tmp = Path(tempfile.mkdtemp())
    cur = tmp / 'v0'
    shutil.copyfile(a.src, cur)
    # 1. drapeaux Unlock (ceux qui existent)
    p = subprocess.run([sys.executable, str(Path(__file__).parent / 'unlock_flag.py'), str(cur), str(tmp / 'u'), '--name', ','.join(wanted)],
                       capture_output=True, text=True)
    if p.returncode == 0:
        cur = tmp / 'u'
    flags = sum(1 for l in p.stdout.splitlines() if '-> 14' in l)
    # 2. lignes de garde-robe
    added, skipped, k, via = [], [], 0, []
    for n in wanted:
        t, fit = type_of(n)
        if fit not in INV:
            skipped.append((n, 'coupe inconnue')); continue
        inv = INV[fit]
        loaded = W.load(cur)
        rows = W.wardrobe(W.inventories(loaded[2][loaded[-1]])[inv]) or []
        h = joaat(n)
        if any(r[W.ITEM] & 0xffffffff == h for r in rows):
            skipped.append((n, 'deja possede')); continue
        same = [r for r in rows if type_of(gn.get(r[W.ITEM] & 0xffffffff, ''))[0] == t]
        if not same:                                   # repli : meme famille = meme emplacement (tables du jeu)
            fam = next((f for f in FAMILY if t.startswith(f[0])), None)
            if fam:
                same = [r for r in rows if (type_of(gn.get(r[W.ITEM] & 0xffffffff, ''))[0] or '').startswith(fam[1])]
                if same:
                    via.append((n, fam[1]))
        tpl = same[0] if same else None
        if tpl is None:
            skipped.append((n, 'aucun modele du meme type')); continue
        template = dict(tpl)
        template[W.ITEM] = h - (1 << 32) if tpl[W.ITEM] < 0 and h >= (1 << 31) else h
        nb, info = W.add_item(loaded[:6], inv, template)
        k += 1
        nxt = tmp / ('w%d' % k)
        nxt.write_bytes(nb)
        probs = W.verify(cur, nxt, inv, info)
        if probs:
            skipped.append((n, 'verification : ' + '; '.join(probs)[:80])); continue
        cur = nxt
        added.append((n, inv))
    # 3. controle global
    ea, sa = JE.sections(a.src); eb, sb = JE.sections(str(cur))
    changed = ['%08x' % e[0] for e, x, y in zip(ea, sa, sb) if x != y]
    if [e[0] for e in ea] != [e[0] for e in eb] or set(changed) - {'d3f59a5e', '6df5d2cf', '7f587594'}:
        raise SystemExit('ECHEC : sections inattendues %s' % changed)
    for x in sb:
        json.loads(x)
    if json.dumps(money.scan(Path(a.src).read_bytes()), sort_keys=True, default=str) != json.dumps(money.scan(cur.read_bytes()), sort_keys=True, default=str):
        raise SystemExit('ECHEC : argent modifie')
    shutil.copyfile(cur, a.dst)
    print('drapeaux Unlock -> 14 : %d | ajoutes a la garde-robe : %d (Jason %d, Lucia %d) | sautes : %d | sections : %s'
          % (flags, len(added), sum(1 for _, i in added if i == 1), sum(1 for _, i in added if i == 0), len(skipped), changed))
    for n, why in skipped:
        print('  saute %s : %s' % (n.replace('garment_s01_', ''), why))
    for n, f in via:
        print('  modele de famille %s pour %s' % (f, n.replace('garment_s01_', '')))
    Path(a.dst).with_suffix('.ajoutes.txt').write_text('\n'.join('%s\tinv %d' % x for x in added) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
