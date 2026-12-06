"""03/12 : lance le moteur en mode apercu (lecture seule) pour verifier l'interface sans session PS5."""
import os, sys, runpy
from pathlib import Path
root = Path(__file__).resolve().parents[1]
os.environ.setdefault('GSE_NO_BROWSER', '1')
os.environ.setdefault('GSE_RESTORE_HOURS', '72')
os.environ.setdefault('GSE_PREVIEW_SAVE', sys.argv[1] if len(sys.argv) > 1 else str(root / 'travail' / 'test' / 'island_0212' / 'final.sav'))
if len(sys.argv) > 2:
    os.environ['GSE_PORT'] = sys.argv[2]     # 03/12 : port a part quand l'app installee tourne deja sur 46606
sys.argv = sys.argv[:1]
eng = root / 'repo' / 'engine'
sys.path.insert(0, str(eng))
os.chdir(eng)
runpy.run_path(str(eng / 'app.py'), run_name='__main__')
