"""Verification independante d'un pack de deblocage (checks 1 et 2), sans reutiliser le code d'ecriture.

1. Relecture : chaque objet de la liste est dans la garde-robe du bon inventaire (une seule fois), son drapeau Unlock
   vaut 14 s'il a une entree ; rien d'autre n'a change (sections, autres inventaires, tenues, argent, autres drapeaux).
2. Forme : chaque ligne ajoutee a exactement les memes colonnes et le meme type de valeurs que les lignes validees
   en jeu dans unlock2 (hazmat, masque chirurgical) ; drapeau porte = false, quantite = 1, parent = garde-robe ;
   registre Items coherent (une entree par ligne, triee).
Usage : python tools/check_pack.py <base> <pack> <ajoutes.txt> <copie_validee_unlock2>
"""
import json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'repo' / 'engine'))
import money  # noqa: E402
from name_garments import joaat  # noqa: E402

INVS, WARD, ITEMS, PARENTS = '$0x789bdd41', '$0x9098d12e', '$0xabb1e011', '$0xd558e4da'
GUID, PARENT, ITEM, SLOT, QTY, FLAG = '$0xb4bfeab1', '$0xc5730137', '$0xbe8e255c', '$0x12ae4287', '$0xe3fead7a', '$0x63b44f39'
UNL = (0x6df5d2cf, 0x7f587594)


def secs(path):
    e, s, *_ = money._load(Path(path).read_bytes())
    return {x[0]: json.loads(y) for x, y in zip(e, s)}, [x[0] for x in e]


def col(v):
    return v['$data'] if isinstance(v, dict) and '$data' in v else v


def rows(inv):
    w = inv[WARD]
    cols = {k: col(v) for k, v in w.items()}
    n = len(cols[GUID])
    return [{k: cols[k][i] for k in cols} for i in range(n)]


def unlock(d):
    out = {}
    for b in UNL:
        j = d[b]['$0x7a47cb05']['$0x%08x' % b]
        for h, p in zip(j['$0xc17a88eb']['$data'], j['$0xd681b464']['$data']):
            out[(b, h & 0xffffffff)] = p
    return out


def main():
    base, pack, lst, ref = sys.argv[1:5]
    A, oa = secs(base); B, ob = secs(pack); R, _ = secs(ref)
    err = []
    if oa != ob:
        err.append('liste des sections differente')
    changed = [h for h in oa if A[h] != B[h]]
    if set(changed) - {0xd3f59a5e, *UNL}:
        err.append('sections modifiees en trop : %s' % ['%08x' % h for h in changed])
    if json.dumps(money.scan(Path(base).read_bytes()), sort_keys=True, default=str) != json.dumps(money.scan(Path(pack).read_bytes()), sort_keys=True, default=str):
        err.append('argent modifie')
    want = [(l.split('\t')[0], int(l.split('\t')[1].split()[-1])) for l in Path(lst).read_text(encoding='utf-8').splitlines() if l.strip()]
    ia, ib = A[0xd3f59a5e]['$0x7a47cb05']['$0xd3f59a5e'][INVS], B[0xd3f59a5e]['$0x7a47cb05']['$0xd3f59a5e'][INVS]
    for n in range(len(ia)):
        if n not in (0, 1) and ia[n] != ib[n]:
            err.append('inv[%d] modifie' % n)
    # 1. presence et drapeaux
    ua, ub = unlock(A), unlock(B)
    wanted_h = {}
    for name, inv in want:
        h = joaat(name); wanted_h[h] = inv
        items = [r[ITEM] & 0xffffffff for r in rows(ib[inv])]
        if items.count(h) != 1:
            err.append('%s : %d fois dans inv[%d]' % (name, items.count(h), inv))
        for b in UNL:
            if (b, h) in ub and ub[(b, h)] != 14:
                err.append('%s : drapeau %08x = %s' % (name, b, ub[(b, h)]))
    for k in ua:
        if ua[k] != ub.get(k) and k[1] not in wanted_h:
            err.append('drapeau change pour un objet hors liste %08x' % k[1])
    # 2. forme des lignes ajoutees
    ref_rows = {r[ITEM] & 0xffffffff: r for r in rows(R[0xd3f59a5e]['$0x7a47cb05']['$0xd3f59a5e'][INVS][1])}
    good = [ref_rows[joaat(n)] for n in ('garment_s01_fullbodyboilersuit_mr1_003_001', 'garment_s01_maskssurgical_mr1_000_001')]
    keys, types = set(good[0]), {k: type(v) for k, v in good[0].items()}
    for inv in (0, 1):
        ra = {r[GUID] for r in rows(ia[inv])}
        rb = rows(ib[inv])
        newr = [r for r in rb if r[GUID] not in ra]
        exp = sum(1 for v in wanted_h.values() if v == inv)
        if len(newr) != exp:
            err.append('inv[%d] : %d lignes nouvelles, %d attendues' % (inv, len(newr), exp))
        par = {}
        for r in rows(ia[inv]):
            par[r[PARENT]] = par.get(r[PARENT], 0) + 1
        main_parent = max(par, key=par.get)
        for r in newr:
            if set(r) != keys:
                err.append('colonnes differentes %08x' % (r[ITEM] & 0xffffffff))
            if any(type(r[k]) != types[k] for k in keys if k in r):
                err.append('types differents %08x' % (r[ITEM] & 0xffffffff))
            if r[FLAG] is not False or r[QTY] != 1 or r[PARENT] != main_parent:
                err.append('valeurs inattendues %08x' % (r[ITEM] & 0xffffffff))
            if (r[ITEM] & 0xffffffff) not in wanted_h:
                err.append('ligne ajoutee hors liste %08x' % (r[ITEM] & 0xffffffff))
        guids = [r[GUID] for r in rb]
        if len(set(guids)) != len(guids):
            err.append('inv[%d] : GUID en double' % inv)
        it = col(ib[inv][ITEMS])
        rows4 = [x >> 4 for x in it if x & 15 == 4]
        if rows4 != list(range(len(rb))):
            err.append('inv[%d] : registre Items incoherent' % inv)
    print('objets verifies : %d (Jason %d, Lucia %d)' % (len(want), sum(1 for _, i in want if i == 1), sum(1 for _, i in want if i == 0)))
    print('sections changees :', ['%08x' % h for h in changed])
    print('RESULTAT :', 'OK, aucune anomalie' if not err else '%d ANOMALIE(S)' % len(err))
    for e in err[:30]:
        print('  -', e)
    sys.exit(1 if err else 0)


if __name__ == '__main__':
    main()
