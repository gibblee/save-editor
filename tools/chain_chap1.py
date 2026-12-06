"""Chaine complete « chap 1 » sur une save dechiffree fraiche, etape par etape (une COPIE par etape dans <outdir>) :
  1. vetements de la donneuse absents ici (wardrobe_all --from)
  2. cash de Jason a 20 000 $ (seulement s'il en a moins)
  3. kit de corps de Jason (coupe) copie de la donneuse (body_copy)
  4. IDs Neon Tide (wardrobe_all --ids ids_neon.txt)
  5. IDs observes par Xeno (wardrobe_all --ids ids_xeno_obs.txt) ; --no-xeno pour sauter
  6. stats de Jason au max (sg_stats)
Seulement la garde-robe : pas de vernis / maquillage / tatouages (sg_cosmetics), a la demande du 02/12.
Controle final : app.check_patched_file(src, final, allow_money=True).
Usage : python tools/chain_chap1.py <src> <outdir> [--from travail/test/final_0112/fin.sav] [--no-xeno]
"""
import argparse, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = str(ROOT / '.venv' / 'Scripts' / 'python.exe')
IDS = ROOT / 'travail' / 'test' / 'chap1_0212'
sys.path.insert(0, str(ROOT / 'repo' / 'engine'))


def run(*args):
    r = subprocess.run([PY, *map(str, args)], cwd=str(ROOT), capture_output=True, text=True)
    out = (r.stdout + r.stderr).strip().splitlines()
    print('   ' + '\n   '.join(out[-4:]))
    if r.returncode:
        raise SystemExit('etape refusee : %s' % ' '.join(map(str, args[:1])))


SAVED = ['0x563e915a', '0x6d89bedc', '0x880274e1', '0x9c0b9d3b', '0x9dc7a0b3', '0xa1205245', '0xb8a05664', '0xca6379ea',
         '0xe251a9c6', '0xfd375f91', '0xfefd631d']   # les 11 tenues sauvegardees, dans l'ordre du jeu


def free_slots(path):
    """Emplacements de tenue sauvegardee VIDES (aucune piece) par perso, dans l'ordre du jeu."""
    import json
    sys.path.insert(0, str(ROOT / 'tools'))
    import jsav_edit as JE
    import money
    ents, secs = JE.sections(str(path))
    root = json.loads(secs[money._sec(ents, JE.SEC_APP)])['$0x7a47cb05']['$0x9653b39d']
    lk = next(k for k, v in root.items() if isinstance(v, list))
    out = {}
    for who in ('jason', 'lucia'):
        ch = next(c for c in root[lk] if c.get('$key') == JE.PERSO_KEY['char' + who])
        sk = next(k for k, v in ch.items() if isinstance(v, list) and v and isinstance(v[0], dict) and JE.OUTFIT_PARTS in v[0])
        empty = {o['$key'].lower() for o in ch[sk] if not o.get(JE.OUTFIT_PARTS)}
        out[who] = [x for x in SAVED if x in empty]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src'); ap.add_argument('outdir')
    ap.add_argument('--from', dest='donor', default=str(ROOT / 'travail/test/final_0112/fin.sav'))
    ap.add_argument('--no-xeno', action='store_true')
    a = ap.parse_args()
    src, out = Path(a.src).resolve(), Path(a.outdir).resolve()
    out.mkdir(parents=True, exist_ok=False)
    import money  # moteur de l'app

    cur = src
    def step(name):
        return out / ('%s.sav' % name)

    print('1. vetements de la donneuse'); run('tools/wardrobe_all.py', cur, step('s1'), '--from', a.donor); cur = step('s1')

    print('2. cash Jason')
    b = cur.read_bytes()
    jc = next(x for x in money.scan(b)['items'] if x['inv'] == 1 and x['kind'] == 'cash')
    if jc['value'] < 20000:
        nb, _ = money.patch(b, [{'inv': 1, 'idx': jc['idx'], 'value': jc['value'], 'newValue': 20000}])
        step('s2').write_bytes(nb); print('   %d -> 20000' % jc['value'])
    else:
        step('s2').write_bytes(b); print('   deja %d, inchange' % jc['value'])
    cur = step('s2')

    print('3. coupe / kit de corps Jason'); run('tools/body_copy.py', cur, step('s3'), '--from', a.donor); cur = step('s3')
    print('4. Neon Tide'); run('tools/wardrobe_all.py', cur, step('s4'), '--ids', IDS / 'ids_neon.txt'); cur = step('s4')
    if not a.no_xeno:
        print('5. Xeno observes'); run('tools/wardrobe_all.py', cur, step('s5'), '--ids', IDS / 'ids_xeno_obs.txt'); cur = step('s5')
    print('5b. drapeaux de deblocage des vetements (copies de la donneuse, garde-robe seulement)')
    run('tools/unlock_copy.py', cur, step('s5b'), '--from', a.donor); cur = step('s5b')
    print('5c. tete de mascotte dans la garde-robe de Jason')
    run('tools/wardrobe_all.py', cur, step('s5c'), '--ids', ROOT / 'travail/test/ids_mascot_head.txt'); cur = step('s5c')
    print('6. stats Jason au max'); run('tools/sg_stats.py', cur, step('s6')); cur = step('s6')
    # 7-8. Tenues ajoutees, UNIQUEMENT dans des emplacements vides (02/12 : une « Tenue N » avec des pieces est une vraie
    #      tenue du joueur, jamais ecrasee ; xeno_outfit refuse aussi). Ordre de priorite pour Jason :
    #      mascotte complete, boxers, super-heros probable (n° 52 Neon), puis les pieces seules de la mascotte tant qu'il reste
    #      de la place (si une piece n'a pas de place, le masque se trouve par elimination). Lucia : Colossus.
    #      Bibliotheque Neon Tide = outfit_presets.rs (clonee d'une save du jeu, « essayee en jeu »).
    free = free_slots(cur)
    print('7. tenues ajoutees (emplacements vides : Jason %d, Lucia %d)' % (len(free['jason']), len(free['lucia'])))
    MASCOT_PIECES = ('0xb6f2da7a', '0xecd49679', '0x6df7e091', '0x37d14207', '0x918a3c27')
    SUPER = ('0x72909e34:0x44e21c90,0xfc317d49:0x44e21c90,0xbdfb6b05:0x44e21c90,0xb01fda7c:0x44e21c90,0xbb95c020:0x44e21c90,'
             '0x8175868d:0x9a169951,0xe8b80b13:0x44e21c90')
    todo = [('jason', 'mascotte', ['--pack', '0x3cb9fd4b']), ('jason', 'boxers', ['--kits', '0x08006a1c:0x44e21c90']),
            ('jason', 'super-heros probable', ['--kits', SUPER])]
    todo += [('jason', 'masque de mascotte seul', ['--pack', '0x3cb9fd4b', '--only', '0xb6f2da7a'])]   # valide en jeu 02/12
    todo += [('lucia', 'Colossus', ['--pack', '0x7ef06adb'])]
    n = 0
    for who, what, args in todo:
        if not free[who]:
            print('   PAS DE PLACE pour %s (%s)' % (what, who)); continue
        slot = free[who].pop(0); n += 1
        print('   %s tenue %d (%s) <- %s' % (who, SAVED.index(slot) + 1, slot, what))
        run('tools/xeno_outfit.py', cur, step('o%d' % n), '--char', who, '--target', slot, *args); cur = step('o%d' % n)
    step('final').write_bytes(cur.read_bytes()); cur = step('final')

    import app
    print('controle app :', app.check_patched_file(src.read_bytes(), cur.read_bytes(), True))
    print('argent :', [(x['inv'], x['kind'], x['value']) for x in money.scan(cur.read_bytes())['items']])
    print('FINAL', cur)


if __name__ == '__main__':
    main()
