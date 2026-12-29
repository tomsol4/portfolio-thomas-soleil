"""Fabrique la salle secrète de la galerie (regards/galerie/secrete/) à partir du modèle 3D de Thomas.

    python scripts/salle_secrete.py                       tout refaire, en qualité finale (une heure et demie de calcul environ)
    python scripts/salle_secrete.py --essai               la même chose en brouillon
    python scripts/salle_secrete.py --sans-lumiere        garder la lumière déjà calculée, refaire seulement le fichier du site
    python scripts/salle_secrete.py --matieres            refaire seulement ses matières (matieres.webp)
    python scripts/salle_secrete.py --modele "x.html"     repartir d'une nouvelle version de la visionneuse

Étapes : le modèle est sorti de la visionneuse → secrete_marche.py (où l'on marche) → secrete_vue.py (ce qui se voit) → secrete.py (la lumière, dans Blender)
→ regards/galerie/secrete/salle.bin.gz, que lit regards/galerie/secrete.js. Le modèle et la lumière sont gardés dans
.tools/salle-secrete/. Matières et force des lumières : le tableau MATIERES de scripts/galerie_3d/secrete.py. Dans
scripts/galerie_3d : secrete_large.py agrandit le modèle, secrete_detail.py et secrete_neuf.py lui ajoutent ce que l'on voit de près,
matieres_secrete.py dessine le métal, le bois, le cuir.
"""
import argparse
import base64
import gzip
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ATELIER = ROOT / 'scripts' / 'galerie_3d'
DOSSIER = ROOT / '.tools' / 'salle-secrete'
RAYONS = {'essai': 64, 'finale': 512}      # par point


def extraire(page):
    """Le modèle (GLB compressé, en base64) est écrit dans la page de la visionneuse."""
    for texte in re.findall(r'[A-Za-z0-9+/=]{100000,}', page.read_text(encoding='utf-8')):
        octets = base64.b64decode(texte)
        octets = gzip.decompress(octets) if octets[:2] == b'\x1f\x8b' else octets
        if octets[:4] == b'glTF':
            return octets
    sys.exit(f'Aucun modèle dans {page.name}')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--essai', action='store_true')
    p.add_argument('--sans-lumiere', action='store_true')
    p.add_argument('--matieres', action='store_true')
    p.add_argument('--modele', type=Path, metavar='page.html')
    args = p.parse_args()
    sys.stdout.reconfigure(encoding='utf-8')
    blender = next(iter(sorted((ROOT / '.tools' / 'blender').glob('blender-*/blender.exe'), reverse=True)), None)
    if not blender:
        sys.exit('Blender introuvable dans .tools/blender')
    env = {**os.environ, 'PYTHONIOENCODING': 'utf-8', 'PYTHONUTF8': '1', 'PYTHONDONTWRITEBYTECODE': '1'}
    DOSSIER.mkdir(parents=True, exist_ok=True)
    if args.modele:
        (DOSSIER / 'modele.glb').write_bytes(extraire(args.modele))
    if not (DOSSIER / 'modele.glb').is_file():
        sys.exit('Donnez le modèle : --modele "Salle secrete.html"')

    def etape(*suite, script='secrete.py'):
        travail = subprocess.Popen([str(blender), '-b', '--factory-startup', '-P', str(ATELIER / script), '--', *map(str, suite)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace', env=env)
        journal = []
        for ligne in travail.stdout:
            journal.append(ligne)
            if ligne.startswith('  ') and ' : ' in ligne or 'triangles' in ligne or 'matieres.webp' in ligne:
                print(ligne.rstrip(), flush=True)
        if travail.wait() or any('Traceback' in x for x in journal):      # Blender rend la main sans erreur même quand le script échoue
            sys.exit(''.join(journal[-25:]))
    if args.matieres:
        return etape(script='matieres_secrete.py')
    if not args.sans_lumiere:
        print("Où l'on marche")
        etape(DOSSIER, script='secrete_marche.py')
        print('Ce qui se voit')
        etape('triangles', DOSSIER)
        subprocess.run([sys.executable, str(ATELIER / 'secrete_vue.py'), *(str(DOSSIER / x) for x in ('triangles.f32', 'marche.json', 'vus.u8'))], check=True, env=env)
        print('Lumière')
        etape('lumiere', DOSSIER, RAYONS['essai' if args.essai else 'finale'])
    print('Fichier du site')
    etape('fichiers', DOSSIER, ROOT / 'regards' / 'galerie' / 'secrete')


if __name__ == '__main__':
    main()
