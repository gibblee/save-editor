"""03/12 : ajoute une piece a un vehicule gare qui n'en a pas dans cet emplacement (car editor).

Passe par le chemin « upgrades » de Save Garage (repo/vendor/save-garage, GPL v3), celui qui ajoute turbo /
transmission / nitro et qui est teste sur PS5 : une ligne d'inventaire `vehiclemod_<piece>` sous le vehicule, dans
l'emplacement `slotid_vmod_<modele>_base_<emplacement>`, et le mot joaat(<piece>) ajoute a la liste du bloc du vehicule
(longueurs, nombre de mots et CRC recalcules et verifies par Save Garage). Pas teste en jeu pour les autres pieces.

Usage : python tools/veh_addpart.py <src> <dst> --vid 0x1234abcd --part stanier55_bumf_01 --slot bumper_f
"""
import argparse
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SG = HERE.parent / 'repo' / 'vendor' / 'save-garage' / 'engine'
sys.path = [p for p in sys.path if Path(p or '.').resolve() not in (HERE, HERE.parent / 'repo' / 'engine')]
sys.path.insert(0, str(SG))
ORIG = Path.cwd()
os.chdir(str(SG))
import garage, savedit  # noqa: E402  (ceux de Save Garage)
J = garage.J


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src'); ap.add_argument('dst')
    ap.add_argument('--vid', required=True); ap.add_argument('--part', required=True); ap.add_argument('--slot', required=True)
    a = ap.parse_args()
    src, dst = (ORIG / a.src), (ORIG / a.dst)
    part = a.part.lower().removeprefix('vehiclemod_')
    if not part.replace('_', '').isalnum() or not a.slot.replace('_', '').isalnum():
        raise SystemExit('ECHEC : nom de piece ou d\'emplacement invalide')
    garage.UPGRADES['part'] = {'label': part, 'slot': a.slot.lower(), 'category': 'Part', 'detail': '',
                               'item': J('vehiclemod_' + part) & 0xffffffff, 'word': J(part) & 0xffffffff}
    garage.UPGRADE_ORDER = tuple(garage.UPGRADE_ORDER) + ('part',)
    b = src.read_bytes()
    vid = '%08x' % (int(a.vid, 16) & 0xffffffff)
    try:
        nb, log = savedit.apply(b, {'garage': {'add': [], 'upgrades': [{'key': vid, 'add': ['part']}]}})
    except Exception as e:
        msg = str(e) or type(e).__name__
        hint = {'read_only': 'ce vehicule n\'est pas gare dans un garage (ou son bloc n\'a pas la forme attendue)',
                'slot_in_use': 'une autre piece occupe deja cet emplacement', 'stale_item': 'vehicule introuvable'}.get(msg, '')
        raise SystemExit('ECHEC : %s %s' % (msg, hint))
    if nb == b:
        raise SystemExit('ECHEC : rien n\'a change (piece deja presente ?)')
    dst.write_bytes(nb)
    print('vehicule %s : piece %s ajoutee dans %s (%d modifs)' % (vid, part, a.slot, len(log)))


if __name__ == '__main__':
    main()
