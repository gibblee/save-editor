"""Operations de gangs, banques et lieux (section dee848ca Enterprises) + proprietes possedees. Lecture seule.

Enterprises.Data[] : {Id (= owner_hash de hashdb/gang_operations.tsv), Status (bits), VisitIndex, horodatages
Engaged/Attacked/Robbed/Cooldown/Recovery/Restock, ...}. GangsData[] : {Id, IsKnown, Escalation*}.
Usage : python tools/gangs_report.py <fichier SARC> [sortie.md]
"""
import csv, json, sys, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'repo' / 'engine'))
sys.path.insert(0, str(Path(__file__).parent))
import money  # noqa: E402
import hashnames as H  # noqa: E402
import wardrobe as W  # noqa: E402

K = lambda k: (H.label(H.KEYS, int(k[3:], 16)) or k).split(' [')[0] if k.startswith('$0x') else k


def ts(v):
    return datetime.datetime.utcfromtimestamp(v).strftime('%Y-%m-%d') if v and v > 1_000_000_000 else ''


def bits(v):
    return ','.join(str(i) for i in range(16) if v >> i & 1)


def main():
    G = {int(r['owner_hash'], 16): r for r in csv.DictReader(open(ROOT / 'hashdb' / 'gang_operations.tsv', encoding='utf-8'), delimiter='\t')}
    ents, secs, *_ = money._load(Path(sys.argv[1]).read_bytes())
    E = json.loads(secs[money._sec(ents, 0xdee848ca)])['$0x7a47cb05']['$0xdee848ca']
    data = next(v for k, v in E.items() if K(k) == 'Data')
    out = ['# Operations (gangs, banques, lieux)', '', '| lieu | gang | type | 100 % | Status (bits) | visite | dernier braquage (date en jeu) |', '|---|---|---|---|---|---|---|']
    named = [{K(a): b for a, b in e.items()} for e in data]
    for e in sorted(named, key=lambda e: (G.get(e['Id'] & 0xffffffff, {}).get('gang', ''), G.get(e['Id'] & 0xffffffff, {}).get('map_name', ''))):
        g = G.get(e['Id'] & 0xffffffff, {})
        out.append('| %s | %s | %s | %s | %d (%s) | %s | %s |' % (g.get('map_name', '%08x' % (e['Id'] & 0xffffffff)), g.get('gang', ''), g.get('kind', ''),
                                                          g.get('counts_for_100', ''), e['Status'], bits(e['Status']), e.get('VisitIndex', ''), ts(e.get('RobbedTimestamp'))))
    inv = W.inventories(secs[money._sec(ents, 0xd3f59a5e)])
    out += ['', '# Proprietes et garages (inventaire de Lucia)', '']
    lst = inv[0]['$0xfc8f2620']
    for it in sorted({(H.label(H.ITEMS, x) or '').split(' [')[0] for x in W.data(lst['$0xbe8e255c'])}):
        if it.startswith(('property', 'garage')):
            out.append('- ' + it)
    text = '\n'.join(out) + '\n'
    if len(sys.argv) > 2:
        Path(sys.argv[2]).write_text(text, encoding='utf-8'); print('ecrit', sys.argv[2])
    else:
        print(text)


if __name__ == '__main__':
    main()
