"""Verification independante de travail/test/custom2 (emplacements remplis + tests gants/cagoules/chirurgical dans les tenues toutes faites)."""
import sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent)); sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'repo' / 'engine'))
import money  # noqa: E402
from name_garments import joaat  # noqa: E402

A = 'travail/t6_2217/dec/sdimg_SAVEDATASARC0014/SARC0014'
B = sys.argv[1] if len(sys.argv) > 1 else 'travail/test/custom2/SARC0014'
D = Path('travail/test/custom2')
G, BASE = 'garment_s01_', '0x44e21c90'
J, L = '0x072b3ff4', '0xd058819f'
PARTS, GAR, NAME = '$0xfb5bb20d', '$0x65121749', '$0xce95106e'


def h(n):
    return '0x%08x' % (int(n, 16) if len(n) == 8 and all(c in '0123456789abcdef' for c in n) else joaat(n))


def load(p):
    e, s, *_ = money._load(Path(p).read_bytes())
    return {x[0]: json.loads(y) for x, y in zip(e, s)}, [x[0] for x in e]


a, oa = load(A); b, ob = load(B)
err = []
changed = [x for x in oa if a[x] != b[x]]
if oa != ob:
    err.append('sections')
if set(changed) - {0xd3f59a5e, 0x6df5d2cf, 0x9653b39d}:
    err.append('sections en trop %s' % ['%08x' % x for x in changed])
if json.dumps(money.scan(Path(A).read_bytes()), sort_keys=True, default=str) != json.dumps(money.scan(Path(B).read_bytes()), sort_keys=True, default=str):
    err.append('argent')

plan = json.loads((D / 'plan.json').read_text(encoding='utf-8'))
full = {}  # tenue -> liste exacte attendue
for k, _, items in plan['jason']:
    full[(J, k)] = [h(i) for i in items]
for k, _, codes in plan['lucia']:
    full[(L, k)] = [h(c) for c in codes]
extra = {(J, k): [h(G + g), h(G + m)] for k, g, m in json.loads((D / 'tests_premades.json').read_text(encoding='utf-8'))}


def outfits(d):
    r = d[0x9653b39d]['$0x7a47cb05']['$0x9653b39d']; out = {}
    for ch in next(v for v in r.values() if isinstance(v, list)):
        sv = next((v for v in ch.values() if isinstance(v, list) and v and isinstance(v[0], dict) and PARTS in v[0]), [])
        for o in sv:
            out[(ch.get('$key'), o['$key'])] = o
    return out


A_, B_ = outfits(a), outfits(b)
nfull = nextra = 0
if set(A_) != set(B_):
    err.append('liste des tenues changee')
for k in A_:
    oa_, ob_ = A_[k], B_.get(k, {})
    rest_a = {x: y for x, y in oa_.items() if x != PARTS}; rest_b = {x: y for x, y in ob_.items() if x != PARTS}
    if k in full or k in extra:
        if rest_a != rest_b:
            err.append('tenue %s %s : champs hors pieces modifies (nom ?)' % k)
        got = ob_[PARTS]
        if k in full:
            if not oa_[PARTS] or int(oa_[NAME]['$data'], 16) == 0:
                err.append('tenue %s %s : pas un emplacement cree en jeu' % k)
            if [p[GAR]['$data'] for p in got] != full[k] or any(p['$0x3eaddcd7']['$data'] != BASE for p in got):
                err.append('tenue %s %s incorrecte' % k)
            else:
                nfull += 1
        else:
            if int(oa_[NAME]['$data'], 16) != 0:
                err.append('tenue %s %s : pas une tenue toute faite' % k)
            if got[:-2] != oa_[PARTS] or [p[GAR]['$data'] for p in got[-2:]] != extra[k] or any(p['$0x3eaddcd7']['$data'] != BASE for p in got[-2:]):
                err.append('tenue toute faite %s %s incorrecte' % k)
            else:
                nextra += 1
    elif oa_ != ob_:
        err.append('TENUE NORMALE MODIFIEE %s %s' % k)

INVS, WARD, ITEMS = '$0x789bdd41', '$0x9098d12e', '$0xabb1e011'
GUID, PARENT, ITEM, QTY, FLAG = '$0xb4bfeab1', '$0xc5730137', '$0xbe8e255c', '$0xe3fead7a', '$0x63b44f39'
col = lambda v: v['$data'] if isinstance(v, dict) and '$data' in v else v


def rows(inv):
    c = {k: col(v) for k, v in inv[WARD].items()}
    return [{k: c[k][i] for k in c} for i in range(len(c[GUID]))]


ia = a[0xd3f59a5e]['$0x7a47cb05']['$0xd3f59a5e'][INVS]; ib = b[0xd3f59a5e]['$0x7a47cb05']['$0xd3f59a5e'][INVS]
RES = {joaat(G + x) for x in ['fullbodyboilersuit_mr1_003_001', 'helmettactical_mr1_003_001', 'helmetmotor_mr1_002_001']}
for n in range(len(ia)):
    if n != 1 and ia[n] != ib[n]:
        err.append('inv %d modifie' % n)
ra, rb = rows(ia[1]), rows(ib[1]); ga = {r[GUID] for r in ra}; new = [r for r in rb if r[GUID] not in ga]
owned_a = {r[ITEM] & 0xffffffff for r in ra}
if {r[ITEM] & 0xffffffff for r in new} != RES - owned_a or len(new) != len(RES - owned_a):
    err.append('lignes ajoutees %s' % ['%08x' % (r[ITEM] & 0xffffffff) for r in new])
for r in new:
    if set(r) != set(ra[0]) or r[FLAG] is not False or r[QTY] != 1:
        err.append('forme ligne %08x' % (r[ITEM] & 0xffffffff))
old = {r[GUID]: r for r in ra}
if len(rb) != len(ra) + len(new) or any(r[GUID] in old and {k: v for k, v in r.items() if k != PARENT} != {k: v for k, v in old[r[GUID]].items() if k != PARENT} for r in rb):
    err.append('ligne existante modifiee/supprimee')
if [x >> 4 for x in col(ib[1][ITEMS]) if x & 15 == 4] != list(range(len(rb))):
    err.append('registre Items')
if len({r[GUID] for r in rb}) != len(rb):
    err.append('GUID double')


def unl(d):
    o = {}
    for bb in (0x6df5d2cf, 0x7f587594):
        j = d[bb]['$0x7a47cb05']['$0x%08x' % bb]
        for hh, p in zip(j['$0xc17a88eb']['$data'], j['$0xd681b464']['$data']):
            o[(bb, hh & 0xffffffff)] = p
    return o


ua, ub = unl(a), unl(b); chg = [(k, ua.get(k), ub.get(k)) for k in set(ua) | set(ub) if ua.get(k) != ub.get(k)]
if not {k[1] for k, _, _ in chg} <= RES or any(v != 14 for _, _, v in chg) or any(ub.get((bb, w)) not in (None, 14) for w in RES for bb in (0x6df5d2cf, 0x7f587594)):
    err.append('drapeaux %s' % chg)
print('CHECK 1 : emplacements %d/%d | toutes faites %d/%d | sections %s | drapeaux changes %d | lignes ajoutees %d'
      % (nfull, len(full), nextra, len(extra), ['%08x' % x for x in changed], len(chg), len(new)))
print('  ->', 'OK, aucune anomalie' if not err else err)
sys.exit(1 if err else 0)
