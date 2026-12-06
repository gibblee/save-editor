"""Verification independante de travail/test/custom1 (tenues custom de Jason + tests Lucia + objets reserves + gants)."""
import sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent)); sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'repo' / 'engine'))
import money  # noqa: E402
from name_garments import joaat  # noqa: E402

A = 'travail/t5_2152/dec/sdimg_SAVEDATASARC0014/SARC0014'; B = 'travail/test/custom1/SARC0014'; REF = 'travail/test/unlock2/SARC0014'
G = 'garment_s01_'


def h(n):
    return '0x%08x' % joaat(G + n)


def load(p):
    e, s, *_ = money._load(Path(p).read_bytes())
    return {x[0]: json.loads(y) for x, y in zip(e, s)}, [x[0] for x in e]


a, oa = load(A); b, ob = load(B); ref, _ = load(REF)
err = []
changed = [x for x in oa if a[x] != b[x]]
if oa != ob:
    err.append('sections')
if set(changed) - {0xd3f59a5e, 0x6df5d2cf, 0x9653b39d}:
    err.append('sections en trop %s' % ['%08x' % x for x in changed])
if json.dumps(money.scan(Path(A).read_bytes()), sort_keys=True, default=str) != json.dumps(money.scan(Path(B).read_bytes()), sort_keys=True, default=str):
    err.append('argent')
J, L = '0x072b3ff4', '0xd058819f'
plan = {(J, '0x6d89bedc'): ('0x3f0a8196', [h(x) for x in ['helmettactical_mr1_003_001', 'maskstactical_mr1_001_001', 'armortorsomilitary_mr1_000_001', 'tshirtcrewneck_mr1_000_002',
                                                           'pantscargo_mr1_000_005', 'bootstactical_mr1_000_001', 'glovessports_mr1_001_002']]),
        (J, '0x880274e1'): ('0x47fa117d', [h(x) for x in ['fullbodyboilersuit_mr1_003_001', 'masksrespirator_mr1_000_001', 'gloveschemical_mr1_000_001', 'bootstactical_mr1_000_001']]),
        (J, '0x9c0b9d3b'): ('0xcb8e18a3', [h(x) for x in ['fullbodyscuba_mr1_000_001', 'masksdiving_mr1_002_001', 'shoesflipflops_mr1_000_025']]),
        (J, '0x9dc7a0b3'): ('0xc88b1a3d', [h(x) for x in ['fullbodysport_mr1_000_001', 'helmetmotor_mr1_002_001', 'shoessneakers_mr1_050_006']]),
        (J, '0xa1205245'): ('0xd8f4b594', [h(x) for x in ['costumeanimal_mr1_000_001', 'masksnovelty_mr1_074_001', 'shoessneakers_mr1_050_006']]),
        (J, '0xca6379ea'): ('0x8a69187e', [h(x) for x in ['masksnovelty_mr1_047_001', 'hoodiepullover_mr1_013_006', 'pantsjeans_mr1_045_035', 'shoessneakers_mr1_050_006', 'glovessports_mr1_001_002']]),
        (L, '0x563e915a'): ('0xdacdbec2', ['0x4f4a1246', '0x058d22f6', '0x8a3bf74e', '0xe4ff680d', '0xf4f941c2', '0x7df8abe8']),
        (L, '0x6d89bedc'): ('0x254153a8', ['0x4f4a1246', '0x058d22f6', '0x8a3bf74e', '0xa8a35568', '0xf4f941c2', '0x7df8abe8']),
        (L, '0x85cfe63f'): ('0x3f0a8196', ['0x4f4a1246', '0x058d22f6', '0x8a3bf74e', '0xf4f941c2', '0x7df8abe8']),
        (L, '0x880274e1'): ('0x47fa117d', ['0x4f4a1246', '0x058d22f6', '0x8a3bf74e', '0xf4f941c2', '0x7df8abe8', '0xa0bb721b']),
        (L, '0x9dc7a0b3'): ('0xcb8e18a3', ['0x4f4a1246', h('costumeanimal_mr1_004_100')]),
        (L, '0xa1205245'): ('0xc88b1a3d', ['0x4f4a1246', h('maskstactical_fr1_000_001')])}


def outfits(d):
    r = d[0x9653b39d]['$0x7a47cb05']['$0x9653b39d']; out = {}
    for ch in next(v for v in r.values() if isinstance(v, list)):
        sv = next((v for v in ch.values() if isinstance(v, list) and v and isinstance(v[0], dict) and '$0xfb5bb20d' in v[0]), [])
        for o in sv:
            out[(ch.get('$key'), o['$key'])] = o
    return out


oa_, ob_ = outfits(a), outfits(b)
ok = 0
for k in set(oa_) | set(ob_):
    if k in plan:
        nid, codes = plan[k]; o = ob_[k]
        got = [p['$0x65121749']['$data'] for p in o['$0xfb5bb20d']]; st = {p['$0x3eaddcd7']['$data'] for p in o['$0xfb5bb20d']}
        if got != codes or st != {'0x44e21c90'} or o['$0xce95106e']['$data'] != nid or oa_[k]['$0xfb5bb20d']:
            err.append('tenue %s %s incorrecte' % k)
        else:
            ok += 1
    elif oa_.get(k) != ob_.get(k):
        err.append('tenue hors plan modifiee %s %s' % k)
INVS, WARD, ITEMS = '$0x789bdd41', '$0x9098d12e', '$0xabb1e011'
GUID, PARENT, ITEM, SLOT, QTY, FLAG = '$0xb4bfeab1', '$0xc5730137', '$0xbe8e255c', '$0x12ae4287', '$0xe3fead7a', '$0x63b44f39'
col = lambda v: v['$data'] if isinstance(v, dict) and '$data' in v else v


def rows(inv):
    c = {k: col(v) for k, v in inv[WARD].items()}
    return [{k: c[k][i] for k in c} for i in range(len(c[GUID]))]


ia = a[0xd3f59a5e]['$0x7a47cb05']['$0xd3f59a5e'][INVS]; ib = b[0xd3f59a5e]['$0x7a47cb05']['$0xd3f59a5e'][INVS]
good = [r for r in rows(ref[0xd3f59a5e]['$0x7a47cb05']['$0xd3f59a5e'][INVS][1]) if r[ITEM] & 0xffffffff == joaat(G + 'maskssurgical_mr1_000_001')][0]
expect = {1: {joaat(G + 'fullbodyboilersuit_mr1_003_001'): joaat('slotid_wardrobe_lower_layer_02'), joaat(G + 'helmettactical_mr1_003_001'): joaat('slotid_wardrobe_helmet'),
              joaat(G + 'helmetmotor_mr1_002_001'): joaat('slotid_wardrobe_headwear_01'), joaat(G + 'glovessports_mr1_001_002'): joaat('slotid_wardrobe_gloves'),
              joaat(G + 'gloveschemical_mr1_000_001'): joaat('slotid_wardrobe_handwear')},
          0: {joaat(G + 'glovessports_fr1_001_001'): joaat('slotid_wardrobe_hands')}}
for n in range(len(ia)):
    if n not in (0, 1) and ia[n] != ib[n]:
        err.append('inv %d' % n)
for n in (0, 1):
    ga = {r[GUID] for r in rows(ia[n])}; rb = rows(ib[n]); new = [r for r in rb if r[GUID] not in ga]
    if {r[ITEM] & 0xffffffff for r in new} != set(expect[n]):
        err.append('inv %d lignes %s' % (n, ['%08x' % (r[ITEM] & 0xffffffff) for r in new]))
    for r in new:
        if set(r) != set(good) or r[FLAG] is not False or r[QTY] != 1:
            err.append('forme ligne %08x' % (r[ITEM] & 0xffffffff))
        if (r[SLOT] & 0xffffffff) != expect[n].get(r[ITEM] & 0xffffffff):
            err.append('emplacement %08x' % (r[ITEM] & 0xffffffff))
    old = {r[GUID]: r for r in rows(ia[n])}
    if any(r[GUID] in old and {k: v for k, v in r.items() if k != PARENT} != {k: v for k, v in old[r[GUID]].items() if k != PARENT} for r in rb):
        err.append('ligne existante modifiee inv %d' % n)
    r4 = [x >> 4 for x in col(ib[n][ITEMS]) if x & 15 == 4]
    if r4 != list(range(len(rb))):
        err.append('registre Items %d' % n)
    if len({r[GUID] for r in rb}) != len(rb):
        err.append('GUID double %d' % n)


def unl(d):
    o = {}
    for bb in (0x6df5d2cf, 0x7f587594):
        j = d[bb]['$0x7a47cb05']['$0x%08x' % bb]
        for hh, p in zip(j['$0xc17a88eb']['$data'], j['$0xd681b464']['$data']):
            o[(bb, hh & 0xffffffff)] = p
    return o


ua, ub = unl(a), unl(b); chg = [(k, ua[k], ub[k]) for k in ua if ua[k] != ub[k]]
wantf = {joaat(G + x) for x in ['helmettactical_mr1_003_001', 'helmetmotor_mr1_002_001', 'fullbodyboilersuit_mr1_003_001', 'glovessports_mr1_001_002', 'glovessports_fr1_001_001']}
if not {k[1] for k, _, _ in chg} <= wantf or any(v != 14 for _, _, v in chg) or any(ub.get((bb, w)) not in (None, 14) for w in wantf for bb in (0x6df5d2cf, 0x7f587594)):
    err.append('drapeaux %s' % chg)
print('CHECK 1 : tenues conformes %d/12 | sections %s | drapeaux changes %d | lignes garde-robe Jason %d Lucia %d'
      % (ok, ['%08x' % x for x in changed], len(chg), len(expect[1]), len(expect[0])))
print('  ->', 'OK, aucune anomalie' if not err else err)
sys.exit(1 if err else 0)
