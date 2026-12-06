import json, struct, sys, collections
from pathlib import Path
ROOT = Path.cwd(); sys.path.insert(0, str(ROOT/'tools')); sys.path.insert(0, str(ROOT/'repo'/'engine'))
import money, wardrobe as W
OV = ROOT/'travail/openvice_xbox_0212/catalogs'
def joaat(s):
    h = 0
    for c in s.lower().encode():
        h = (h + c) & 0xffffffff; h = (h + (h << 10)) & 0xffffffff; h ^= h >> 6
    h = (h + (h << 3)) & 0xffffffff; h ^= h >> 11; h = (h + (h << 15)) & 0xffffffff; return h
ids, assets = {}, {}
for f in OV.glob('*.json'):
    if f.name == 'index.json': continue
    for it in json.load(open(f, encoding='utf-8'))['items']:
        d = (it.get('display') or {}).get('text'); v = (it.get('variant') or {}).get('text')
        ids[int(it['id'], 16)] = (f.stem, it['name'], d, v)
        a = it.get('asset')
        if isinstance(a, dict): a = a['hash']
        if a: assets[int(a, 16)] = (f.stem, it['name'], d, v)
# sanity: id == joaat(name)?
ok = sum(1 for k, x in ids.items() if x[1] and joaat(x[1]) == k); print('id==joaat(name):', ok, '/', len(ids))
sav = Path(sys.argv[1]); b = sav.read_bytes()
ents, secs, *_ = money._load(b)
invs = W.inventories(secs[money._sec(ents, money.SEC_INV)])
for n, inv in enumerate(invs[:3]):
    rows = W.wardrobe(inv) or []
    its = {r[W.ITEM] & 0xffffffff for r in rows}
    hit = [i for i in its if i in ids]
    print('inv', n, 'wardrobe', len(its), 'nommes', len(hit), 'familles', collections.Counter(ids[i][0] for i in hit).most_common(4))
    miss = [i for i in its if i not in ids][:8]; print('  absents ex:', ['%08x' % i for i in miss])
# vehicles
vs = json.loads(secs[money._sec(ents, 0x7e56d644)])['$0x7a47cb05']['$0x7e56d644']['$0x74b31be3']
words = collections.Counter(); models = set()
for v in vs:
    blob = bytes(v['$0x08ccb621']['$data']); models.add(struct.unpack_from('<I', blob, 20)[0])
    n = struct.unpack_from('<I', blob, 38)[0]
    words.update(struct.unpack_from('<%dI' % n, blob, 42))
print('vehicules', len(vs), 'mots distincts', len(words))
for name, tab in (('ids', ids), ('assets', assets)):
    print(' mots trouves dans', name, sum(1 for w in words if w in tab))
print(' modeles dans assets', sum(1 for m in models if m in assets), '/', len(models), ' dans ids', sum(1 for m in models if m in ids))
cands = {}
for k, x in ids.items():
    if x[1]: cands[joaat(x[1].lower().replace('vehiclemod_', ''))] = x
print(' mots = joaat(nom sans VEHICLEMOD_):', sum(1 for w in words if w in cands))
