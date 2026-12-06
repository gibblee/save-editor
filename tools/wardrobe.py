"""Editeur de garde-robe pour une save GTA VI dechiffree (fichier JSAV : SARCxxxx ou memory.dat).

Format (voir travail/ANALYSE.md) : un vetement possede = une ligne de la sous-liste garde-robe
$0x9098d12e d'un inventaire $0x789bdd41[n], plus une entree (ligne << 4) | 4 dans la liste Items $0xabb1e011.

Commandes :
  summary <fichier>                          garde-robes de chaque inventaire
  list    <fichier> --inv N                  vetements d'un inventaire
  add     <source> <destination> --inv N --item ID [--catalog DOSSIER]
          Ecrit une COPIE modifiee (destination ne doit pas exister), puis la verifie.

Garde-fou contenu payant : --item doit deja exister dans une garde-robe d'une de tes saves (dossier --catalog,
par defaut travail/). Ce sont des vetements que tu as obtenus en jeu. Un ID inconnu est refuse.
La ligne ajoutee copie le slot et les colonnes annexes d'une ligne existante du meme vetement ;
elle n'est pas portee (flag false). Le fichier est edite au niveau des octets, comme engine/money.py :
le reste du JSON n'est pas reformate.
"""
import argparse, json, random, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'repo' / 'engine'))
import money  # noqa: E402

INVS, WARDROBE, ITEMS, PARENTS = '$0x789bdd41', '$0x9098d12e', '$0xabb1e011', '$0xd558e4da'
GUID, PARENT, ITEM, SLOT, QTY, FLAG = '$0xb4bfeab1', '$0xc5730137', '$0xbe8e255c', '$0x12ae4287', '$0xe3fead7a', '$0x63b44f39'
T_WARDROBE = 4
GUID_PREFIX_BITS = 32


class EditError(Exception):
    pass


# ---------- lecture ----------

def data(x):
    if isinstance(x, dict):
        return x.get('$data', [])
    return x if isinstance(x, list) else []


def load(path):
    b = Path(path).read_bytes()
    ents, secs, gaps, head, tail = money._load(b)
    i = money._sec(ents, money.SEC_INV)
    return b, ents, secs, gaps, head, tail, i


def inventories(sec):
    return json.loads(sec)['$0x7a47cb05']['$0xd3f59a5e'][INVS]


def wardrobe(inv):
    """Lignes de la garde-robe : liste de dicts {cle JSAV: valeur}, plus 'parentGuid' et '_row'."""
    w = inv.get(WARDROBE)
    if not isinstance(w, dict):
        return None
    cols = {k: data(v) for k, v in w.items()}
    n = len(cols.get(GUID, []))
    parents = data(inv.get(PARENTS))
    rows = []
    for r in range(n):
        row = {k: v[r] for k, v in cols.items() if len(v) == n}
        p = row.get(PARENT)
        row['parentGuid'] = parents[p] if isinstance(p, int) and 0 <= p < len(parents) else None
        row['_row'] = r
        rows.append(row)
    return rows


def main_parent(rows):
    """Le conteneur garde-robe = parent le plus frequent."""
    counts = {}
    for r in rows:
        counts[r['parentGuid']] = counts.get(r['parentGuid'], 0) + 1
    return max(counts, key=counts.get)


def catalog(folder):
    """{item: ligne modele} pour tous les vetements des garde-robes trouvees sous folder."""
    out = {}
    for f in sorted(Path(folder).rglob('*')):
        if not f.is_file() or 'dec' not in f.parts or 'test' in f.parts:     # seulement les saves dechiffrees d'origine
            continue
        if not (f.name == 'memory.dat' or (f.name.startswith('SARC') and f.parent.name.endswith(f.name))):
            continue
        try:
            b, ents, secs, *_rest, i = load(f)
            for inv in inventories(secs[i]):
                for r in wardrobe(inv) or []:
                    out.setdefault(r[ITEM], dict(r, _source=str(f)))
        except (money.SaveError, ValueError, KeyError):
            continue
    return out


# ---------- edition au niveau des octets ----------

def skip_value(t, p):
    """Fin (exclue) de la valeur JSON qui commence a t[p]."""
    c = t[p:p + 1]
    if c in (b'{', b'['):
        depth, i, instr = 0, p, False
        while i < len(t):
            ch = t[i:i + 1]
            if instr:
                if ch == b'\\':
                    i += 1
                elif ch == b'"':
                    instr = False
            elif ch == b'"':
                instr = True
            elif ch in (b'{', b'['):
                depth += 1
            elif ch in (b'}', b']'):
                depth -= 1
                if depth == 0:
                    return i + 1
            i += 1
        raise EditError('json_unterminated')
    if c == b'"':
        i = p + 1
        while t[i:i + 1] != b'"':
            i += 2 if t[i:i + 1] == b'\\' else 1
        return i + 1
    i = p
    while i < len(t) and t[i:i + 1] not in (b',', b'}', b']'):
        i += 1
    return i


def members(t, start):
    """Pour l'objet qui commence a t[start] == '{' : {cle: (debut valeur, fin valeur)} au premier niveau."""
    if t[start:start + 1] != b'{':
        raise EditError('not_object')
    out, p, end = {}, start + 1, skip_value(t, start)
    while p < end - 1:
        if t[p:p + 1] in (b',', b' '):
            p += 1; continue
        k_end = skip_value(t, p)
        key = json.loads(t[p:k_end]); p = k_end + 1          # saute ':'
        v_end = skip_value(t, p)
        out[key] = (p, v_end); p = v_end
    return out


def elements(t, start):
    """Pour le tableau qui commence a t[start] == '[' : liste des (debut, fin) des elements."""
    out, p, end = [], start + 1, skip_value(t, start)
    while p < end - 1:
        if t[p:p + 1] in (b',', b' '):
            p += 1; continue
        e = skip_value(t, p); out.append((p, e)); p = e
    return out


def inv_span(t, n):
    root = members(t, 0)['$0x7a47cb05'][0]
    sec = members(t, root)['$0xd3f59a5e'][0]
    arr = members(t, sec)[INVS][0]
    return elements(t, arr)[n][0]


def array_span(t, value_start):
    """Position du '[' des donnees d'une colonne : forme {"$content":..,"$data":[..]} ou [..] direct."""
    if t[value_start:value_start + 1] == b'[':
        return value_start
    m = members(t, value_start)
    if '$data' not in m:
        raise EditError('empty_column')                     # colonne vide sans $data : cas non gere
    return m['$data'][0]


def list_insert(t, value_start, index, literal):
    """Insere literal (bytes) a la position index du tableau de la colonne."""
    a = array_span(t, value_start)
    el = elements(t, a)
    if index < len(el):
        p = el[index][0]
        return t[:p] + literal + b',' + t[p:]
    p = skip_value(t, a) - 1                                 # avant ']'
    return t[:p] + (b',' if el else b'') + literal + t[p:]


def list_replace_all(t, value_start, values):
    a = array_span(t, value_start)
    e = skip_value(t, a)
    return t[:a] + b'[' + b','.join(values) + b']' + t[e:]


def lit(v):
    return b'true' if v is True else b'false' if v is False else str(v).encode()


def fresh_guid(whole_file, rows, all_guids):
    prefixes = [r[GUID] >> GUID_PREFIX_BITS for r in rows]
    prefix = max(set(prefixes), key=prefixes.count)         # prefixe majoritaire (le jeu : 32 bits hauts communs)
    rng = random.SystemRandom()
    for _ in range(1000):
        g = (prefix << GUID_PREFIX_BITS) | rng.getrandbits(GUID_PREFIX_BITS)
        if g not in all_guids and str(g).encode() not in whole_file:
            return g
    raise EditError('no_free_guid')


def all_guids(sec):
    out = set()
    for inv in inventories(sec):
        for v in inv.values():
            if isinstance(v, dict) and GUID in v:
                out |= {x for x in data(v[GUID]) if isinstance(x, int)}
        out |= {x for x in data(inv.get(PARENTS)) if isinstance(x, int)}
    return out


def add_item(src_bytes, n, template):
    """Retourne (nouveaux octets, infos). template = ligne de garde-robe d'un vetement possede ailleurs."""
    b, ents, secs, gaps, head, tail = src_bytes
    i = money._sec(ents, money.SEC_INV)
    t = secs[i]
    inv = inventories(t)[n]
    rows = wardrobe(inv)
    if not rows:
        raise EditError('pas de garde-robe dans inv[%d]' % n)
    if any(r[ITEM] == template[ITEM] for r in rows):
        raise EditError('vetement deja possede dans inv[%d]' % n)
    wp = main_parent(rows)
    parents = data(inv.get(PARENTS))
    if wp not in parents:
        raise EditError('parent_garde_robe_absent')
    pos = max(r['_row'] for r in rows if r['parentGuid'] == wp) + 1   # comme le jeu : avant les lignes d'un autre parent
    guid = fresh_guid(b, rows, all_guids(t))
    cols = [k for k in inv[WARDROBE] if not k.startswith('_')]
    new = {}
    for k in cols:
        if k == GUID:
            new[k] = guid
        elif k == PARENT:
            new[k] = parents.index(wp)
        elif k == QTY:
            new[k] = 1
        elif k == FLAG:
            new[k] = False
        elif k in template:
            new[k] = template[k]
        else:
            raise EditError('colonne %s sans valeur modele' % k)
    # 1. colonnes de la garde-robe (de la derniere a la premiere : les positions des precedentes restent valables)
    ip = inv_span(t, n)
    wstart = members(t, ip)[WARDROBE][0]
    for k in reversed(cols):
        vstart = members(t, wstart)[k][0]
        t = list_insert(t, vstart, pos, lit(new[k]))
    # 2. registre Items : decale les lignes >= pos de la garde-robe, insere (pos << 4) | 4 au bon endroit
    ip = inv_span(t, n)
    istart = members(t, ip)[ITEMS][0]
    # Items est range par parent : comme le jeu, la nouvelle entree suit celle de la ligne pos-1
    # (dernier vetement du conteneur garde-robe), pas celles des lignes d'un autre parent.
    items = data(inventories(t)[n][ITEMS])
    prev = ((pos - 1) << 4) | T_WARDROBE
    if prev not in items:
        raise EditError('entree Items de la ligne %d introuvable' % (pos - 1))
    out = []
    for x in items:
        out.append(x + 16 if x & 15 == T_WARDROBE and x >> 4 >= pos else x)
        if x == prev:
            out.append((pos << 4) | T_WARDROBE)
    t = list_replace_all(t, istart, [lit(x) for x in out])
    secs = list(secs); secs[i] = t
    nb = money._rebuild(head, [list(e) for e in ents], secs, gaps, tail, len(b))
    return nb, {'guid': guid, 'row': pos, 'item': template[ITEM], 'slot': template.get(SLOT)}


# ---------- verification ----------

def verify(src_path, dst_path, n, info):
    """Relit la copie et controle qu'elle ne differe de la source que par le vetement ajoute."""
    sb, se, ss, *_, si = load(src_path)
    db, de, ds, *_, di = load(dst_path)            # money._load : structure JSAV valide
    problems = []
    for k, (a, c) in enumerate(zip(ss, ds)):
        json.loads(c)                               # chaque section reste du JSON valide
        if k != di and a != c:
            problems.append('section %08x modifiee' % se[k][0])
    if len(ss) != len(ds):
        problems.append('nombre de sections change')
    A, B = inventories(ss[si]), inventories(ds[di])
    if len(A) != len(B):
        problems.append('nombre d\'inventaires change')
    for m, (ia, ib) in enumerate(zip(A, B)):
        if m != n and ia != ib:
            problems.append('inv[%d] modifie' % m)
    ra, rb = wardrobe(A[n]), wardrobe(B[n])
    w = B[n][WARDROBE]
    lens = {k: len(data(v)) for k, v in w.items()}
    if len(set(lens.values())) != 1:
        problems.append('colonnes de longueurs differentes : %s' % lens)
    strip = lambda r: {k: v for k, v in r.items() if k not in ('_row', PARENT)}
    ga, gb = {r[GUID]: strip(r) for r in ra}, {r[GUID]: strip(r) for r in rb}
    added = [g for g in gb if g not in ga]
    if added != [info['guid']] or any(ga[g] != gb[g] for g in ga if g in gb) or set(ga) - set(gb):
        problems.append('lignes de garde-robe inattendues')
    newrow = next(r for r in rb if r[GUID] == info['guid'])
    if newrow['_row'] != info['row'] or newrow[ITEM] != info['item'] or newrow['parentGuid'] != main_parent(ra):
        problems.append('ligne ajoutee incorrecte')
    items = data(B[n][ITEMS])
    rows4 = [x >> 4 for x in items if x & 15 == T_WARDROBE]
    if rows4 != sorted(rows4) or sorted(rows4) != list(range(len(rb))):
        problems.append('registre Items incoherent')
    if len(items) != len(data(A[n][ITEMS])) + 1:
        problems.append('taille du registre Items')
    if money.scan(sb)['items'] != money.scan(db)['items']:
        problems.append('argent modifie')
    for k in A[n]:
        if k not in (WARDROBE, ITEMS) and A[n][k] != B[n].get(k):
            problems.append('inv[%d].%s modifie' % (n, k))
    return problems


# ---------- interface ----------

def cmd_summary(a):
    *_, secs, gaps, head, tail, i = load(a.file)
    for n, inv in enumerate(inventories(secs[i])):
        rows = wardrobe(inv)
        if rows:
            print('inv[%2d] garde-robe : %4d vetements, %d portes' % (n, len(rows), sum(1 for r in rows if r.get(FLAG) is True)))


def names():
    """{item: nom} depuis hashdb/garderobe_noms.tsv (genere par tools/name_garments.py), si present."""
    f = ROOT / 'hashdb' / 'garderobe_noms.tsv'
    out = {}
    if f.exists():
        for line in f.read_text(encoding='utf-8').splitlines()[1:]:
            c = line.split('\t')
            if len(c) > 3 and c[2]:
                out[int(c[0])] = c[2] + (' "%s"' % c[3] if c[3] else '')
    return out


def cmd_list(a):
    *_, secs, gaps, head, tail, i = load(a.file)
    rows = wardrobe(inventories(secs[i])[a.inv]) or []
    nm = names()
    for r in sorted(rows, key=lambda r: (r.get(SLOT), r['_row'])):
        print('ligne %4d  item %10d  slot %10d  porte=%-5s  %s' % (r['_row'], r[ITEM], r.get(SLOT), r.get(FLAG), nm.get(r[ITEM] & 0xffffffff, '?')))


def cmd_add(a):
    src, dst = Path(a.source).resolve(), Path(a.destination).resolve()
    if dst.exists():
        raise SystemExit('la destination existe deja : %s' % dst)
    if src == dst:
        raise SystemExit('source et destination identiques')
    cat = catalog(a.catalog)
    if a.item not in cat:
        raise SystemExit('ID %d inconnu : absent de toutes tes saves (%s). Refuse (garde-fou contenu payant).' % (a.item, a.catalog))
    template = cat[a.item]
    loaded = load(src)
    nb, info = add_item(loaded[:6], a.inv, template)
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(nb)
    problems = verify(src, dst, a.inv, info)
    print('modele : ligne %d de %s' % (template['_row'], template['_source']))
    print('ajoute : item %d, slot %s, ligne %d, guid %d, inv[%d]' % (info['item'], info['slot'], info['row'], info['guid'], a.inv))
    if problems:
        bad = dst.with_name(dst.name + '.ECHEC')
        dst.replace(bad)
        raise SystemExit('VERIFICATION ECHOUEE (copie renommee %s) :\n  ' % bad.name + '\n  '.join(problems))
    print('verification OK : seule la garde-robe de inv[%d] et son registre Items changent.' % a.inv)


def cmd_add_new(a):
    """Ajoute un objet JAMAIS possede : copie la ligne d'un vetement possede du meme emplacement (--like), change l'item.
    Experimental (objets de mission / reserves) : a valider en jeu sur copie."""
    src, dst = Path(a.source).resolve(), Path(a.destination).resolve()
    if dst.exists():
        raise SystemExit('la destination existe deja : %s' % dst)
    sys.path.insert(0, str(Path(__file__).parent))
    from name_garments import joaat
    code = lambda v: int(v, 16) if all(c in '0123456789abcdefx' for c in v.lower()) and len(v.lower().replace('0x', '')) == 8 else joaat(v)
    like, new = code(a.like), code(a.item)
    loaded = load(src)
    rows = wardrobe(inventories(loaded[2][loaded[-1]])[a.inv]) or []
    tpl = next((r for r in rows if r[ITEM] & 0xffffffff == like), None)
    if tpl is None:
        raise SystemExit('--like %08x : pas dans la garde-robe de inv[%d]' % (like, a.inv))
    template = dict(tpl)
    template[ITEM] = new - (1 << 32) if isinstance(tpl[ITEM], int) and tpl[ITEM] < 0 and new >= (1 << 31) else new
    if a.slot:                                         # emplacement impose (nom slotid_... ou hexa), pour les types jamais possedes
        sv = code(a.slot)
        template[SLOT] = sv - (1 << 32) if isinstance(tpl[SLOT], int) and tpl[SLOT] < 0 and sv >= (1 << 31) else sv
    nb, info = add_item(loaded[:6], a.inv, template)
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(nb)
    problems = verify(src, dst, a.inv, info)
    print('modele : ligne %d (item %08x, slot %s)' % (tpl['_row'], like, tpl.get(SLOT)))
    print('ajoute : item %08x, ligne %d, guid %d, inv[%d]' % (new, info['row'], info['guid'], a.inv))
    if problems:
        bad = dst.with_name(dst.name + '.ECHEC')
        dst.replace(bad)
        raise SystemExit('VERIFICATION ECHOUEE (copie renommee %s) :\n  ' % bad.name + '\n  '.join(problems))
    print('verification OK')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest='cmd', required=True)
    x = s.add_parser('summary'); x.add_argument('file'); x.set_defaults(f=cmd_summary)
    x = s.add_parser('list'); x.add_argument('file'); x.add_argument('--inv', type=int, required=True); x.set_defaults(f=cmd_list)
    x = s.add_parser('add'); x.add_argument('source'); x.add_argument('destination')
    x.add_argument('--inv', type=int, required=True); x.add_argument('--item', type=int, required=True)
    x.add_argument('--catalog', default=str(ROOT / 'travail')); x.set_defaults(f=cmd_add)
    x = s.add_parser('add-new'); x.add_argument('source'); x.add_argument('destination')
    x.add_argument('--inv', type=int, required=True); x.add_argument('--like', required=True); x.add_argument('--item', required=True)
    x.add_argument('--slot', default='')
    x.set_defaults(f=cmd_add_new)
    a = p.parse_args()
    try:
        a.f(a)
    except (EditError, money.SaveError) as e:
        raise SystemExit('erreur : %s' % e)


if __name__ == '__main__':
    main()
