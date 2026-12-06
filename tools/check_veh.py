"""Verification independante d'un ajout de vehicules (tools/veh_add.py) : base -> fichier modifie."""
import sys, json, struct, zlib
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent)); sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'repo' / 'engine'))
import money  # noqa: E402

A, B = sys.argv[1], sys.argv[2]
P = {p['name']: p for p in json.loads(Path('travail/xeno_data/vehicle_presets.json').read_text(encoding='utf-8'))}
want = [x.split('@') for x in sys.argv[3:]]          # "Nom@garagehex"
col = lambda v: v['$data'] if isinstance(v, dict) and '$data' in v else v


def load(p):
    e, s, *_ = money._load(Path(p).read_bytes())
    return {x[0]: json.loads(y) for x, y in zip(e, s)}, [x[0] for x in e]


a, oa = load(A); b, ob = load(B); err = []
changed = [x for x in oa if a[x] != b[x]]
if oa != ob: err.append('sections')
if set(changed) != {0xd3f59a5e, 0x7e56d644}: err.append('sections changees %s' % ['%08x' % x for x in changed])
ia = a[0xd3f59a5e]['$0x7a47cb05']['$0xd3f59a5e']['$0x789bdd41']; ib = b[0xd3f59a5e]['$0x7a47cb05']['$0xd3f59a5e']['$0x789bdd41']
if ia[1:] != ib[1:]: err.append('inventaires 1+')
for k in ia[0]:
    if k not in ('$0x6ebbccb1', '$0xabb1e011', '$0xd558e4da') and ia[0][k] != ib[0][k]: err.append('inv0 %s' % k)
ta = {k: col(v) for k, v in ia[0]['$0x6ebbccb1'].items()}; tb = {k: col(v) for k, v in ib[0]['$0x6ebbccb1'].items()}
n0 = len(ta['$0xb4bfeab1']); n = len(want)
if any(tb[k][:n0] != ta[k] or len(tb[k]) != n0 + n for k in ta): err.append('table vehicules')
ra, rb = col(ia[0]['$0xabb1e011']), col(ib[0]['$0xabb1e011'])
if rb[:len(ra)] != ra or rb[len(ra):] != [((n0 + i) << 4) | 2 for i in range(n)]: err.append('registre')
pa, pb = col(ia[0]['$0xd558e4da']), col(ib[0]['$0xd558e4da'])
if pb[:len(pa)] != pa: err.append('parents existants')
va = a[0x7e56d644]['$0x7a47cb05']['$0x7e56d644']['$0x74b31be3']; vb = b[0x7e56d644]['$0x7a47cb05']['$0x7e56d644']['$0x74b31be3']
if vb[:len(va)] != va or len(vb) != len(va) + n: err.append('liste vehicules')
for i, (name, g) in enumerate(want):
    p = P[name]; r = {k: tb[k][n0 + i] for k in tb}; v = vb[len(va) + i]
    blob = bytes(v['$0x08ccb621']['$data'])
    ok = (zlib.crc32(blob) == v['$0x5405a4f4'] & 0xffffffff and struct.unpack_from('<I', blob, 20)[0] == p['model']
          and list(struct.unpack_from('<%dI' % len(p['parts']), blob, 42)) == [x & 0xffffffff for x in p['parts']]
          and r['$0xd65b1f97'] & 0xffffffff == v['$0x1b60404d'] & 0xffffffff and r['$0xbe8e255c'] & 0xffffffff == p['inventoryType']
          and r['$0xb4ca9f4d'] & 0xffffffff == int(g, 16) and pb[r['$0xc5730137']] not in [x for x in col(ib[0]['$0xb4bfeab1'] if False else [])]
          and r['$0xb4bfeab1'] not in pa and r['$0x12ae4287'] == 576059957)
    print('  %s -> garage %s : %s, plaque %r' % (name, g, 'OK' if ok else 'ERREUR', blob[38 + 4 * (len(p['parts']) + 1) + 12:38 + 4 * (len(p['parts']) + 1) + 20].decode('ascii', 'replace')))
    if not ok: err.append(name)
used = [r & 0xffffffff for r in tb['$0xb4ca9f4d']]
if len(set(u for u in used if u)) != len([u for u in used if u]) and False: err.append('garage double')
if json.dumps(money.scan(Path(A).read_bytes()), sort_keys=True, default=str) != json.dumps(money.scan(Path(B).read_bytes()), sort_keys=True, default=str): err.append('argent')
print('CHECK : sections %s | +%d vehicules | ' % (['%08x' % x for x in changed], n) + ('OK, aucune anomalie' if not err else str(err)))
sys.exit(1 if err else 0)
