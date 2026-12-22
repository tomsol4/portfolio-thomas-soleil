"""Écrit les fichiers de la visite en 3D (regards/galerie/) à partir du musée et de sa lumière. Sans Blender : lancé par
scripts/galerie.py avec le Python livré dans Blender (numpy) et Pillow (.tools/python).

    exporter.py <dossier de la cuisson> <côté des cartes>

    musee.bin          géométrie, prête pour la carte graphique (rien à décoder dans la page)
    plan.json          salles, passages, photos, matières, lumières, textes ; où se trouve chaque morceau de musee.bin
    lumiere/*.webp     une carte de lumière par salle, sans perte
    apercus.webp       toutes les photos en tout petit : aucun cadre n'est vide pendant que les vraies photos arrivent
    accrochage.json    photos accrochées (lu par build.py, qui garde leurs exports web)
"""
import hashlib
import json
import math
import os
import re
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
ROOT = ICI.parents[1]
sys.path[:0] = [str(ICI), str(ROOT / '.tools' / 'python')]
import numpy as np
from PIL import Image, ImageDraw

import architecture as A

SITE = ROOT / 'regards' / 'galerie'
LUMA = np.array([0.2126, 0.7152, 0.0722])
# plafonds : aucune ombre nette à garder, le grain qui reste du calcul s'efface par un flou (en points de la carte)
PLAFONDS = {'platre': 5.0, 'chaux_voute': 3.0, 'coupole': 2.5, 'terre_plafond': 2.0, 'couronne': 2.0}


def cle_export(src):
    """Nom des exports web d'un original : même règle que variant_key dans build.py."""
    cle = '_'.join(Path(src).with_suffix('').parts[1:])
    if re.search(r'[^A-Za-z0-9_.-]', cle):
        cle = re.sub(r'[^A-Za-z0-9_.-]+', '-', cle) + '-' + hashlib.sha256(src.encode()).hexdigest()[:8]
    return cle


def srgb(v):
    return np.where(v <= 0.0031308, v * 12.92, 1.055 * np.power(np.maximum(v, 1e-9), 1 / 2.4) - 0.055)


def arrondi(v, n=4):
    if isinstance(v, (list, tuple, np.ndarray)):
        return [arrondi(x, n) for x in v]
    return round(float(v), n) if isinstance(v, (float, np.floating)) else v


def moyenne(valeurs, poids, sigma):
    """Moyenne douce autour de chaque point, en n'écoutant que les points de poids 1 (rien ne vient du pan voisin)."""
    r = int(3 * sigma) + 1
    noyau = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    somme, total = valeurs * poids[..., None], poids.astype(np.float64)
    for axe in (0, 1):
        a, b = np.zeros_like(somme), np.zeros_like(total)
        for d, k in zip(range(-r, r + 1), noyau):
            a += k * np.roll(somme, d, axe)
            b += k * np.roll(total, d, axe)
        somme, total = a, b
    return somme / np.maximum(total, 1e-12)[..., None], total > 1e-6


def nettoyer(carte, plein, pans, cote):
    """Le tour de chaque pan reprend la lumière de l'intérieur : au bord exact, le calcul déborde sur le mur voisin et
    laisse de petites taches dans les angles. Les plafonds perdent leur grain."""
    propre = carte.astype(np.float64)
    for p in pans:
        uv = np.array(p['uv1']) * cote
        marge = 20
        x0, y0 = np.floor(uv.min(0)).astype(int) - marge
        x1, y1 = np.ceil(uv.max(0)).astype(int) + marge
        w, h = x1 - x0, y1 - y0
        dessin = Image.new('1', (w * 4, h * 4))
        trait = ImageDraw.Draw(dessin)
        for f in p['faces']:
            trait.polygon([((uv[i][0] - x0) * 4, (uv[i][1] - y0) * 4) for i in f], fill=1)
        masque = np.asarray(dessin, np.float32).reshape(h, 4, w, 4).mean((1, 3)) > 0.5
        ys, xs = np.clip(np.arange(y0, y1), 0, cote - 1), np.clip(np.arange(x0, x1), 0, cote - 1)
        ici = np.ix_(ys, xs)
        dehors = (np.arange(y0, y1) < 0) | (np.arange(y0, y1) >= cote)
        masque[dehors] = False
        masque[:, (np.arange(x0, x1) < 0) | (np.arange(x0, x1) >= cote)] = False
        valide, dedans = masque & plein[ici], masque & plein[ici]
        for _ in range(3):
            d = dedans.copy()
            for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
                d &= np.roll(dedans, (dy, dx), (0, 1))
            if d.sum() < 0.3 * valide.sum():      # une pièce étroite garde ses bords
                break
            dedans = d
        if not dedans.any():
            continue
        valeurs = propre[ici]
        sigma = PLAFONDS.get(p['matiere'])
        doux, connu = moyenne(valeurs, dedans, sigma or 2.5)
        autour = masque.copy()      # et trois points au-delà : la page lit la carte en débordant un peu
        for _ in range(3):
            autour |= np.roll(autour, 1, 0) | np.roll(autour, -1, 0) | np.roll(autour, 1, 1) | np.roll(autour, -1, 1)
        change = connu & autour & (np.ones_like(dedans) if sigma else ~dedans)
        a, b = np.nonzero(change)
        propre[ys[a], xs[b]] = doux[a, b]
    return propre.astype(np.float32)


def planche(photos, cellule=256, marge=8):
    """Toutes les photos en tout petit sur une seule image. Renvoie la place de chacune (x, y, largeur, hauteur, de 0 à 1).
    Le bord de chaque photo est prolongé jusqu'au bout de sa case : vue de loin, elle ne prend pas la couleur de sa voisine."""
    colonnes = math.ceil(math.sqrt(len(photos)))
    W, H = colonnes * cellule, math.ceil(len(photos) / colonnes) * cellule
    feuille, places = Image.new('RGB', (W, H)), []
    for i, photo in enumerate(photos):
        vue = Image.open(ROOT / f'images/optimized/{photo}-{min(A.exports(photo)[0])}.webp').convert('RGB')
        vue.thumbnail((cellule - 2 * marge,) * 2, Image.LANCZOS)
        w, h = vue.size
        x, y = (cellule - w) // 2, (cellule - h) // 2
        case = np.pad(np.asarray(vue), ((y, cellule - h - y), (x, cellule - w - x), (0, 0)), 'edge')
        X, Y = i % colonnes * cellule, i // colonnes * cellule
        feuille.paste(Image.fromarray(case), (X, Y))
        places.append([round(v, 6) for v in ((X + x + 0.5) / W, (Y + y + 0.5) / H, (w - 1) / W, (h - 1) / H)])
    feuille.save(SITE / 'apercus.webp', quality=65, method=6)
    return places


def main():
    cuisson, cote = Path(sys.argv[1]), int(sys.argv[2])
    musee = A.cartes(A.Musee(), cote, bord=4 if cote >= 2048 else 3)
    descriptions = {cle_export(k): v for k, v in json.loads((ROOT / 'data/photo-descriptions.json').read_text(encoding='utf-8')).items()}
    cartels = json.loads((ROOT / 'data/galerie-cartels.json').read_text(encoding='utf-8'))
    (SITE / 'lumiere').mkdir(parents=True, exist_ok=True)

    # ---------- Lumière ----------
    cartes, lumieres = {}, {}
    for salle, infos in musee.salles.items():
        carte, plein = np.load(cuisson / f'{salle}.npy'), np.load(cuisson / f'{salle}_plein.npy')
        carte = nettoyer(carte, plein, [p for p in musee.pans if p['salle'] == salle], cote)
        cartes[salle] = carte
        lum = carte[plein] @ LUMA
        # exposition : l'œil s'habitue à chaque salle, sans effacer l'écart entre la salle claire et la salle sombre
        sols = float(np.percentile(lum, 60))
        infos['mediane'], infos['exposition'] = round(sols, 4), round(infos.pop('clarte', 1.0) * 1.15 * (sols / 1.3) ** -0.55, 3)
        K = float(min(np.percentile(lum, 99.95) * 1.05, 10 / infos['exposition']))     # la plus forte lumière gardée : au-delà, tout est blanc
        carte = carte * np.minimum(1, K / np.maximum(carte.max(-1, keepdims=True), 1e-6))      # écrêter sans changer la teinte
        octets = np.rint(srgb(np.clip(carte / K, 0, 1)) * 255).astype(np.uint8)
        fichier = SITE / 'lumiere' / f'{salle}.webp'
        Image.fromarray(octets, 'RGB').save(fichier, lossless=True, quality=90, method=5)
        # la même en deux fois plus petit : la visite s'ouvre avec elle, puis charge la carte complète sans faire attendre
        moitie = carte.reshape(cote // 2, 2, cote // 2, 2, 3).mean((1, 3))
        Image.fromarray(np.rint(srgb(np.clip(moitie / K, 0, 1)) * 255).astype(np.uint8), 'RGB').save(SITE / 'lumiere' / f'{salle}-legere.webp', lossless=True, quality=90, method=5)
        lumieres[salle] = {'fichier': f'lumiere/{salle}.webp', 'legere': f'lumiere/{salle}-legere.webp', 'K': round(K, 4)}
        print(f'  {salle:9s} K = {K:6.2f}  médiane = {sols:.3f}  {fichier.stat().st_size / 1024:6.0f} Ko')

    def lire(salle, uv):
        c = cartes[salle]
        x, y = min(int(uv[0] * cote), cote - 1), min(int(uv[1] * cote), cote - 1)
        return c[y, x]

    # ---------- Géométrie ----------
    tampon, maillages = bytearray(), []

    def ecrire(tableau):
        while len(tampon) % 4:
            tampon.append(0)
        debut = len(tampon)
        tampon.extend(tableau.tobytes())
        return debut
    for salle in musee.salles:
        for nom in A.MATIERES:
            pans = [p for p in musee.pans if p['salle'] == salle and p['matiere'] == nom]
            if not pans:
                continue
            pos, nor, uv, uv1, idx = [], [], [], [], []
            for p in pans:
                base = len(pos)
                pos += p['sommets']
                nor += p['normales']
                uv += p['uv']
                uv1 += p['uv1']
                idx += [base + i for f in p['faces'] for i in f]
            n = np.zeros((len(nor), 4), np.int8)
            n[:, :3] = np.rint(np.array(nor) * 127)
            maillages.append({'salle': salle, 'matiere': nom, 'sommets': len(pos), 'indices': len(idx),
                              'position': ecrire(np.array(pos, '<f4')), 'normale': ecrire(n), 'uv': ecrire(np.array(uv, '<f4')),
                              'uv1': ecrire(np.rint(np.array(uv1) * 65535).astype('<u2')), 'index': ecrire(np.array(idx, '<u2' if len(pos) < 65536 else '<u4')),
                              'grand': len(pos) >= 65536})
    (SITE / 'musee.bin').write_bytes(tampon)

    # ---------- Photos ----------
    oeuvres, sans_texte = [], []
    for o in musee.oeuvres:
        points = [(a, b) for a in (0.2, 0.35, 0.5, 0.65, 0.8) for b in (0.2, 0.35, 0.5, 0.65, 0.8)]
        q = o['uv1']
        lus = [lire(o['salle'], [q[0][k] + (q[1][k] - q[0][k]) * a + (q[3][k] - q[0][k]) * b for k in (0, 1)]) for a, b in points]
        lus = sorted(lus, key=lambda c: -float(c @ LUMA))
        texte = descriptions.get(o['photo'], '')
        if not texte:
            sans_texte.append(o['photo'])
        cartel = {**cartels['salles'].get(o['salle'], {}), **cartels['photos'].get(o['photo'].removeprefix('projet_perso_'), {})}
        if o['photo'] == 'projet_perso_' + musee.choix['salles'][o['salle']].get('maitresse', ''):
            musee.salles[o['salle']]['maitresse'] = o['id']
        oeuvres.append({'id': o['id'], 'cartel': {k: v for k, v in cartel.items() if v}, 'salle': o['salle'], 'mur': o['mur'], 'photo': o['photo'], 'tailles': o['tailles'], 'description': texte,
                        'centre': arrondi(o['centre']), 'normale': arrondi(o['normale']), 'w': arrondi(o['w']), 'h': arrondi(o['h']), 'marge': arrondi(o['marge']),
                        'cadre': arrondi(o['cadre']), 'uv1': arrondi(q, 6), 'lumiere': arrondi(np.mean(lus[:8], axis=0)), 'moyenne': arrondi(np.mean(lus, axis=0))})
    if sans_texte:
        print('  Sans description (data/photo-descriptions.json) :', *sans_texte, sep='\n    ')

    # d'où vient la lumière de chaque salle : le relief des murs s'éclaire du bon côté
    sources = {s: [] for s in musee.salles}
    for l in musee.lumieres:
        x, y, z = l['centre']
        salle = l.get('salle')
        if not salle:
            def loin(s):
                c = musee.salles[s]['contour']
                xs, zs = [p[0] for p in c], [p[1] for p in c]
                return max(min(xs) - x, x - max(xs), 0) + max(min(zs) - z, z - max(zs), 0)
            salle = min(musee.salles, key=loin)
        if l['type'] == 'spot' and l.get('ambiance'):
            continue
        d = 1.0 if l['type'] == 'spot' else 4.0
        sources[salle].append([round(x, 3), round(y, 3), round(z, 3), round(l['puissance'] * d / (4 * math.pi), 2)])
    for s in sources:
        sources[s] = sorted(sources[s], key=lambda v: -v[3])[:12]

    for infos in musee.salles.values():
        infos.pop('densite', None)
    vue = 'projet_perso_' + musee.choix['vue']
    *places, place_vue = planche([o['photo'] for o in oeuvres] + [vue])
    for o, place in zip(oeuvres, places):
        o['apercu'] = place
    empreinte = hashlib.sha256(bytes(tampon))
    empreinte.update((SITE / 'apercus.webp').read_bytes())
    for salle in musee.salles:
        empreinte.update((SITE / 'lumiere' / f'{salle}.webp').read_bytes())
    for f in sorted((SITE / 'matieres').glob('*.webp')):
        empreinte.update(f.read_bytes())
    plan = {'version': empreinte.hexdigest()[:10], 'visite': A.VISITE, 'oeil': A.OEIL, 'salles': musee.salles, 'passages': musee.passages,
            'obstacles': musee.obstacles, 'lumieres': lumieres, 'apercus': 'apercus.webp', 'sources': sources, 'soleil': arrondi_dict(musee.soleil), 'cadres': A.CADRES, 'passe': A.PASSE,
            'matieres': {**{k: v for k, v in A.MATIERES.items()}, 'vue': {'photo': vue, 'tailles': A.exports(vue)[0], 'apercu': place_vue, **musee.vue}},
            'maillages': maillages, 'objets': arrondi_liste(musee.objets), 'lueurs': arrondi_liste(musee.lueurs), 'textes': arrondi_liste(musee.textes), 'oeuvres': oeuvres}
    (SITE / 'plan.json').write_text(json.dumps(plan, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
    (SITE / 'accrochage.json').write_text(json.dumps([{'emplacement': o['id'], 'photo': o['photo'], 'tailles': o['tailles']} for o in oeuvres],
                                                     ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print(f"  musee.bin {len(tampon) / 1024:.0f} Ko, plan.json {(SITE / 'plan.json').stat().st_size / 1024:.0f} Ko, {len(oeuvres)} photos, version {plan['version']}")


def arrondi_dict(d):
    return {k: arrondi_dict(v) if isinstance(v, dict) else arrondi(v) for k, v in d.items()}


def arrondi_liste(l):
    return [arrondi_dict(d) for d in l]


if __name__ == '__main__':
    main()
