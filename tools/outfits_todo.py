"""Liste des tenues enregistrees qui contiennent des pieces sans nom, en francais, pour les identifier en jeu.

Usage : python tools/outfits_todo.py <fichier SARC> <sortie.md>
"""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'repo' / 'engine'))
sys.path.insert(0, str(Path(__file__).parent))
import money  # noqa: E402
import outfits as O  # noqa: E402

FR = {  # type de vetement -> francais (approximatif)
    'pantsjeans': 'jean', 'pantsdress': 'pantalon habille', 'pantswork': 'pantalon de travail', 'pantscargo': 'pantalon cargo', 'pantstrack': 'jogging',
    'shortstrack': 'short de jogging', 'shortschinos': 'short chino', 'shortsswim': 'short de bain', 'shortssports': 'short de sport', 'shortscasual': 'short',
    'shoessneakers': 'baskets', 'shoesflipflops': 'tongs', 'shoesflippers': 'palmes', 'shoessandals': 'sandales', 'shoescourts': 'escarpins', 'bootswork': 'bottes de travail',
    'bootstactical': 'rangers', 'sockssports': 'chaussettes de sport', 'tshirtcrewneck': 't-shirt', 'tanktopcasual': 'debardeur', 'tanktopcropped': 'debardeur court',
    'shirtcasual': 'chemise', 'shirtdress': 'chemise habillee', 'shirtcrop': 'haut court', 'hoodiepullover': 'sweat a capuche', 'sweatshirtcrewneck': 'sweat',
    'jacketshacket': 'surchemise', 'jacketrobe': 'peignoir', 'towelshower': 'serviette', 'undiesboxers': 'boxer', 'undiestanga': 'culotte', 'undiesgstring': 'string',
    'undiesswimming': 'bas de maillot', 'brabikini': 'haut de bikini', 'brasports': 'brassiere', 'swimsuitsport': 'maillot une piece', 'basebottomssports': 'legging',
    'skirtpencil': 'jupe crayon', 'skirttube': 'jupe tube', 'watchcrowex': 'montre Crowex', 'necklacechain': 'chaine', 'ringssignet': 'chevaliere',
    'braceletchain': 'bracelet chaine', 'specsrectangle': 'lunettes rectangulaires', 'specssquare': 'lunettes carrees', 'shadessafety': 'lunettes de securite',
    'shadeswrap': 'lunettes de sport', 'shadesround': 'lunettes rondes', 'shadesrectangle': 'lunettes de soleil rectangulaires', 'hatcapcasual': 'casquette',
    'armortorsomilitary': 'gilet pare-balles', 'gilettactical': 'gilet tactique', 'backpacktank': 'bouteille de plongee', 'masksdiving': 'masque de plongee',
    'lightssports': 'lampe frontale', 'headphonesinner': 'ecouteurs', 'headphonesover': 'casque audio', 'watchcasual': 'montre', 'watchsmart': 'montre connectee',
    'watchsports': 'montre de sport', 'watchdress': 'montre habillee', 'watchblancgiroux': 'montre Blanc & Giroux', 'watchnovak': 'montre Novak', 'watchmedici': 'montre Medici',
    'hatbeanie': 'bonnet', 'hatbucket': 'bob', 'hatcapflat': 'casquette plate', 'jacketbomber': 'blouson aviateur', 'jacketdenim': 'veste en jean', 'jacketleather': 'veste en cuir',
    'jacketblazer': 'blazer', 'jacketblouson': 'blouson', 'jacketsuit': 'veste de costume', 'pantsjoggers': 'jogging', 'shortsjeans': 'short en jean', 'shortscargo': 'short cargo',
    'shoescanvas': 'chaussures en toile', 'bootscombat': 'rangers', 'bootshiking': 'chaussures de randonnee', 'dressmini': 'mini-robe', 'tshirthenley': 't-shirt henley',
    'tanktopsports': 'debardeur de sport', 'sweatshirtcrewneck': 'sweat', 'hoodiezip': 'sweat zippe', 'shirtduty': 'chemise de service', 'shirttactical': 'chemise tactique',
    'ringssignet': 'chevaliere', 'necklacependant': 'pendentif', 'braceletbangle': 'bracelet jonc', 'wrapbandana': 'bandana', 'wrapneckgaiter': 'tour de cou', 'wrapbalaclava': 'cagoule',
}
SLOT_FR = {'necklace': 'cou (collier)', 'wristwear_left': 'poignet gauche', 'wristwear_right': 'poignet droit', 'eyewear': 'yeux (lunettes)', 'piercing': 'oreilles (piercing)',
           'headwear_02': 'tete (chapeau)', 'headwear_03': 'tete', 'footwear_02': 'pieds (chaussures)', 'footwear_01': 'pieds (chaussettes)', 'lower_layer_02': 'bas (pantalon/jupe)',
           'upper_layer_02': 'haut', 'upper_layer_03': 'haut (2e couche)', 'upper_layer_05': 'haut (veste)', 'upper_layer_06': 'haut (sur-couche)',
           'undergarments_upper': 'sous-vetement haut', 'undergarments_lower': 'sous-vetement bas', 'phone': 'telephone', 'armor_torso': 'torse (gilet)'}

EN = {  # type de vetement -> anglais (affichage de l'editeur)
    'pantsjeans': 'jeans', 'pantsdress': 'dress pants', 'pantswork': 'work pants', 'pantscargo': 'cargo pants', 'pantstrack': 'track pants',
    'shortstrack': 'track shorts', 'shortschinos': 'chino shorts', 'shortsswim': 'swim shorts', 'shortssports': 'sports shorts', 'shortscasual': 'shorts',
    'shoessneakers': 'sneakers', 'shoesflipflops': 'flip-flops', 'shoesflippers': 'flippers', 'shoessandals': 'sandals', 'shoescourts': 'heels', 'bootswork': 'work boots',
    'bootstactical': 'tactical boots', 'sockssports': 'sports socks', 'tshirtcrewneck': 't-shirt', 'tanktopcasual': 'tank top', 'tanktopcropped': 'cropped tank top',
    'shirtcasual': 'shirt', 'shirtdress': 'dress shirt', 'shirtcrop': 'crop top', 'hoodiepullover': 'hoodie', 'sweatshirtcrewneck': 'sweatshirt',
    'jacketshacket': 'shacket', 'jacketrobe': 'robe', 'towelshower': 'towel', 'undiesboxers': 'boxers', 'undiestanga': 'briefs', 'undiesgstring': 'g-string',
    'undiesswimming': 'bikini bottom', 'brabikini': 'bikini top', 'brasports': 'sports bra', 'swimsuitsport': 'swimsuit', 'basebottomssports': 'leggings',
    'skirtpencil': 'pencil skirt', 'skirttube': 'tube skirt', 'watchcrowex': 'Crowex watch', 'necklacechain': 'chain', 'ringssignet': 'signet ring',
    'braceletchain': 'chain bracelet', 'specsrectangle': 'rectangle glasses', 'specssquare': 'square glasses', 'shadessafety': 'safety glasses',
    'shadeswrap': 'sports glasses', 'shadesround': 'round glasses', 'shadesrectangle': 'rectangle sunglasses', 'hatcapcasual': 'cap',
    'armortorsomilitary': 'body armor', 'gilettactical': 'tactical vest', 'backpacktank': 'diving tank', 'masksdiving': 'diving mask',
    'lightssports': 'head torch', 'headphonesinner': 'earbuds', 'headphonesover': 'headphones', 'watchcasual': 'watch', 'watchsmart': 'smartwatch',
    'watchsports': 'sports watch', 'watchdress': 'dress watch', 'watchblancgiroux': 'Blanc & Giroux watch', 'watchnovak': 'Novak watch', 'watchmedici': 'Medici watch',
    'hatbeanie': 'beanie', 'hatbucket': 'bucket hat', 'hatcapflat': 'flat cap', 'jacketbomber': 'bomber jacket', 'jacketdenim': 'denim jacket', 'jacketleather': 'leather jacket',
    'jacketblazer': 'blazer', 'jacketblouson': 'blouson', 'jacketsuit': 'suit jacket', 'pantsjoggers': 'joggers', 'shortsjeans': 'denim shorts', 'shortscargo': 'cargo shorts',
    'shoescanvas': 'canvas shoes', 'bootscombat': 'combat boots', 'bootshiking': 'hiking boots', 'dressmini': 'mini dress', 'tshirthenley': 'henley t-shirt',
    'tanktopsports': 'sports tank top', 'hoodiezip': 'zip hoodie', 'shirtduty': 'duty shirt', 'shirttactical': 'tactical shirt',
    'necklacependant': 'pendant', 'braceletbangle': 'bangle', 'wrapbandana': 'bandana', 'wrapneckgaiter': 'neck gaiter', 'wrapbalaclava': 'balaclava',
    'masksnovelty': 'novelty mask', 'costumeanimal': 'animal costume', 'teethaccsgrills': 'grills',
}
SLOT_EN = {'necklace': 'neck (necklace)', 'wristwear_left': 'left wrist', 'wristwear_right': 'right wrist', 'eyewear': 'eyes (glasses)', 'piercing': 'ears (piercing)',
           'headwear_02': 'head (hat)', 'headwear_03': 'head', 'footwear_02': 'feet (shoes)', 'footwear_01': 'feet (socks)', 'lower_layer_02': 'legs (pants/skirt)',
           'upper_layer_02': 'top', 'upper_layer_03': 'top (2nd layer)', 'upper_layer_05': 'top (jacket)', 'upper_layer_06': 'top (outer layer)',
           'undergarments_upper': 'underwear top', 'undergarments_lower': 'underwear bottom', 'phone': 'phone', 'armor_torso': 'torso (vest)'}


def en(name, label):
    if label:
        return label
    m = re.match(r'garment_s01_([a-z]+)_([fm])r1_(\d+)_(\d+)', name)
    if not m:
        return name
    t = EN.get(m.group(1)) or pretty_type(m.group(1))
    return '%s · style %d, colour %d' % (t[:1].upper() + t[1:], int(m.group(3)), int(m.group(4)))


# categorie en tete du nom interne -> nom anglais ; le reste du mot = le style (ex. shoesmonk -> Monk shoes)
CATS = [('basebottoms', 'base bottoms'), ('basetops', 'base top'), ('fullbody', 'jumpsuit'), ('tshirt', 't-shirt'), ('tanktop', 'tank top'),
        ('hoodie', 'hoodie'), ('jacket', 'jacket'), ('shirt', 'shirt'), ('pants', 'trousers'), ('shorts', 'shorts'), ('skirt', 'skirt'),
        ('dress', 'dress'), ('swimsuit', 'swimsuit'), ('undies', 'underwear'), ('bra', 'bra'), ('shoes', 'shoes'), ('boots', 'boots'),
        ('socks', 'socks'), ('hat', 'hat'), ('helmet', 'helmet'), ('masks', 'mask'), ('wrap', 'face wrap'), ('gloves', 'gloves'),
        ('specs', 'glasses'), ('shades', 'sunglasses'), ('watch', 'watch'), ('bracelet', 'bracelet'), ('necklace', 'necklace'),
        ('rings', 'ring'), ('ring', 'ring'), ('piercings', 'piercing'), ('piercing', 'piercing'), ('earrings', 'earrings'),
        ('bag', 'bag'), ('backpack', 'backpack'), ('belt', 'belt'), ('armortorso', 'body armour'), ('armor', 'armour'),
        ('costume', 'costume'), ('gilet', 'gilet'), ('vest', 'vest'), ('coat', 'coat'), ('bodice', 'bodice'), ('holster', 'holster'),
        ('headphones', 'headphones'), ('scarf', 'scarf'), ('tie', 'tie'), ('top', 'top')]


def pretty_type(t):
    for k, word in CATS:
        if t.startswith(k):
            rest = t[len(k):]
            return (rest + ' ' + word).strip().capitalize() if rest else word.capitalize()
    return t.capitalize()


def slot_en(slot):
    s = slot.split(' [')[0].replace('slotid_wardrobe_', '')
    return SLOT_EN.get(s, s or 'unknown slot')


def table():
    out = {}
    for line in (ROOT / 'hashdb' / 'garderobe_noms.tsv').read_text(encoding='utf-8').splitlines()[1:]:
        c = line.split('\t')
        out[int(c[0])] = (c[2], c[3], c[5])
    return out


def fr(name, label):
    if label:
        return label
    m = re.match(r'garment_s01_([a-z]+)_([fm])r1_(\d+)_(\d+)', name)
    if not m:
        return name
    return '%s (modele %d, couleur %d)' % (FR.get(m.group(1), m.group(1)), int(m.group(3)), int(m.group(4)))


def slot_fr(slot):
    s = slot.split(' [')[0].replace('slotid_wardrobe_', '')
    return SLOT_FR.get(s, s or 'emplacement inconnu')


def main():
    T = table()
    ents, secs, *_ = money._load(Path(sys.argv[1]).read_bytes())
    pa = json.loads(secs[money._sec(ents, 0x9653b39d)])['$0x7a47cb05']['$0x9653b39d']
    pso = next(v for v in pa.values() if isinstance(v, list))
    out = ['# Tenues a identifier', '',
           'Pour chaque tenue : ce que je reconnais, puis les pieces sans nom avec leur emplacement.',
           'Retrouve la tenue dans la garde-robe et dis-moi ce que sont les pieces inconnues (ex. « 1a2b3c4d = bracelet cuir noir »).', '']
    big = []
    for ch in pso:
        who = O.PERSO.get(ch.get('$key'), '?')
        saved = next(v for v in ch.values() if isinstance(v, list) and v and isinstance(v[0], dict) and O.PARTS in v[0])
        out += ['## %s' % who, '']
        n = 0
        for i, o in enumerate(saved):
            parts = [O.hx(p.get(O.GARMENT)) for p in o.get(O.PARTS, [])]
            unknown = [u for u in parts if not T.get(u, ('',))[0]]
            if not unknown:
                continue
            if len(parts) > 15:
                big.append((who, i, len(parts), len(unknown)))
                continue
            n += 1
            known = [fr(*T[u][:2]) for u in parts if T.get(u, ('',))[0]]
            out.append('**Tenue %d** : %s' % (n, ', '.join(known) or '(rien de reconnu)'))
            for u in unknown:
                out.append('- `%08x` : %s' % (u, slot_fr(T.get(u, ('', '', ''))[2])))
            out.append('')
    if big:
        out += ['## Tenues speciales (beaucoup de pieces inconnues)', '']
        out += ['- %s : %d pieces dont %d inconnues (tenue de mission ou de scene, pas a identifier)' % (w, n, u) for w, i, n, u in big]
    Path(sys.argv[2]).write_text('\n'.join(out) + '\n', encoding='utf-8')
    print('ecrit', sys.argv[2])


if __name__ == '__main__':
    main()
