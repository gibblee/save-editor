"""Prepare l'envoi d'un fichier dechiffre modifie (ex. sortie verifiee de tools/wardrobe.py add) via l'app locale.

L'app (engine/main.py) doit tourner et une save doit avoir ete telechargee dans cette session.
Ce script appelle /api/patch_file : controles (meme slot, <= 3 sections changees, structure JSON identique,
argent inchange) -> rechiffrement GarlicSaves -> import dans la bibliotheque de transfert.
Il N'ENVOIE RIEN a la PS5 : l'envoi reste le bouton d'envoi de l'app (/api/upload), apres ta confirmation.

Usage : python tools/prepare_upload.py <sdimg_SAVEDATASARCxxxx> <fichier modifie>
"""
import json, sys, time, urllib.request
from pathlib import Path

API = 'http://127.0.0.1:46606/api/'


def call(path, body=None):
    req = urllib.request.Request(API + path, data=json.dumps(body or {}).encode() if body is not None else None,
                                 headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        return json.loads(e.read() or b'{}') | {'http': e.code}


def main():
    slot, f = sys.argv[1], Path(sys.argv[2]).resolve()
    if f.suffix.upper() == '.ECHEC' or not f.is_file():
        sys.exit('fichier refuse : %s' % f)
    r = call('patch_file', {'slot': slot, 'path': str(f)})
    if 'error' in r:
        sys.exit('refuse par l\'app : %s %s' % (r['error'], r.get('detail', '')))
    while True:
        s = call('state')
        j = s['job']
        if j['status'] != 'running':
            break
        time.sleep(2)
    if j['status'] == 'done' and s.get('readyToUpload'):
        sl = next(x for x in s['slots'] if x['file'] == slot)
        print('PRET A ENVOYER :', slot, sl['changes'])
        print('Rien n\'a ete envoye. Pour envoyer : supprime la save sur la PS5 (apres verification de la sauvegarde PC), puis lance l\'envoi dans l\'app.')
    else:
        print('ECHEC :', j.get('status'), j.get('error'), j.get('log', [])[-5:])


if __name__ == '__main__':
    main()
