import sys, json
sys.path.insert(0,'tools'); sys.path.insert(0,'repo/engine')
import money, hashnames as H
from pathlib import Path
DESC = {  # description en francais : ce que la section contient (connu ou deduit)
 'd3f59a5e': 'Inventaires : 21 (Lucia, Jason, 16 emplacements vehicules...). Garde-robe, armes, munitions, argent liquide, "Mes vehicules"',
 '0635cbd9': 'Stats : 23 760 valeurs (stat x objet x proprietaire), argent gagne, kills, temps, niveaux cardio/muscle/concentration',
 'e4fcc5fa': 'Collectibles : 722 uniques (5 = ramasse) + 887 repetables (5 = trouve, 7 = rendu)',
 'dbf71c51': 'Decouvertes : 7 types, dont vehicules vus (type 3)',
 '6df5d2cf': 'Catalogue Unlock bloc 0 (14 = acquis)', '7f587594': 'Catalogue Unlock bloc 1', '038b7dfc': 'Catalogue Unlock bloc 2 (vide)', '84ca8078': 'Catalogue Unlock bloc 3 (vide)',
 '148e710f': 'Unlocks marques "nouveau"', '749dffa7': 'Delais (cooldowns) des evenements / familles', 'f3401149': 'Delais par instance', 'bc20f32c': 'Lieux dynamiques',
 '7e56d644': 'Vehicles : 8 blocs {id, version, crc32, bytes} (modele offset 20, pieces en hash)', '9653b39d': 'Apparence : tenues enregistrees (31/perso), look actuel (23 kits), armure, salete/sueur',
 'e528fe31': 'Joueur : perso joue, Position x/y/z, sante', 'ec2a7ce9': 'Point de reapparition : LastSavePosition (= position joueur)',
 '5299e475': 'Missions et taches terminees (160)', '940e954d': 'Decouverte des missions/taches (y compris en attente)', 'd9851844': 'Graphe de l histoire (2 800 noeuds) - ne pas toucher',
 'e20d2759': 'Derniers objets utilises par categorie', '46f14889': 'Physique : niveaux (copie des stats) et historique d entrainement', 'dee848ca': 'Operations de gangs (29) et gangs (15)',
 '6296c122': 'Releves BuckMe (banque)', '72194fcc': 'Garages (vide)', 'e576e2f2': 'Liste de 49 elements (inconnu)', 'bb410330': 'Liste de 5 elements (inconnu)',
 'c2789fda': 'Listes vides (inconnu)', 'a9bfefa7': 'Liste vide (inconnu)', 'c99f0815': 'Petit bloc (inconnu)', '6ac593ca': 'Brouillard de carte (889 regions)',
 '39f9d084': 'Suivi des vehicules perso (position du vehicule perso)', '3a4cbf5d': 'Braquages (historique des lieux)', '56e4cf96': 'Persos : decals (blessures, sang), morts',
}
ents, secs, *_ = money._load(Path(sys.argv[1]).read_bytes())
out = ['# Carte de la save (SARC0014)', '', '| Section | Nom | Taille | Contenu |', '|---|---|---|---|']
for e, s in zip(ents, secs):
    h = '%08x' % e[0]
    nm = (H.label(H.SECTIONS, e[0]) or '').split(' [')[0]
    out.append('| `%s` | %s | %d Ko | %s |' % (h, nm or '-', max(1, len(s) // 1024), DESC.get(h, '')))
Path(sys.argv[2]).write_text('\n'.join(out) + '\n', encoding='utf-8')
print('ecrit', sys.argv[2], len(ents), 'sections,', sum(1 for e in ents if '%08x' % e[0] in DESC), 'decrites')
