"""03/12 : couleurs d'un vehicule dans une COPIE de save JSAV dechiffree. PAS TESTE EN JEU.

Releve (64 saves, noms OpenVI-CE) : les couleurs ne sont pas dans le blob du vehicule mais dans l'inventaire 0, table principale
$0xfc8f2620, comme objets VEHICLEMOD ranges sous le vehicule (colonne parent = index du GUID du vehicule dans $0xd558e4da).
Un seul objet par famille et par vehicule ; son emplacement ($0x12ae4287) depend du vehicule et reste tel quel.
  body      VEHICLEMOD_CMN_MF_PREMIX_<couleur>                   (couleur de carrosserie, 254 noms)
  finish    VEHICLEMOD_CMN_MF_PREMIX_TYPE_<finition>             (finition : gloss, flip...)
  interior  VEHICLEMOD_CMN_MF_INT_COLOURWAY_<couleur>            (habitacle)
  stitching VEHICLEMOD_CMN_RESPRAY_INT_STITCHING_COLOUR_<couleur> (coutures)
  wheel     VEHICLEMOD_CMN_MF_WHEEL_COLWAY_<couleur>             (jantes)
Seul l'objet de la ligne change ; ecriture et verification par jsav_edit.run (argent inchange, relecture).

  veh_paint.py <src> <dst> --vid 0x1234abcd --part body --to 0x5c1a7f0e
  veh_paint.py show <fichier>
"""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import jsav_edit as JE  # noqa: E402
from jsav_edit import money, W  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
FAM = {'body': 'VEHICLEMOD_CMN_MF_PREMIX_', 'finish': 'VEHICLEMOD_CMN_MF_PREMIX_TYPE_', 'interior': 'VEHICLEMOD_CMN_MF_INT_COLOURWAY_',
       'stitching': 'VEHICLEMOD_CMN_RESPRAY_INT_STITCHING_COLOUR_', 'wheel': 'VEHICLEMOD_CMN_MF_WHEEL_COLWAY_'}
INV_PATH = ['$0x7a47cb05', '$0xd3f59a5e', '$0x789bdd41', 0]
MAIN, VTAB, VID, PARENTS = '$0xfc8f2620', '$0x6ebbccb1', '$0xd65b1f97', '$0xd558e4da'
K_GUID, K_PARENT, K_ITEM = '$0xb4bfeab1', '$0xc5730137', '$0xbe8e255c'


def ov():
    return json.loads((ROOT / 'hashdb' / 'ov_names.json').read_text(encoding='utf-8'))['items']


def family(name):
    if name.startswith(FAM['finish']):
        return 'finish'
    return next((k for k, p in FAM.items() if k != 'finish' and name.startswith(p)), None)


def catalog():
    """{partie: [(hex, titre)]} depuis les noms OpenVI-CE."""
    out = {k: [] for k in FAM}
    for h, v in ov().items():
        k = family(v[2])
        if k:
            out[k].append((h, v[0] or v[2][len(FAM[k]):].replace('_', ' ').title()))
    return {k: sorted(v, key=lambda x: x[1].lower()) for k, v in out.items()}


def paints(f):
    """{vid hex: {partie: {'row', 'hex', 'name'}}} pour l'inventaire 0."""
    ents, secs = JE.sections(f)
    inv = json.loads(secs[money._sec(ents, JE.SEC_INV)])['$0x7a47cb05']['$0xd3f59a5e']['$0x789bdd41'][0]
    names = ov()
    vt, t = inv[VTAB], inv[MAIN]
    vg, vv = W.data(vt[K_GUID]), W.data(vt[VID])
    parents = W.data(inv[PARENTS])
    pidx = {g: i for i, g in enumerate(parents)}
    by_parent = {}
    for r, (p, h) in enumerate(zip(W.data(t[K_PARENT]), W.data(t[K_ITEM]))):
        nm = (names.get('%08x' % (h & 0xffffffff)) or ['', '', ''])[2]
        k = family(nm)
        if k:
            by_parent.setdefault(p, {}).setdefault(k, []).append({'row': r, 'hex': '%08x' % (h & 0xffffffff), 'name': nm})
    out = {}
    for g, vid in zip(vg, vv):
        fams = by_parent.get(pidx.get(g, -1), {})
        out['%08x' % (vid & 0xffffffff)] = {k: v[0] for k, v in fams.items() if len(v) == 1}
    return out


def main():
    if len(sys.argv) == 3 and sys.argv[1] == 'show':
        print(json.dumps(paints(sys.argv[2]), indent=1))
        return
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('src'); ap.add_argument('dst')
    ap.add_argument('--vid', required=True); ap.add_argument('--part', choices=sorted(FAM), required=True); ap.add_argument('--to', required=True)
    a = ap.parse_args()
    vid = '%08x' % (int(a.vid, 16) & 0xffffffff)
    to = '%08x' % (int(a.to, 16) & 0xffffffff)
    names = ov()
    if to not in names or family(names[to][2]) != a.part:
        raise SystemExit('ECHEC : %s n\'est pas une couleur connue de la famille %s' % (to, a.part))
    cur = paints(a.src).get(vid)
    if cur is None:
        raise SystemExit('ECHEC : vehicule %s absent de l\'inventaire 0' % vid)
    if a.part not in cur:
        raise SystemExit('ECHEC : le vehicule %s n\'a pas d\'objet %s (rien a remplacer)' % (vid, a.part))
    slot = cur[a.part]
    if slot['hex'] == to:
        raise SystemExit('ECHEC : deja cette couleur')
    path = INV_PATH + [MAIN, K_ITEM, slot['row']]
    v = int(to, 16)                       # colonne des objets en non signe (verifie : min > 0, max > 2^31)
    print('vehicule %s, %s : %s -> %s (ligne %d)' % (vid, a.part, slot['name'], names[to][2], slot['row']))
    JE.run(a.src, a.dst, [(JE.SEC_INV, path, str(v).encode())], {(JE.SEC_INV, tuple(path)): v})


if __name__ == '__main__':
    main()
