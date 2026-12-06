"""Banc d'essai de codes de costumes : un code different par tenue enregistree d'un perso, sur une COPIE.

Dans chaque tenue (<= 15 pieces), les hauts, bas et sous-vetements sont retires et remplaces par UN code a tester.
Les autres pieces (chaussures, montre, lunettes...) restent, pour reconnaitre la tenue en jeu.
Avec --per N, chaque tenue recoit N codes (test groupe : si une tenue montre le costume, on recoupe ensuite).
Les tenues jumelles (memes pieces) recoivent les memes codes : le jeu n'en affiche qu'une.
Ecrit une fiche de correspondance (markdown) tenue -> codes.
Usage : python tools/bench_outfits.py <src> <dst> --owner charjason --codes nom1,nom2,... [--per N] --sheet fiche.md
"""
import argparse, json, shutil, subprocess, sys, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import jsav_edit as JE  # noqa: E402
import wardrobe as W  # noqa: E402
import outfits_todo as OT  # noqa: E402
import money  # noqa: E402
from name_garments import joaat  # noqa: E402

COVER = ('upper_layer', 'lower_layer', 'undergarments')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src'); ap.add_argument('dst')
    ap.add_argument('--owner', choices=sorted(JE.PERSO_KEY), required=True)
    ap.add_argument('--codes', required=True)
    ap.add_argument('--sheet', required=True)
    ap.add_argument('--per', type=int, default=1)
    a = ap.parse_args()
    if not 1 <= a.per <= 15:
        raise SystemExit('--per entre 1 et 15')
    codes = [c.strip() for c in a.codes.split(',') if c.strip()]
    if Path(a.dst).exists():
        raise SystemExit('destination existe deja')
    table = {}
    for line in (Path(__file__).parent.parent / 'hashdb' / 'garderobe_noms.tsv').read_text(encoding='utf-8').splitlines()[1:]:
        c = line.split('\t'); table[int(c[0])] = (c[2], c[3], c[5])
    ents, secs = JE.sections(a.src)
    root = json.loads(secs[money._sec(ents, JE.SEC_APP)])['$0x7a47cb05']['$0x9653b39d']
    ch = next(c for c in next(v for v in root.values() if isinstance(v, list)) if c.get('$key') == JE.PERSO_KEY[a.owner])
    saved = next(v for v in ch.values() if isinstance(v, list) and v and isinstance(v[0], dict) and JE.OUTFIT_PARTS in v[0])
    plan, groups, used = [], {}, 0
    for o in saved:
        parts = o.get(JE.OUTFIT_PARTS, [])
        if not 0 < len(parts) <= 15:
            continue
        ids = [int(p[JE.OUTFIT_GARMENT]['$data'], 16) for p in parts]
        remove = [u for u in ids if any(k in table.get(u, ('', '', ''))[2] for k in COVER)]
        keep = [u for u in ids if u not in remove]
        if not keep:                                    # rien pour reconnaitre la tenue : on la saute
            continue
        sig = tuple(ids)
        if sig in groups:                               # jumelle : memes codes que la premiere
            plan.append((o['$key'], remove, keep, groups[sig], True))
            continue
        if used >= len(codes):
            continue
        grp = codes[used:used + a.per]; used += len(grp)
        groups[sig] = grp
        plan.append((o['$key'], remove, keep, grp, False))
    if used < len(codes):
        print('ATTENTION : %d code(s) sans tenue (pas assez de tenues)' % (len(codes) - used))
    tmp = Path(tempfile.mkdtemp(prefix='bench'))
    cur = Path(a.src)
    for n, (key, remove, keep, grp, twin) in enumerate(plan):
        nxt = tmp / ('v%d' % n)
        args = [sys.executable, str(Path(__file__).parent / 'outfit_inject.py'), str(cur), str(nxt), '--owner', a.owner, '--outfit', key,
                '--add', ','.join('%08x' % joaat(c) for c in grp)] + (['--remove', ','.join('%08x' % u for u in remove)] if remove else [])
        p = subprocess.run(args, capture_output=True, text=True)
        if p.returncode != 0:
            raise SystemExit('echec sur %s : %s' % (key, (p.stdout + p.stderr).strip()[-300:]))
        cur = nxt
    shutil.copyfile(cur, a.dst)
    desc = lambda u: (table.get(u, ('', '', ''))[1] or OT.fr(table.get(u, ('', '', ''))[0], '') or '%08x' % u)
    lines = ['# Banc d\'essai des costumes (%s)' % a.owner, '', 'Pour chaque tenue : les pieces gardees (pour la reconnaitre en jeu) et le code teste a la place du haut et du bas.', '',
             '| # | Pieces gardees | Codes testes | Ce que tu vois |', '|---|---|---|---|']
    n = 0
    for key, remove, keep, grp, twin in plan:
        if twin:
            continue
        n += 1
        lines.append('| %d | %s | %s | |' % (n, ', '.join(desc(u) for u in keep), ', '.join('`%s`' % c.replace('garment_s01_', '') for c in grp)))
    Path(a.sheet).write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print('%d tenues modifiees (dont %d jumelles), %d codes, fiche : %s' % (len(plan), sum(p[4] for p in plan), used, a.sheet))
    for key, remove, keep, grp, twin in plan:
        print('  %s%s -> %s | gardees : %s' % (key, ' (jumelle)' if twin else '', grp[0].replace('garment_s01_', '') + ('..%s' % grp[-1][-3:] if len(grp) > 1 else ''), ', '.join(desc(u) for u in keep)[:90]))


if __name__ == '__main__':
    main()
