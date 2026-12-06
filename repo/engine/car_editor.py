"""03/12 : donnees du « car editor » (copie de l'editeur de vehicules d'OpenVI-CE).

Lit l'export « OpenVI-CE game data » du joueur (Documents\\GTA 6 Data\\OpenVI-CE game data ...\\catalogs) :
  - Vehicle.json            : nom affiche, description et prix de chaque vehicule ;
  - 0x7A5E4819_VEHICLEMOD   : toutes les pieces (nom, texte, categorie, prix).
Rien n'est fourni avec l'app. Sans export, on retombe sur hashdb/ov_names.json (noms et categories, sans prix).

Les categories du jeu sont des hachages ; SECTIONS leur donne le rail / groupe / libelle vus dans OpenVI-CE.
Une piece va sur un modele si son nom commence par ce modele, ou si c'est une piece commune (CMN, jantes, pneus...)
du bon type (moto ou non). Les pieces d'un autre modele sont exclues.
"""
import json
import re
from pathlib import Path

import editor_data as ED

_cache = {}

# hachage de categorie -> (rail, groupe, libelle). Rails dans l'ordre d'OpenVI-CE.
RAILS = ['Pro Builds', 'Cosmetics', 'Bodywork', 'Wheels', 'Interior', 'Performance', 'Other']
SECTIONS = {
    0xADF11BD5: ('Pro Builds', 'Full Kits', 'Body Kit'),
    0x93451597: ('Pro Builds', 'Wheel Kits', 'Suspension Kits'),
    0x336F2D56: ('Pro Builds', 'Presets', 'Game presets'),
    0x0D7DA873: ('Cosmetics', 'Respray', 'Color'),
    0xED7EFCE5: ('Cosmetics', 'Respray', 'Paint Type'),
    0xB8556CDD: ('Cosmetics', 'Respray', 'Interior Stitching Respray'),
    0x4D3CD855: ('Cosmetics', 'Respray', "Pay 'n' Spray"),
    0x98037E21: ('Cosmetics', 'Customizable Liveries', 'Livery'),
    0x12D416B7: ('Cosmetics', 'Customizable Liveries', 'Livery Layer'),
    0x2C6074F5: ('Cosmetics', 'Decals', 'Windscreen Front Stickers'),
    0x8C02B348: ('Cosmetics', 'Decals', 'Rear Window'),
    0x934334B7: ('Cosmetics', 'Decals', 'Sunstrip'),
    0xB467DF79: ('Cosmetics', 'Decals', 'Tire Sidewall Stickers'),
    0x42910F9F: ('Cosmetics', 'Underglow', 'Front'),
    0x64B60D65: ('Cosmetics', 'Underglow', 'Side'),
    0x1116A5D4: ('Cosmetics', 'Underglow', 'Back'),
    0x331035CE: ('Cosmetics', 'Plates', 'Plate Style'),
    0xF1FFD78B: ('Cosmetics', 'Plates', 'Plate Frame'),
    0xCBD37E6C: ('Cosmetics', 'Plates', 'Plaque'),
    0x75336436: ('Cosmetics', 'Windows', 'Window Tint'),
    0x9F74F7AC: ('Cosmetics', 'Windows', 'Window Tint Color'),
    0xE2B321F8: ('Bodywork', 'Hood', 'Hood'),
    0x7ED11ACC: ('Bodywork', 'Hood', 'Hood Respray'),
    0x09BC18F8: ('Bodywork', 'Hood', 'Hood Pins'),
    0x9A003BD4: ('Bodywork', 'Front Bumper', 'Style'),
    0x260C2F62: ('Bodywork', 'Front Bumper', 'Color'),
    0x16513903: ('Bodywork', 'Front Bumper', 'Canards'),
    0xE6C31522: ('Bodywork', 'Front Bumper', 'Splitter'),
    0xC960637C: ('Bodywork', 'Front Bumper', 'Bull Bar'),
    0x452DC5EC: ('Bodywork', 'Front Bumper', 'Tow Charm'),
    0xF45D7091: ('Bodywork', 'Rear Bumper', 'Style'),
    0x104083B3: ('Bodywork', 'Rear Bumper', 'Color'),
    0xEEE5E56D: ('Bodywork', 'Rear Bumper', 'Diffuser'),
    0x283ADBF6: ('Bodywork', 'Rear Bumper', 'Tow Bar'),
    0x8CC1B59E: ('Bodywork', 'Rear Bumper', 'Accessories'),
    0x14E82285: ('Bodywork', 'Mirrors', 'Mirrors'),
    0xD69EF375: ('Bodywork', 'Mirrors', 'Exterior Wing Mirror Respray'),
    0xC3570C9D: ('Bodywork', 'Roof', 'Material'),
    0xA01BCD22: ('Bodywork', 'Roof', 'Roof Color'),
    0x6F29BB9C: ('Bodywork', 'Roof', 'Hardtop Respray'),
    0xB46AF632: ('Bodywork', 'Roof', 'Roof Attachments'),
    0x5CDD495F: ('Bodywork', 'Roof', 'Roof Scoop'),
    0x387F59C4: ('Bodywork', 'Roof', 'Accessories'),
    0xD70C135D: ('Bodywork', 'Roof', 'Roof Lights'),
    0x38DF8E55: ('Bodywork', 'Lights', 'Front Lights'),
    0x2059DEC4: ('Bodywork', 'Lights', 'Light Bar'),
    0xC9FAD96F: ('Bodywork', 'Lights', 'Headlights'),
    0x651762BB: ('Bodywork', 'Lights', 'Front Light Tint Color'),
    0x87BD310C: ('Bodywork', 'Spoiler', 'Spoiler'),
    0xE53E9017: ('Bodywork', 'Spoiler', 'Roof Spoiler'),
    0xCF144B0C: ('Bodywork', 'Spoiler', 'Trunk Spoiler'),
    0x43FC2904: ('Bodywork', 'Spoiler', 'Spoiler Respray'),
    0x087AEEFA: ('Bodywork', 'Sides', 'Skirts'),
    0x9F4D2E36: ('Bodywork', 'Sides', 'Skirting'),
    0xAFF22527: ('Bodywork', 'Sides', 'Side Steps'),
    0x63E5615D: ('Bodywork', 'Sides', 'Skid Plate'),
    0x41D7D4B0: ('Bodywork', 'Sides', 'Curb Feelers'),
    0x13C82F9E: ('Bodywork', 'Trim', 'Primary Trim Respray'),
    0x01C64A38: ('Bodywork', 'Trim', 'Trim Finish'),
    0x68A8787F: ('Bodywork', 'Trim', 'Body Shell'),
    0xF18C8BF9: ('Bodywork', 'Exhaust', 'Exhaust'),
    0xDED0E412: ('Bodywork', 'Exhaust', 'Exhaust Flames'),
    0x6319D10E: ('Bodywork', 'Exhaust', 'Exhaust Tips Respray'),
    0xA622966B: ('Bodywork', 'Truck Bed', 'Truck Bed'),
    0x887D350A: ('Bodywork', 'Truck Bed', 'Bed Accessories'),
    0xCE3C6463: ('Bodywork', 'Truck Bed', 'Bed Extras'),
    0x326AF18E: ('Bodywork', 'Truck Bed', 'Bed Lights'),
    0xA249160F: ('Bodywork', 'Truck Bed', 'Bedliner'),
    0xEC810F9A: ('Bodywork', 'Accessories', 'Aerial'),
    0xC74E6DD3: ('Bodywork', 'Accessories', 'Aerial Mount'),
    0x406AEE15: ('Bodywork', 'Accessories', 'Snorkel'),
    0xF126A8A8: ('Bodywork', 'Accessories', 'Body Snorkel'),
    0xAE012E1D: ('Bodywork', 'Accessories', 'Wheelie Bar'),
    0xB4968B29: ('Bodywork', 'Accessories', 'Drag Chute'),
    0x5EA2C7EE: ('Bodywork', 'Accessories', 'Cargo'),
    0x08E64A60: ('Bodywork', 'Motorbike', 'Front Mudguard'),
    0x580CE8C0: ('Bodywork', 'Motorbike', 'Rear Mudguard'),
    0x8068FDF0: ('Bodywork', 'Motorbike', 'Handguards'),
    0x6E3AC525: ('Bodywork', 'Motorbike', 'Handlebars'),
    0x86AE8ABD: ('Bodywork', 'Motorbike', 'Forks'),
    0x577E49EB: ('Bodywork', 'Motorbike', 'Sprocket'),
    0xBFFF7F24: ('Bodywork', 'Motorbike', 'Fuel Tank'),
    0x6946D5BA: ('Bodywork', 'Motorbike', 'Sissy Bar'),
    0x9B2FB6BF: ('Bodywork', 'Motorbike', 'Rear Fairing'),
    0x0F2D2B30: ('Bodywork', 'Motorbike', 'Scooter Fairing'),
    0xC7F4E818: ('Bodywork', 'Motorbike', 'Front Fairing'),
    0xA7DC3D83: ('Bodywork', 'Motorbike', 'Windshield'),
    0x6C58F3B5: ('Bodywork', 'Motorbike', 'Sump Guard'),
    0xFEB2531A: ('Bodywork', 'Motorbike', 'Rear Extras'),
    0x3CAD8962: ('Bodywork', 'Motorbike', 'Nerf Bars'),
    0x2F8805AC: ('Wheels', 'Wheels', 'Rims'),
    0xDC8B32CB: ('Wheels', 'Wheels', 'Tires'),
    0x9372FA28: ('Wheels', 'Wheels', 'Aero Cover'),
    0xE6E1CDA5: ('Wheels', 'Wheel Color', 'Wheel Color'),
    0xE6833B9B: ('Wheels', 'Wheel Color', 'Wheel Paint Type'),
    0xE78029D0: ('Wheels', 'Wheel Color', 'Wheel Layout'),
    0x31B7BFE7: ('Wheels', 'Brakes', 'Caliper Respray'),
    0xC03CC725: ('Wheels', 'Brakes', 'Brake Discs'),
    0x706896B5: ('Wheels', 'Brakes', 'Brake Preset'),
    0x4442E652: ('Wheels', 'Wheels', 'Spare Wheel'),
    0x33F9B3A7: ('Interior', 'Interior', 'Interior Color'),
    0x9EEAA25B: ('Interior', 'Interior', 'Interior Material'),
    0xC1628704: ('Interior', 'Interior', 'Interior Layout'),
    0x1CF1D664: ('Interior', 'Interior', 'Interior Fill'),
    0xB025C624: ('Interior', 'Interior', 'Interior Trim'),
    0xC619BDFF: ('Interior', 'Seats', 'Seats'),
    0xE0AE768D: ('Interior', 'Steering', 'Steering Wheel'),
    0x0D0E839E: ('Interior', 'Shifter', 'Shifter Head'),
    0x3071B7C0: ('Interior', 'Shifter', 'Shifter Arm'),
    0xCD8E2E96: ('Interior', 'Cage', 'Roll Cage'),
    0x5DFAF8F2: ('Performance', 'Full Engine', 'Full Engine'),
    0xA3B41016: ('Performance', 'Intakes', 'Intakes'),
    0x67D18E29: ('Performance', 'Induction', 'Induction'),
    0x0F3A0D64: ('Performance', 'Transmission', 'Transmission'),
    0x75DE45B1: ('Performance', 'Boost', 'Boost'),
    0x5CD712E0: ('Performance', 'Handling', 'Rim Size'),
    0x5D9506EB: ('Performance', 'Handling', 'Steering'),
    0xEA070DC1: ('Performance', 'Handling', 'Steering Speed'),
    0x99601053: ('Performance', 'Handling', 'Drive'),
    0x91C55B9E: ('Performance', 'Armor', 'Windows'),
    0x52BD674F: ('Other', 'Engine', 'Engine Configuration'),
    0x05000F2B: ('Other', 'Engine', 'Motorbike Engine Finish'),
    0x44E22F99: ('Other', 'Engine', 'Suspension Finish'),
    0xC6905F19: ('Other', 'Engine', 'Exhaust Finish'),
    0x54210DA0: ('Other', 'Engine', 'Trim Finish'),
    0x13F8BB77: ('Other', 'Restore', 'Chassis Frame Respray'),
    0x2FD2407D: ('Other', 'Restore', 'Restore Chassis'),
    0x15A22513: ('Other', 'Restore', 'Restore Bonnet'),
    0x93F9227B: ('Other', 'Restore', 'Restore Boot / Tailgate'),
    0xBA3FB512: ('Other', 'Restore', 'Restore Front Bumper'),
    0xCA10548B: ('Other', 'Restore', 'Restore Rear Bumper'),
    0x4A56CC1B: ('Other', 'Restore', 'Restore Doors'),
    0x15CA1FB4: ('Other', 'Restore', 'Restore Grill'),
    0x35EB7B34: ('Other', 'Restore', 'Restore Roof'),
    0x1882FF65: ('Other', 'Restore', 'Restore Trim'),
    0x54C550AF: ('Other', 'Restore', 'Restore Wings'),
    0x9C6BF7C1: ('Other', 'Restore', 'Restore Skirts'),
    0x274DDDBD: ('Other', 'Wear', 'Bodywork wear state'),
    0xDB19D7D1: ('Other', 'Wear', 'Tires wear state'),
    0x4F9F11D8: ('Other', 'Wear', 'Wheels wear state'),
    0xE49923A6: ('Other', 'Wear', 'Interior wear state'),
    0x6A14D1AC: ('Other', 'Wear', 'Exhaust wear state'),
    0x39686291: ('Other', 'Wear', 'Engine wear state'),
    0xF9BC6584: ('Other', 'Derby', 'Derby Bodywork'),
    0xFCB6B8B1: ('Other', 'Security', 'Tracker'),
    0x3CF477A9: ('Other', 'Security', 'Jammer'),
    0xCAC08ADF: ('Other', 'Security', 'Immobilizer'),
    0x1345A718: ('Other', 'Security', 'Registration'),
}
# 03/12 : categorie -> emplacement de la save (slotid_vmod_<modele>_base_<emplacement>) pour AJOUTER une piece la ou rien
# n'est monte (tools/veh_addpart.py, via Save Garage). « seen » = vu dans les saves du joueur, sinon nom d'emplacement connu.
SLOTS = {0x104083B3: 'respray_ext_bumper_r', 0x13C82F9E: 'respray_ext_trim1', 0x260C2F62: 'respray_ext_bumper_f', 0x274DDDBD: 'wear_bodywork',
         0x2F8805AC: 'rims', 0x31B7BFE7: 'respray_wheel_brake_caliper', 0x331035CE: 'plate_front_rear', 0x39686291: 'wear_engine',
         0x4F9F11D8: 'wear_wheels', 0x5CD712E0: 'wheel_rim_size', 0x6319D10E: 'respray_eng_exh_tips', 0x6A14D1AC: 'wear_exhaust',
         0x6F29BB9C: 'respray_ext_roof', 0x75DE45B1: 'boost', 0x7ED11ACC: 'respray_ext_bonnet', 0xA01BCD22: 'respray_ext_roof_colour',
         0xADF11BD5: 'body_kit', 0xB467DF79: 'tyres_sidewall_sticker', 0xB46AF632: 'roof_attachments', 0xB8556CDD: 'respray_int_stitching',
         0xC03CC725: 'brakediscs', 0xD69EF375: 'respray_ext_mirrors', 0x0D7DA873: 'manufacturer_paint', 0xDB19D7D1: 'wear_tires',
         0xE49923A6: 'wear_interior', 0xE6C31522: 'splitter', 0xED7EFCE5: 'manufacturer_paint_type', 0xF1FFD78B: 'plate_base',
         0x0F3A0D64: 'transmission',
         # noms d'emplacement connus (slots.tsv), pas encore vus avec cette categorie dans une save
         0x9A003BD4: 'bumper_f', 0xF45D7091: 'bumper_r', 0xE2B321F8: 'bonnet', 0x09BC18F8: 'bonnet_catches', 0x87BD310C: 'spoiler',
         0xC3570C9D: 'roof', 0xEC810F9A: 'aerials', 0x887D350A: 'truckbed_accessories', 0x98037E21: 'livery', 0x9F74F7AC: 'manufacturer_window_tints',
         0x651762BB: 'light_tint_front', 0xDC8B32CB: 'tyre_presets', 0xC619BDFF: 'seats', 0xE0AE768D: 'steering', 0x0D0E839E: 'interior_shifter_head',
         0xCBD37E6C: 'plaques', 0x4D3CD855: 'paynspray_paint', 0x5DFAF8F2: 'engine', 0xF18C8BF9: 'exhaust', 0xA3B41016: 'intakes',
         0x67D18E29: 'induction', 0xDED0E412: 'exhaust_vfx', 0xBA3FB512: 'restoration_bumper_f', 0xCA10548B: 'restoration_bumper_r',
         0x1882FF65: 'restoration_trim', 0x2FD2407D: 'restoration_chassis', 0x13F8BB77: 'respray_chs_frame'}
SLOTS_SEEN = set(list(SLOTS)[:29])
# pieces communes reservees aux voitures (pas aux motos, bateaux, avions)
_MOTO = re.compile(r'(^|_)(motorbike|moto|mc|allbk|offrbk|sprtbk|chopbk|scootbk|tourbk|stndbk|quadbk)(_|$)')


def export_dir():
    """Dossier de l'export OpenVI-CE le plus recent dans le dossier du joueur, ou None."""
    root = Path.home() / 'Documents' / 'GTA 6 Data'
    try:
        import app
        root = app.ASSET_DIR
    except Exception:
        pass
    found = sorted(root.glob('OpenVI-CE game data*/catalogs'), key=lambda p: p.stat().st_mtime) if root.is_dir() else []
    return found[-1] if found else None


def _cash(price):
    for p in price or []:
        for c in p.get('cost') or []:
            if (c.get('currency') or {}).get('name') == 'CURRENCY_CASH':
                return c.get('amount')
    return None


def _load():
    if 'mods' in _cache:
        return _cache
    d = export_dir()
    mods, vehs = [], {}
    if d and (d / '0x7A5E4819_VEHICLEMOD.json').exists():
        for i in json.loads((d / '0x7A5E4819_VEHICLEMOD.json').read_text(encoding='utf-8'))['items']:
            n = (i.get('name') or '').lower()
            if not n.startswith(('vehiclemod_', 'vehiclepreset_')):
                continue
            mods.append({'id': i['id'][2:].lower(), 'name': n.split('_', 1)[1], 'full': n, 'title': (i.get('display') or {}).get('text') or '',
                         'cat': int(i['category'], 16), 'price': _cash(i.get('price'))})
        for i in json.loads((d / 'Vehicle.json').read_text(encoding='utf-8'))['items']:
            m = re.match(r'vehiclespec_(.+?)_base_spec_item$', (i.get('name') or '').lower())
            if m:
                vehs[m.group(1)] = {'title': (i.get('display') or {}).get('text') or m.group(1), 'price': _cash(i.get('price')),
                                    'desc': re.sub(r'~[a-z_]+~', '', (i.get('description') or {}).get('text') or ''), 'class': i.get('category')}
    else:                                          # sans export : noms et categories de hashdb/ov_names.json
        for h, x in ED.game_names().get('vparts', {}).items():
            mods.append({'id': h, 'name': x[1], 'full': 'vehiclemod_' + x[1], 'title': x[0], 'cat': int(x[2], 16), 'price': None})
    _cache.update(mods=mods, vehs=vehs, src=str(d) if d else '')
    return _cache


def _prefixes():
    return sorted(set(ED.game_names().get('vprefix', [])), key=len, reverse=True)


def catalog():
    """Tous les vehicules du jeu (export OpenVI-CE) : modele, nom, prix, description."""
    c = _load()
    vm = ED.game_names().get('vmodels', {})
    names = {m.lower() for m in ED.game_names().get('vprefix', [])}
    out = []
    for m in sorted(names | set(c['vehs'])):
        v = c['vehs'].get(m, {})
        out.append({'model': m, 'title': v.get('title') or m, 'price': v.get('price'), 'desc': v.get('desc', ''), 'kind': kind_of(m)})
    return {'vehicles': out, 'source': c['src']}


MOTO_ONLY = {0x05000F2B, 0x44E22F99, 0xC6905F19, 0x54210DA0}
CAR_ONLY_RAILS = {'Interior'}
# style du vehicule (moteur et disposition moteur existent par style) : mot trouve dans ses propres pieces
STYLE = {'hrmu': ('muscle', 'hrmu'), 'mu': ('muscle', 'hrmu'), 'histr': ('street', 'street'), 'offr': ('offroad', 'offrd'), 'lr': ('lowrider', 'lori'),
         'donk': ('donk', 'donk'), 'hiend': ('hiend', 'hiend'), 'retro': ('retro', 'retro'), 'sport': ('sport', 'track')}
ROAD = ('car', 'bike')


def kind_of(model):
    """car / bike / boat / air / trailer : page du compendium du jeu, sinon d'apres le nom."""
    if 'kinds' not in _cache:
        k = {}
        f = ED.DB / 'vehicle_compendium.tsv'
        if f.exists():
            import csv
            for r in csv.DictReader(f.open(encoding='utf-8'), delimiter='\t'):
                k[r['model']] = {'Bikes': 'bike', 'Aircraft': 'air', 'Watercraft': 'boat'}.get(r['page'], 'car')
        _cache['kinds'] = k
    m = (model or '').lower()
    if m in _cache['kinds']:
        return _cache['kinds'][m]
    if re.match(r'(trailer|freight|traincar|tankercar|train$|metrotrain|graintrailer|baletrailer|quadtrailer)', m):
        return 'trailer'
    if re.match(r'(buzzard|cargobob|polmav|valkyrie|lazer|seacab)', m):
        return 'air'
    if re.match(r'(submersible|coastguard|swamp|inflatable|voyager)', m):
        return 'boat'
    return 'car'


_STRUCT = {'cmn', 'respray', 'int', 'ext', 'stitching', 'colour', 'color', 'colway', 'colourway', 'mf', 'premix', 'type', 'wheel', 'roof',
           'bumper', 'f', 'r', 'mirrors', 'trim1', 'spoiler', 'body', 'bonnet', 'eng', 'exh', 'tips', 'chs', 'frame', 'brake', 'caliper', 'hardtop',
           'window', 'tint', 'tints', 'light', 'front', 'paint', 'lightmod', 'neonlights', 'side', 'back', 'shop', 'bedliner'}


def _colour_name(n):
    """Nom lisible d'une teinte sans texte du jeu : « cmn_respray_int_stitching_colour_gasoline_blue_green » -> « Gasoline Blue Green »."""
    t = n.split('_')
    if not {'colour', 'color', 'colway', 'colourway', 'respray', 'premix', 'tint', 'tints'} & set(t):
        return ''
    i = max((k for k, x in enumerate(t) if x in _STRUCT), default=-1)
    tail = [x for x in t[i + 1:] if x]
    if len(tail) == 1 and tail[0] in ('paint1', 'paint2', 'paint3'):
        return {'paint1': 'Body Color', 'paint2': 'Secondary Color', 'paint3': 'Accent Color'}[tail[0]]
    return ' '.join(x.upper() if len(x) <= 2 and x.isalpha() and x not in ('of',) else x.capitalize() for x in tail) if tail else ''


# 03/12 : teintes relevees dans le nuancier de Vice (hashdb/paint_colors.json) : pastilles et apercu 3D de la carrosserie
PAINTED = {0x0D7DA873, 0xE6E1CDA5, 0x4D3CD855}


def paint_colors():
    if 'pal' not in _cache:
        f = ED.DB / 'paint_colors.json'
        _cache['pal'] = json.loads(f.read_text(encoding='utf-8'))['colors'] if f.exists() else {}
    return _cache['pal']


def build(model, kind=None, installed=()):
    """Sections du car editor pour un modele : rails > sections > options (nom, texte, prix).
    installed = noms des pieces montees (vehicule de la save) : elles deviennent l'option « actuelle »."""
    c = _load()
    model = (model or '').lower()
    kind = kind or kind_of(model)
    moto = kind == 'bike'
    pref = _prefixes()
    ownn = [x['name'] for x in c['mods'] if x['name'].startswith(model + '_')] + list(installed)
    votes = {}
    for n in ownn:
        for t in n.split('_'):
            if t in STYLE:
                votes[t] = votes.get(t, 0) + 1
    style = STYLE[max(votes, key=votes.get)] if votes else STYLE['histr']
    inst = set(installed)
    secs = {}
    for x in c['mods']:
        cat, n = x['cat'], x['name']
        if cat not in SECTIONS or 'dmg_mod' in n or '_derby_' in n:
            continue
        rail = SECTIONS[cat][0]
        own = n.startswith(model + '_')
        fit = n in inst or x['id'] in inst
        if not own and not fit:
            if next((p for p in pref if n.startswith(p + '_')), None) or x['full'].startswith('vehiclepreset_'):
                continue                           # piece (ou preset) d'un autre modele
            if kind not in ROAD and not (rail == 'Cosmetics' and SECTIONS[cat][1] in ('Respray', 'Decals')):
                continue                           # avions, bateaux, remorques : peinture seulement (comme OpenVI-CE)
            if (cat in MOTO_ONLY or SECTIONS[cat][1] == 'Motorbike') and not moto:
                continue
            if moto and rail in CAR_ONLY_RAILS:
                continue
            if bool(_MOTO.search(n)) != moto and rail in ('Bodywork', 'Wheels', 'Performance'):
                continue
            if cat == 0x5DFAF8F2 and not (n.startswith('cmn_statmod_mc_') if moto else n.startswith(style[0] + '_statmod_engine')):
                continue                           # moteur : un seul jeu de 4 etages
            if cat == 0x52BD674F and not n.startswith('cmn_mf_eng_layout_%s_' % style[1]):
                continue
        secs.setdefault(cat, []).append(dict(x, own=own, fitted=fit))
    out = {r: [] for r in RAILS}
    for cat, opts in secs.items():
        rail, group, label = SECTIONS[cat]
        # une section de carrosserie sans piece propre au modele n'apparait que si elle est commune (couleurs)
        if rail in ('Bodywork', 'Pro Builds') and not any(o['own'] or o['fitted'] for o in opts) and \
                cat not in (0x7ED11ACC, 0x260C2F62, 0x104083B3, 0xD69EF375, 0x13C82F9E, 0x93451597, 0xADF11BD5):
            continue
        if cat == 0xADF11BD5 and not moto:         # Pro Builds : les 27 kits par style + ceux du modele
            opts = [o for o in opts if o['own'] or o['fitted'] or re.match(r'probuild_[a-z]+_\d+$', o['name'])]
        seen, uniq = set(), []
        for o in sorted(opts, key=lambda o: (not o['fitted'], not o['own'], o['price'] or 0, o['name'])):
            key = (o['title'], o['price']) if o['title'] else o['name']
            if key in seen and not o['fitted']:
                continue
            seen.add(key)
            uniq.append(o)
        if not uniq:
            continue
        pal = paint_colors() if cat in PAINTED else {}
        for k, o in enumerate(uniq, 1):
            if not o['title']:
                o['title'] = _colour_name(o['name']) or '%s %d' % (label, k)
            if o['title'] in pal:
                o['rgb'] = pal[o['title']]
        out[rail].append({'group': group, 'label': label, 'cat': '%08x' % cat, 'options': uniq[:400], 'total': len(uniq),
                          'slot': SLOTS.get(cat, ''), 'slotSeen': cat in SLOTS_SEEN,
                          'fitted': next((o['name'] for o in uniq if o['fitted']), '')})
    order = list(SECTIONS)
    for r in out:
        out[r].sort(key=lambda s: order.index(int(s['cat'], 16)))
    v = c['vehs'].get(model, {})
    return {'model': model, 'title': v.get('title') or model, 'price': v.get('price'), 'desc': v.get('desc', ''), 'kind': kind, 'style': style[0],
            'rails': [{'name': r, 'sections': out[r]} for r in RAILS if out[r]], 'source': c['src']}
