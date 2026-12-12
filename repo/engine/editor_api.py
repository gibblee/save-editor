"""API de l'editeur : chaque modification passe par un outil deja valide (tools/*.py), sur une COPIE de travail.

Copie de travail d'un slot : <session>/work/<slot>/v<N>.sav (v0 = save dechiffree telle que telechargee).
Une modif ecrit v<N+1> via l'outil (qui verifie apres ecriture) ; « annuler » supprime la derniere version.
« Preparer l'envoi » passe la derniere version a app.job_patch_file (controles, rechiffrement GarlicSaves, import).
Rien n'est jamais envoye a la PS5 ici : l'envoi reste /api/upload, lance par toi.
"""
import json, re, shutil, subprocess, sys, time
from pathlib import Path

import editor_data as ED

TOOLS = ED.TOOLS
HEX = re.compile(r'^[0-9a-f]{8}$')
NAME = re.compile(r'^[a-z0-9_]{1,80}$')
OWNERS = ('charjason', 'charlucia')


def _hex(v):
    v = str(v).lower().replace('0x', '')
    if not HEX.match(v):
        raise ValueError('8-digit hex code expected')
    return v


def _name(v):
    v = str(v).lower()
    if not NAME.match(v):
        raise ValueError('invalid name')
    return v


def _code(v):
    """Code de piece : hexadecimal sur 8 chiffres, ou nom interne (ex. garment_s01_costumeanimal_mr1_000_001) converti en hash joaat."""
    s = str(v).strip().lower()
    if HEX.match(s.replace('0x', '')):
        return s.replace('0x', '')
    if not NAME.match(s):
        raise ValueError('invalid code or name: %s' % s[:40])
    h = 0
    for c in s.encode():
        h = (h + c) & 0xffffffff; h = (h + (h << 10)) & 0xffffffff; h ^= h >> 6
    h = (h + (h << 3)) & 0xffffffff; h ^= h >> 11; h = (h + (h << 15)) & 0xffffffff
    return '%08x' % h


def _owner(v):
    if v not in OWNERS:
        raise ValueError('invalid character')
    return v


def command(op, a):
    """Liste d'arguments de l'outil pour une operation (src et dst ajoutes ensuite). Aucune chaine passee a un shell."""
    if op == 'add_garment':
        return ['wardrobe.py', 'add', '{src}', '{dst}', '--inv', str(int(a['inv']) if int(a['inv']) in (0, 1) else 0 / 0), '--item', str(int(a['item']))], \
            'Added %s to the wardrobe' % a.get('title', a['item'])
    if op == 'outfit_swap':
        return ['jsav_edit.py', 'outfit', '{src}', '{dst}', '--owner', _owner(a['owner']), '--outfit', '0x' + _hex(a['outfit']),
                '--from', _hex(a['from']), '--to', _hex(a['to'])], 'Outfit %s: %s replaced' % (a['outfit'], a.get('title', a['from']))
    if op == 'outfit_strip':
        keep = ','.join(_hex(x) for x in a['keep'])
        return ['jsav_edit.py', 'outfit-strip', '{src}', '{dst}', '--owner', _owner(a['owner']), '--outfit', '0x' + _hex(a['outfit']), '--keep', keep], \
            'Outfit %s: pieces removed' % a['outfit']
    if op == 'outfit_inject':
        add = [_code(x) for x in a['add']]
        rem = [_hex(x) for x in a.get('remove', [])]
        if not 1 <= len(add) <= 10:
            raise ValueError('1 to 10 codes to add')
        return ['outfit_inject.py', '{src}', '{dst}', '--owner', _owner(a['owner']), '--outfit', '0x' + _hex(a['outfit']), '--add', ','.join(add)] + \
            (['--remove', ','.join(rem)] if rem else []), 'Outfit %s: code(s) %s injected' % (a['outfit'], ', '.join(add))
    if op == 'outfit_restore':
        f = (ED.WORK / a['from']).resolve()
        if ED.WORK.resolve() not in f.parents or not f.is_file():
            raise ValueError('unknown save')
        return ['outfit_restore.py', '{src}', '{dst}', '--from-save', str(f)] + (['--owner', _owner(a['owner'])] if a.get('owner') else []), \
            'Outfits restored from %s' % a['from']
    if op == 'hexwrite':
        off = int(a['offset'])
        hx = re.sub(r'\s', '', str(a['hex'])).lower()
        if off < 0 or not re.fullmatch(r'([0-9a-f]{2}){1,256}', hx):
            raise ValueError('invalid hex bytes')
        return ['hex_write.py', '{src}', '{dst}', '--offset', str(off), '--hex', hx], 'Hex: %d byte(s) at 0x%X' % (len(hx) // 2, off)
    if op == 'vehplate':
        p = str(a['plate']).upper()
        if not re.fullmatch(r'[A-Z0-9 ]{1,8}', p):
            raise ValueError('plate: 1 to 8 characters A-Z, 0-9 or space')
        return ['veh_plate.py', '{src}', '{dst}', '--model', _name(a['model']), '--plate', p], 'Plate %s: %s' % (a['model'], p.strip())
    if op == 'collect':                # 03/12 : tout collectible connu (collect_flag.py refuse les noms inconnus)
        n = _name(a['name'])
        flag = '0' if a.get('found') is False else '5'
        return ['collect_flag.py', '{src}', '{dst}', '--name', n, '--flag', flag], ('Found: %s' if flag == '5' else 'Not found: %s') % n
    if op == 'collect_set':            # 03/12 : « Mark all found » d'un set
        cat = str(a['category'])
        if not re.fullmatch(r"[A-Za-z0-9 '\-]{1,40}", cat):
            raise ValueError('invalid set')
        return ['collect_flag.py', '{src}', '{dst}', '--category', cat, '--flag', '5'], 'All found: %s' % cat
    if op == 'veh_paint':              # 03/12 : couleurs du vehicule (tools/veh_paint.py, pas teste en jeu)
        if a['part'] not in ('body', 'finish', 'interior', 'stitching', 'wheel'):
            raise ValueError('invalid colour part')
        return ['veh_paint.py', '{src}', '{dst}', '--vid', '0x' + _hex(a['vid']), '--part', a['part'], '--to', '0x' + _hex(a['to'])], \
            'Colour %s, %s: %s' % (a.get('title') or a['vid'], a['part'], a.get('colour') or a['to'])
    if op == 'time_set':               # 03/12 : date, heure et saison (tools/time_set.py, pas teste en jeu)
        args, parts = ['time_set.py', '{src}', '{dst}'], []
        for k in ('hour', 'minute', 'second', 'day', 'month', 'year'):
            if a.get(k) is not None:
                args += ['--' + k, str(int(a[k]))]
        if a.get('season'):
            if a['season'] not in ('autumn', 'winter'):
                raise ValueError('season: autumn or winter')
            args += ['--season', a['season']]
        t = a
        return args, 'In-game time: %02d/%02d/%d %02d:%02d%s' % (int(t['day']), int(t['month']), int(t['year']), int(t['hour']), int(t['minute']),
                                                                 ', ' + t['season'] if t.get('season') else '')
    if op in ('veh_move', 'veh_remove'):   # 03/12 : tools/veh_manage.py, pas teste en jeu
        args = ['veh_manage.py', '{src}', '{dst}', op[4:], '--vid', '0x' + _hex(a['vid'])]
        if op == 'veh_move':
            args += ['--garage', '0x' + _hex(a['garage'])]
            return args, 'Vehicle moved: %s -> garage %s' % (a.get('title') or a['vid'], _hex(a['garage']))
        return args, 'Vehicle removed: %s' % (a.get('title') or a['vid'])
    if op == 'kit_swap':
        return ['kit_swap.py', '{src}', '{dst}', '--owner', _owner(a['owner']), '--outfit', '0x' + _hex(a['outfit']),
                '--from', _hex(a['from']), '--to', _hex(a['to'])], 'Body kit %s: %s -> %s' % (a['outfit'], a['from'], a['to'])
    if op == 'level':
        if a['what'] not in ('cardio', 'focus', 'muscle'):
            raise ValueError('invalid level')
        v = int(a['value'])
        if not 0 <= v <= 10:
            raise ValueError('level must be 0 to 10')
        return ['jsav_edit.py', 'level', '{src}', '{dst}', '--what', a['what'], '--owner', _owner(a['owner']), '--value', str(v)], \
            '%s level of %s: %d' % (a['what'], a['owner'], v)
    if op == 'stat':
        args = ['jsav_edit.py', 'stat', '{src}', '{dst}', '--stat', _name(a['stat']), '--owner', _name(a['owner']), '--value', str(a['value'])]
        if a.get('item'):
            args[6:6] = ['--item', _name(a['item'])]
        if not re.match(r'^(-?\d+(\.\d+)?|true|false)$', str(a['value']).lower()):
            raise ValueError('invalid value')
        return args, 'Stat %s %s %s : %s' % (a['stat'], a.get('item', ''), a['owner'], a['value'])
    if op == 'ammo':
        q = int(a['qty'])
        if not 0 <= q <= 9999:
            raise ValueError('invalid quantity')
        return ['jsav_edit.py', 'ammo', '{src}', '{dst}', '--inv', str(int(a['inv'])), '--ammo', _name(a['ammo']), '--qty', str(q)], \
            'Ammo %s: %d' % (a['ammo'], q)
    if op == 'teleport':
        if a.get('from'):
            f = (ED.WORK / a['from']).resolve()
            if ED.WORK.resolve() not in f.parents or not f.is_file():
                raise ValueError('unknown save')
            return ['jsav_edit.py', 'teleport', '{src}', '{dst}', '--from-save', str(f)], 'Position taken from %s' % a['from']
        xyz = [float(a['x']), float(a['y']), float(a['z'])]
        return ['jsav_edit.py', 'teleport', '{src}', '{dst}', '--to', ','.join('%.6f' % v for v in xyz)], 'Position %.1f, %.1f, %.1f' % tuple(xyz)
    if op == 'veh_addpart':            # 03/12 : car editor, piece ajoutee la ou rien n'est monte (Save Garage, pas teste en jeu)
        if not re.fullmatch(r'[a-z0-9_]{2,60}', a.get('slot', '')):
            raise ValueError('bad slot')
        return ['veh_addpart.py', '{src}', '{dst}', '--vid', '0x' + _hex(a['vid']), '--part', _name(a['part']), '--slot', a['slot']],             'Part added to %s: %s' % (a.get('model', 'vehicle'), a.get('title', a['part']))
    if op == 'vehpart':
        return ['jsav_edit.py', 'vehpart', '{src}', '{dst}', '--model', _name(a['model']), '--from', _name(a['from']), '--to', _name(a['to'])], \
            'Vehicle %s: %s -> %s' % (a['model'], a['from'], a['to'])
    if op == 'worst_save':                  # 09/12 : tout au minimum (tools/worst_save.py), argent negatif permis
        cash, bank = int(a.get('cash', -20000)), int(a.get('bank', -1000000))
        if not (-8000000 <= cash <= 20000 and -8000000 <= bank <= 8000000):
            raise ValueError('amounts out of range')
        return ['worst_save.py', '{src}', '{dst}', '--cash', str(cash), '--bank', str(bank)] + (['--keep-cars'] if a.get('keepCars') else []),             'Worst save: everything at the minimum (cash %d, bank %d%s)' % (cash, bank, ', cars kept' if a.get('keepCars') else ', cars removed')
    if op == 'sg_max':
        parts = [p for p in a.get('parts', []) if p in ('ammo', 'guns', 'completion', 'cheats', 'world', 'clothing', 'consumables', 'awards', 'garages')]
        if not parts:
            raise ValueError('choose at least one part')
        extra = ['--cheats-early'] if a.get('cheatsEarly') else []
        if a.get('luciaMuscle') is not None:
            m = int(a['luciaMuscle'])
            if not 0 <= m <= 4:
                raise ValueError('strength 0 to 4')
            extra += ['--lucia-muscle', str(m)]
        return ['sg_apply.py', '{src}', '{dst}', '--parts', ','.join(parts)] + extra, 'Save Garage max: %s' % ', '.join(parts)
    if op == 'all_cosmetics':      # 12/12 : tout le catalogue cosmetique de Save Garage (tools/all_cosmetics.py)
        return ['all_cosmetics.py', '{src}', '{dst}', '--items'] + (['--story'] if a.get('story') else []) + (['--shops'] if a.get('shops') else []), \
            'Every cosmetic item' + (', story items' if a.get('story') else '') + (', hair, make-up, nails and tattoos' if a.get('shops') else '')
    if op == 'free_stall':         # 12/12 : stand du Mud Club (Thrillbillies) : rendre ses vetements a acheter
        return ['all_cosmetics.py', '{src}', '{dst}', '--stall'], 'Mud Club stall clothes taken out'
    if op == 'mask_wheel':         # 13/12 : masques speciaux sur la roue d'equipement (tools/mask_wheel.py)
        who, ids = a['who'], [_hex(x) for x in a.get('ids', [])]
        if who not in ('jason', 'lucia') or not 1 <= len(ids) <= 3:
            raise ValueError('pick 1 to 3 masks')
        return ['mask_wheel.py', '{src}', '{dst}', '--' + who, ','.join(ids), '--' + ('lucia' if who == 'jason' else 'jason'), ''], \
            'Masks on %s’s wheel: %d' % (who.capitalize(), len(ids))
    if op == 'body':               # 13/12 : force et poids ensemble (tools/sg_body.py)
        who, args = a['who'], []
        if who not in ('jason', 'lucia'):
            raise ValueError('bad character')
        for k, top in (('muscle', 4 if who == 'lucia' else 3), ('weight', 3)):
            if a.get(k) is not None:
                if not 0 <= int(a[k]) <= top:
                    raise ValueError('%s 0 to %d' % (k, top))
                args += ['--' + k, str(int(a[k]))]
        if not args:
            raise ValueError('nothing to change')
        return ['sg_body.py', '{src}', '{dst}', '--who', who] + args, 'Body of %s: %s' % (who.capitalize(), ' '.join(args).replace('--', ''))
    if op == 'sg_look':            # 12/12 : costume ou masque d'un autre perso dans une tenue sauvegardee
        who = a['who']
        if who not in ('jason', 'lucia'):
            raise ValueError('bad character')
        if a.get('fill'):
            return ['all_cosmetics.py', '{src}', '{dst}', '--fill', who], '%s: costumes in every free outfit slot' % who.capitalize()
        if not re.fullmatch(r'[a-z-]{4,40}', a.get('look', '')):
            raise ValueError('bad look')
        return ['all_cosmetics.py', '{src}', '{dst}', '--looks', '%s:%s:%s' % (who, a['look'], _hex(a['target']))], \
            'Outfit %s -> %s (%s)' % (a.get('title', a['look']), a['target'], who)
    if op == 'wardrobe_all':
        who = [w for w in a.get('who', ['lucia', 'jason']) if w in ('lucia', 'jason')]
        if not who:
            raise ValueError('choose a character')
        return ['wardrobe_all.py', '{src}', '{dst}', '--who', ','.join(who)], 'All clothing unlocked: %s' % ', '.join(who)
    if op == 'veh_add':
        g = _hex(a['garage'])
        args = ['veh_add.py', '{src}', '{dst}', '--preset', str(a['preset']), '--garage', '0x' + g]
        if a.get('plate'):
            p = str(a['plate']).upper()
            if not re.fullmatch(r'[A-Z0-9 ]{1,8}', p):
                raise ValueError('plate: 1 to 8 characters A-Z, 0-9 or space')
            args += ['--plate', p]
        return args, 'Vehicle added: %s (garage %s)' % (a['preset'], g)
    if op == 'give_item':          # 02/12 : vetement du catalogue du jeu (ligne de garde-robe + drapeau Unlock 14)
        if a['who'] not in ('jason', 'lucia'):
            raise ValueError('bad character')
        return ['give_item.py', '{src}', '{dst}', '--who', a['who'], '--item', _hex(a['item'])], \
            '%s: %s' % (a['who'].capitalize(), a.get('title', a['item']))
    if op == 'unlock_all':         # 02/12 : vetements caches de la garde-robe (drapeau 0) -> valeur de la save 100 %, sinon 14
        who = [w for w in a.get('who', ['lucia', 'jason']) if w in ('lucia', 'jason')]
        if not who:
            raise ValueError('choose a character')
        donor = ED.WORK / 'test' / 'final_0112' / 'fin.sav'
        return ['unlock_copy.py', '{src}', '{dst}', '--fill', '14', '--who', ','.join(who)] + (['--from', str(donor)] if donor.is_file() else []), \
            'Hidden clothing unlocked: %s' % ', '.join(who)
    if op == 'xeno_outfit':
        if a['char'] not in ('jason', 'lucia'):
            raise ValueError('bad character')
        return ['xeno_outfit.py', '{src}', '{dst}', '--char', a['char'], '--pack', '0x' + _hex(a['pack']), '--target', '0x' + _hex(a['target'])], \
            'Modded outfit %s -> %s (%s)' % (a.get('title', a['pack']), a['target'], a['char'])
    raise ValueError('unknown operation')


class Editor:
    def __init__(self, app):
        self.app = app

    def slot(self, name):
        s = next((x for x in self.app.STATE['slots'] if x['file'] == name), None)
        if not s:
            raise self.app.Fail('bad_slot', name)
        return s

    def wdir(self, name):
        return Path(self.app.STATE['session']) / 'work' / name

    def versions(self, name):
        d = self.wdir(name)
        return sorted(d.glob('v*.sav'), key=lambda p: int(p.stem[1:])) if d.is_dir() else []

    def current(self, name):
        v = self.versions(name)
        if v:
            return v[-1]
        s = self.slot(name)
        return Path(s['dir']) / s['inner']

    def log(self, name):
        f = self.wdir(name) / 'edits.json'
        return json.loads(f.read_text(encoding='utf-8')) if f.exists() else []

    def data(self, name):
        if name == 'preview' and not self.app.STATE.get('session') and self.app.PREVIEW_SAVE and self.app.PREVIEW_ON:
            out = ED.build(self.app.PREVIEW_SAVE)          # 03/12 : apercu en lecture seule
            out.update(slot='preview', edits=[], preview=True)
            return out
        if not self.app.STATE.get('session'):
            raise self.app.Fail('no_session')
        out = ED.build(str(self.current(name)))
        out['slot'] = name
        out['edits'] = self.log(name)
        out['redo'] = [x['entries'][-1]['label'] for x in self._redo(name) if x['entries']]
        return out

    def hex(self, name, off=0, length=512, find=None, after=-1):
        """Vue hex de la copie de travail (lecture seule) : 16 octets par ligne, ou recherche d'un texte/hexa."""
        if not self.app.STATE.get('session'):
            raise self.app.Fail('no_session')
        b = self.current(name).read_bytes()
        hits = None
        if find:
            q = str(find)
            needle = bytes.fromhex(q[4:].replace(' ', '')) if q.startswith('hex:') else q.encode('utf-8')
            if not needle:
                raise self.app.Fail('bad_query', 'empty search')
            hits, p = [], b.find(needle, max(0, int(after) + 1))
            while p >= 0 and len(hits) < 200:
                hits.append(p); p = b.find(needle, p + 1)
            if hits:
                off = hits[0] - hits[0] % 16
        off = max(0, min(int(off) - int(off) % 16, len(b) - 1))
        length = max(16, min(int(length), 4096))
        rows = []
        for o in range(off, min(off + length, len(b)), 16):
            ch = b[o:o + 16]
            rows.append([o, ch.hex(), ''.join(chr(c) if 32 <= c < 127 else '.' for c in ch)])
        try:
            import hex_write
            sec = hex_write.section_at(b, off)
        except Exception:
            sec = None
        return {'size': len(b), 'offset': off, 'rows': rows, 'hits': hits, 'section': '%08x' % sec[0] if sec else 'header / table'}

    def twins(self, name, owner, key):
        """Autres tenues du meme perso avec exactement les memes pieces (le jeu peut afficher la jumelle)."""
        import money
        b = self.current(name).read_bytes()
        ents, secs, *_ = money._load(b)
        pa = json.loads(secs[money._sec(ents, 0x9653b39d)])['$0x7a47cb05']['$0x9653b39d']
        ch = next((c for c in next(v for v in pa.values() if isinstance(v, list)) if c.get('$key') == ED.JE.PERSO_KEY[owner]), {})
        saved = next((v for v in ch.values() if isinstance(v, list) and v and isinstance(v[0], dict) and ED.JE.OUTFIT_PARTS in v[0]), [])
        sig = {o['$key'].lower(): [ED.u32(p.get(ED.JE.OUTFIT_GARMENT)) for p in o.get(ED.JE.OUTFIT_PARTS, [])] for o in saved}
        me = sig.get(('0x' + _hex(key)).lower())
        return [k for k, v in sig.items() if v == me and k != ('0x' + _hex(key)).lower()] if me else []

    def apply(self, name, op, args):
        if self.app.JOB['status'] == 'running':
            raise self.app.Fail('busy')
        if op in ('outfit_swap', 'outfit_strip', 'outfit_inject') and not args.get('_twin'):
            twins = self.twins(name, _owner(args['owner']), args['outfit'])
            group = time.time()
            r = self._apply(name, op, dict(args, _group=group))
            for k in twins:
                self._apply(name, op, dict(args, outfit=k, _twin=True, _group=group))
            if twins:
                r['label'] += ' (+ %d identical outfit(s))' % len(twins)
            return r
        return self._apply(name, op, args)

    def _apply(self, name, op, args):
        d = self.wdir(name); d.mkdir(parents=True, exist_ok=True)
        if not args.get('_twin'):
            self._clear_redo(name)
        if op == 'money':
            return self.apply_money(name, args)
        argv, label = command(op, args)
        vs = self.versions(name)
        if not vs:
            s = self.slot(name)
            shutil.copyfile(Path(s['dir']) / s['inner'], d / 'v0.sav')
            vs = self.versions(name)
        src, dst = vs[-1], d / ('v%d.sav' % (int(vs[-1].stem[1:]) + 1))
        argv = [str(TOOLS / argv[0])] + [x.format(src=str(src), dst=str(dst)) for x in argv[1:]]
        p = subprocess.run([sys.executable] + argv, capture_output=True, text=True, timeout=600, cwd=str(ED.ROOT))
        text = (p.stdout + p.stderr).strip()
        if p.returncode != 0 or not dst.exists():
            for f in d.glob('*.ECHEC'):
                f.unlink()
            if dst.exists():
                dst.unlink()
            raise self.app.Fail('edit_failed', text.splitlines()[-1] if text else 'failed')
        log = self.log(name)
        log.append({'op': op, 'label': label + (' (identical outfit)' if args.get('_twin') else ''), 't': time.time(), 'group': args.get('_group'),
                    'detail': text.splitlines()[-1] if text else ''})
        (d / 'edits.json').write_text(json.dumps(log, ensure_ascii=False), encoding='utf-8')
        return {'ok': True, 'label': label}

    def apply_money(self, name, args):
        """Argent : money.patch, l'editeur d'origine (teste sur PS5 par son auteur), sur la copie de travail."""
        import money
        d = self.wdir(name)
        vs = self.versions(name)
        if not vs:
            s = self.slot(name)
            shutil.copyfile(Path(s['dir']) / s['inner'], d / 'v0.sav')
            vs = self.versions(name)
        src = vs[-1]
        changes = [dict({'inv': int(c['inv']), 'idx': int(c['idx']), 'value': int(c['value']), 'newValue': int(c['newValue'])}, **({'src': c['src']} if c.get('src') else {}))
                   for c in args.get('changes', []) if int(c['newValue']) != int(c['value'])]
        if not changes or any(not -8000000 <= c['newValue'] <= 8000000 for c in changes):     # 09/12 : negatif permis (demande du joueur)
            raise self.app.Fail('no_change', 'amount must be -8,000,000 to 8,000,000')
        try:
            data, plog = money.patch(src.read_bytes(), changes)
        except money.SaveError as e:
            raise self.app.Fail('edit_failed', 'money: %s' % e)
        after = {(i['inv'], i['idx']): i['value'] for i in money.scan(data)['items']}
        bad = [c for c in changes if after.get((c['inv'], c['idx'])) is None]
        if bad:
            raise self.app.Fail('edit_failed', 'money: could not read back')
        dst = d / ('v%d.sav' % (int(src.stem[1:]) + 1))
        dst.write_bytes(data)
        label = 'Money: ' + ', '.join('%s %s -> %s' % (c.get('label', ''), '{:,}'.format(c['value']).replace(',', ' '), '{:,}'.format(after[(c['inv'], c['idx'])]).replace(',', ' '))
                                         for c in [dict(c, label=next((x.get('label', '') for x in args['changes'] if int(x['idx']) == c['idx'] and int(x['inv']) == c['inv']), '')) for c in changes])
        log = self.log(name)
        log.append({'op': 'money', 'label': label, 't': time.time(), 'detail': '; '.join(map(str, plog))[:300]})
        (d / 'edits.json').write_text(json.dumps(log, ensure_ascii=False), encoding='utf-8')
        return {'ok': True, 'label': label}

    def undo(self, name):
        vs = self.versions(name)
        if len(vs) <= 1:
            raise self.app.Fail('nothing_to_undo')
        log = self.log(name)
        group = log[-1].get('group') if log else None
        count = 1
        while group is not None and count < len(log) and log[-1 - count].get('group') == group:
            count += 1                      # une modif de tenue et ses jumelles s'annulent ensemble
        rd = self.wdir(name) / 'redo'; rd.mkdir(exist_ok=True)     # 03/12 : gardees pour « refaire » (Ctrl+Y)
        stack = self._redo(name)
        files = []
        for v in vs[-count:]:
            v.replace(rd / v.name); files.append(v.name)
        stack.append({'files': files, 'entries': log[-count:]})
        (rd / 'stack.json').write_text(json.dumps(stack, ensure_ascii=False), encoding='utf-8')
        log = log[:-count]
        (self.wdir(name) / 'edits.json').write_text(json.dumps(log, ensure_ascii=False), encoding='utf-8')
        return {'ok': True}

    def _redo(self, name):
        f = self.wdir(name) / 'redo' / 'stack.json'
        return json.loads(f.read_text(encoding='utf-8')) if f.exists() else []

    def _clear_redo(self, name):
        shutil.rmtree(self.wdir(name) / 'redo', ignore_errors=True)

    def redo(self, name):
        """Remet la derniere modif annulee : les fichiers deja verifies reviennent tels quels."""
        stack = self._redo(name)
        if not stack:
            raise self.app.Fail('nothing_to_redo')
        top = stack.pop()
        d, rd = self.wdir(name), self.wdir(name) / 'redo'
        vs = self.versions(name)
        nxt = int(vs[-1].stem[1:]) + 1 if vs else 0
        if [int(Path(f).stem[1:]) for f in top['files']] != list(range(nxt, nxt + len(top['files']))):
            self._clear_redo(name)
            raise self.app.Fail('nothing_to_redo', 'the copy changed since the undo')
        for f in top['files']:
            (rd / f).replace(d / f)
        log = self.log(name) + top['entries']
        (d / 'edits.json').write_text(json.dumps(log, ensure_ascii=False), encoding='utf-8')
        (rd / 'stack.json').write_text(json.dumps(stack, ensure_ascii=False), encoding='utf-8')
        return {'ok': True, 'label': top['entries'][-1]['label'] if top['entries'] else ''}

    def reset(self, name):
        shutil.rmtree(self.wdir(name), ignore_errors=True)
        return {'ok': True}

    def prepare(self, name):
        vs = self.versions(name)
        if len(vs) <= 1:
            raise self.app.Fail('no_change')
        path = str(vs[-1])
        ops = {e.get('op') for e in self.log(name)}
        trusted = 'save_garage' in ops         # 12/12 : versions reprises de l'onglet Save Garage (sgbridge.py)
        allow_money = trusted or bool(ops & {'money', 'worst_save'})
        return self.app.start_job('patch', lambda: self.app.job_patch_file(name, path, allow_money, trusted))
