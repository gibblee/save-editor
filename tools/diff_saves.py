"""Compare deux fichiers JSAV dechiffres (AVANT / APRES) section par section, en JSON structure.

Usage : python tools/diff_saves.py <repo> <avant> <apres> [--max N]
Affiche, pour chaque section modifiee, les chemins JSON qui different :
  - tableau de scalaires : longueur avant/apres, elements ajoutes en fin, indices modifies
  - scalaire : ancienne -> nouvelle valeur
Lecture seule.
"""
import json, sys
from pathlib import Path

repo = Path(sys.argv[1]); sys.path.insert(0, str(repo / 'engine'))
import money  # noqa: E402

MAX = int(sys.argv[sys.argv.index('--max') + 1]) if '--max' in sys.argv else 40
out = []


def scalar(x):
    return not isinstance(x, (dict, list))


def diff(a, b, path):
    if len(out) > 4000:
        return
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a:
                out.append('%s.%s  AJOUTE  %s' % (path, k, json.dumps(b[k])[:300]))
            elif k not in b:
                out.append('%s.%s  SUPPRIME' % (path, k))
            elif a[k] != b[k]:
                diff(a[k], b[k], '%s.%s' % (path, k))
    elif isinstance(a, list) and isinstance(b, list):
        if all(scalar(x) for x in a + b):
            n = min(len(a), len(b))
            changed = [i for i in range(n) if a[i] != b[i]]
            msg = '%s  [len %d -> %d]' % (path, len(a), len(b))
            if len(b) > len(a):
                msg += '  ajoutes=%s' % json.dumps(b[len(a):][:MAX])
            if len(a) > len(b):
                msg += '  retires=%s' % json.dumps(a[len(b):][:MAX])
            if changed:
                msg += '  modifies=%s' % ', '.join('[%d] %s->%s' % (i, a[i], b[i]) for i in changed[:MAX])
                if len(changed) > MAX:
                    msg += ' ... (%d au total)' % len(changed)
            out.append(msg)
        elif len(a) == len(b):
            for i, (x, y) in enumerate(zip(a, b)):
                if x != y:
                    diff(x, y, '%s[%d]' % (path, i))
        else:
            out.append('%s  [len %d -> %d] (liste d\'objets)' % (path, len(a), len(b)))
            n = min(len(a), len(b))
            for i in range(n):
                if a[i] != b[i]:
                    diff(a[i], b[i], '%s[%d]' % (path, i))
            for i in range(n, len(b)):
                out.append('%s[%d]  AJOUTE  %s' % (path, i, json.dumps(b[i])[:400]))
    else:
        out.append('%s  %s -> %s' % (path, json.dumps(a)[:120], json.dumps(b)[:120]))


ea, sa, *_ = money._load(Path(sys.argv[2]).read_bytes())
eb, sb, *_ = money._load(Path(sys.argv[3]).read_bytes())
ia = {e[0]: s for e, s in zip(ea, sa)}
ib = {e[0]: s for e, s in zip(eb, sb)}
for h in sorted(set(ia) | set(ib)):
    if h not in ia or h not in ib:
        print('SECTION %08x presente seulement dans %s' % (h, 'APRES' if h in ib else 'AVANT')); continue
    if ia[h] == ib[h]:
        continue
    out.clear()
    diff(json.loads(ia[h]), json.loads(ib[h]), '')
    print('=== SECTION %08x  (%d -> %d octets, %d differences)' % (h, len(ia[h]), len(ib[h]), len(out)))
    for line in out[:MAX * 3]:
        print('  ' + line)
    if len(out) > MAX * 3:
        print('  ... %d lignes de plus' % (len(out) - MAX * 3))
