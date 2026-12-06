"""Construit hashdb/ov_names.json : noms affiches en jeu, depuis l'export OpenVI-CE (copie dans travail/).

Lu en donnees seulement. Trois tables :
  items  : id d'objet (hash du nom GARMENT_/WEAPON.../VEHICLEMOD_...) -> [texte affiche, variante, nom interne, famille]
  vparts : mot de piece d'un vehicule dans la save = joaat(nom sans « VEHICLEMOD_ ») -> [texte affiche, nom interne en minuscules,
           categorie du catalogue (meme categorie = pieces interchangeables : jantes, plaques, phares...)]
  vprefix: prefixes de modele (GANADO, BISON4...) : une piece qui commence par un autre modele ne va pas sur ce vehicule
  vmodels: joaat(modele) -> nom affiche du vehicule (VEHICLESPEC_<MODELE>_BASE_SPEC_ITEM)
Usage : python tools/ov_index.py [dossier_export]   (defaut : travail/openvice_xbox_0212)
"""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).parent))
from name_garments import joaat  # noqa: E402


def txt(x):
    t = (x or {}).get('text') or '' if isinstance(x, dict) else ''
    return re.sub(r'~[a-z_]+~', '', t).strip()          # balises de mise en forme du jeu (~case_lower~...)


def main():
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'travail' / 'openvice_xbox_0212'
    cat = src / 'catalogs'
    idx = json.loads((cat / 'index.json').read_text(encoding='utf-8'))
    items, vparts, vmodels, prefixes = {}, {}, {}, set()
    for f in sorted(cat.glob('*.json')):
        if f.name == 'index.json':
            continue
        fam = f.stem.split('_', 1)[-1]
        for it in json.loads(f.read_text(encoding='utf-8'))['items']:
            nm = it.get('name') or ''
            d, v = txt(it.get('display')), txt(it.get('variant'))
            items['%08x' % int(it['id'], 16)] = [d, v, nm, fam]
            if nm.startswith('VEHICLEMOD_'):
                vparts['%08x' % joaat(nm[11:])] = [d, nm[11:].lower(), it.get('category') or '']
            if nm.startswith('VEHICLESPEC_') and nm.endswith('_BASE_SPEC_ITEM') and d:
                vmodels['%08x' % joaat(nm[12:-15])] = d
            if nm.startswith('VEHICLESPEC_') and nm.endswith('_BASE_SPEC_ITEM'):
                prefixes.add(nm[12:-15].lower())
    out = {'source': str(src.name), 'platform': idx.get('platform'), 'generated': idx.get('generated'),
           'items': items, 'vparts': vparts, 'vmodels': vmodels, 'vprefix': sorted(prefixes)}
    dst = ROOT / 'hashdb' / 'ov_names.json'
    dst.write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print('items %d (avec texte %d), pieces vehicule %d, modeles %d -> %s' % (
        len(items), sum(1 for x in items.values() if x[0]), len(vparts), len(vmodels), dst))


if __name__ == '__main__':
    main()
