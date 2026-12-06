"""Debloque les vetements caches de la garde-robe (blocs Unlock 6df5d2cf / 7f587594), sur une COPIE de la cible.

Pour chaque vetement de la garde-robe dont le drapeau vaut 0 (non obtenu = cache en jeu) :
  - --from <donneuse> : prend la valeur de la donneuse (14, 15... : valeurs ecrites par le jeu) si elle est non nulle ;
  - --fill N          : sinon met N (14 = valeur validee en jeu le 30/11, tools/unlock_pack.py).
Rien n'est jamais baisse, aucune entree n'est ajoutee ni retiree ; les deblocages d'histoire (hors garde-robe) ne sont
pas touches. Les vetements sans entree Unlock ne peuvent pas etre debloques ici (seulement comptes).
02/12 : 1 052 objets de la garde-robe etaient a 0 dans la save envoyee alors que la save 100 % les avait debloques.
Usage : python tools/unlock_copy.py <src> <dst> [--from <donneuse>] [--fill 14] [--who jason,lucia]
"""
import argparse, collections, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import wardrobe as W  # noqa: E402
import money  # noqa: E402
import jsav_edit as JE  # noqa: E402

UNL = (0x6df5d2cf, 0x7f587594)
HS, PS = '$0xc17a88eb', '$0xd681b464'
INV = {'lucia': 0, 'jason': 1}


def block(secs, ents, bb):
    j = json.loads(secs[money._sec(ents, bb)])['$0x7a47cb05']['$0x%08x' % bb]
    return [h & 0xffffffff for h in j[HS]['$data']], j[PS]['$data']


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src'); ap.add_argument('dst'); ap.add_argument('--from', dest='donor')
    ap.add_argument('--fill', type=int, choices=[14]); ap.add_argument('--who', default='lucia,jason')
    a = ap.parse_args()
    if not (a.donor or a.fill):
        raise SystemExit('il faut --from et/ou --fill')
    if Path(a.dst).exists():
        raise SystemExit('destination existe deja')
    who = [w for w in a.who.split(',') if w in INV]
    if not who:
        raise SystemExit('--who : jason et/ou lucia')
    ents, secs, gaps, head, tail = money._load(Path(a.src).read_bytes())
    dents, dsecs = (money._load(Path(a.donor).read_bytes())[:2]) if a.donor else (None, None)
    # 02/12 : seulement les objets de la garde-robe (vetements) de la cible ; les blocs Unlock contiennent aussi des
    # deblocages d'histoire (triches, etc.) qu'on ne recopie pas
    invs = W.inventories(secs[money._sec(ents, money.SEC_INV)])
    ward = {r[W.ITEM] & 0xffffffff for w in who for r in (W.wardrobe(invs[INV[w]]) or [])}
    total, absent, vals_set = 0, 0, collections.Counter()
    listed = set()
    for bb in UNL:
        donor = {}
        if a.donor:
            dh, dp = block(dsecs, dents, bb)
            donor = {h: p for h, p in zip(dh, dp) if p and h in ward}
        hs, ps = block(secs, ents, bb)
        listed |= set(hs)
        absent += sum(1 for h in donor if h not in set(hs))
        idx = [(k, donor.get(h) or a.fill) for k, h in enumerate(hs) if ps[k] == 0 and h in ward and (donor.get(h) or a.fill)]
        if not idx:
            continue
        i = money._sec(ents, bb); t = secs[i]
        root = W.members(t, 0)['$0x7a47cb05'][0]; blk = W.members(t, root)['$0x%08x' % bb][0]
        vs = W.members(t, blk)[PS][0]
        el = W.elements(t, W.array_span(t, vs))
        vals = [t[s:e] for s, e in el]
        for k, v in idx:
            vals[k] = str(int(v)).encode(); vals_set[int(v)] += 1
        secs[i] = W.list_replace_all(t, vs, vals)
        json.loads(secs[i])                       # la section doit rester du JSON valide
        total += len(idx)
    if not total:
        raise SystemExit('aucun drapeau a changer : tout est deja debloque')
    whole = Path(a.src).read_bytes()
    out = money._rebuild(head, [list(e) for e in ents], secs, gaps, tail, len(whole))
    # seules les sections Unlock doivent changer
    s0 = money._load(whole)[1]; e1, s1, *_ = money._load(out)
    autres = ['%08x' % ents[k][0] for k, (x, y) in enumerate(zip(s0, s1)) if x != y and ents[k][0] not in UNL]
    if autres:
        raise SystemExit('sections inattendues modifiees : %s' % autres)
    # relecture : aucun drapeau baisse, plus de 0 la ou on devait ecrire, rien hors garde-robe change
    e2, s2, *_ = money._load(out)
    for bb in UNL:
        h0, p0 = block(s0, ents, bb); h2, p2 = block(s2, e2, bb)
        if h0 != h2:
            raise SystemExit('relecture : liste des objets changee dans %08x' % bb)
        for h, x, y in zip(h0, p0, p2):
            if x != y and (x != 0 or h not in ward):
                raise SystemExit('relecture : drapeau inattendu %08x dans %08x (%s -> %s)' % (h, bb, x, y))
            if a.fill and h in ward and y == 0:
                raise SystemExit('relecture : %08x encore a 0 dans %08x' % (h, bb))
    Path(a.dst).write_bytes(out)
    print('drapeaux changes : %d (valeurs %s) ; vetements sans entree Unlock (non debloquables ici) : %d ;'
          ' debloques chez la donneuse mais absents de la liste : %d' % (total, dict(vals_set), len(ward - listed), absent))
    print('OK : %s' % a.dst)


if __name__ == '__main__':
    main()
