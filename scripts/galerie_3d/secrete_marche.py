"""La salle secrète : où peut-on se tenir debout ? Lancé par scripts/salle_secrete.py, dans Blender :

    blender -b --factory-startup -P scripts/galerie_3d/secrete_marche.py -- <dossier>

La salle a trois étages reliés par des escaliers. On cherche, tous les 8 cm, chaque surface où poser le pied (assez de hauteur
au-dessus, rien contre l'épaule), puis on garde ce que l'on atteint à pied depuis la porte, sans marche de plus de 32 cm.
La page (secrete.js, Etages) y marche ; secrete_vue.py regarde la salle depuis ces endroits-là.
"""
import json
import math
import os
import sys

import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import secrete
from secrete_large import LARGE, TOTAL

PAS, RAYON, DEBOUT, MARCHE = 0.08, 0.2, 1.64, 0.32
ESCALIERS, PLANCHERS = (2, 7, 9, 12, 16, 18), np.array([-2.06, 0, 1.14])      # leurs secteurs, et la hauteur des trois étages
X0, Z0, COTE = -8.0, -8.0, 206      # la grille, dans les mesures du modèle ; z va jusqu'au sas des portes


def couches(arbre, x, z):
    """Les surfaces tournées vers le haut à cet endroit, de haut en bas, avec la place libre au-dessus."""
    y, plafond, sortie = 6.0, 6.0, []
    while y > -2.4:
        p, n, _, _ = arbre.ray_cast(Vector((x, y, z)), Vector((0, -1, 0)), 9)
        if p is None:
            break
        if plafond - p.y >= DEBOUT and p.y < 1.6:
            sortie.append(p.y)
        plafond, y = p.y, p.y - 0.004
    return sortie


def degage(arbre, x, y, z):
    """Personne ne passe à travers une rampe : rien à moins de 20 cm, des genoux aux épaules."""
    for h in (0.42, 0.62, 0.82, 1.02, 1.22, 1.42):
        if arbre.find_nearest(Vector((x, y + h, z)), RAYON - 0.005)[0] is not None:
            return False
    return True


def adoucir(H, fois=5):
    """Une marche après l'autre, le regard sautillerait : les escaliers deviennent des pentes."""
    for _ in range(fois):
        somme, nb = np.nan_to_num(H), np.isfinite(H).astype(float)
        for dj, di in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            V = np.roll(H, (dj, di), (0, 1))
            for c in range(3):
                proche = np.abs(V[..., c:c + 1] - H) <= MARCHE
                somme += np.where(proche, np.nan_to_num(V[..., c:c + 1]), 0)
                nb += proche
        H = np.where(np.isfinite(H), somme / np.maximum(nb, 1), np.nan)
    return H


def boucher(H, fois=3):
    """Dans un escalier raide, la marche d'après touche presque les genoux : quelques points manquent, entre deux autres."""
    H = H.copy()
    for _ in range(fois):
        for (dj, di) in ((0, 1), (1, 0), (1, 1), (1, -1)):
            A, B = np.roll(H, (dj, di), (0, 1)), np.roll(H, (-dj, -di), (0, 1))
            for a in range(3):
                for b in range(3):
                    m = (A[..., a] + B[..., b]) / 2
                    bon = (np.abs(A[..., a] - B[..., b]) < 0.62) & ~(np.abs(H - m[..., None]) < 0.5).any(2) & np.isnan(H).any(2)
                    j, i = np.nonzero(bon)
                    H[j, i, np.isnan(H[j, i]).argmax(1)] = m[j, i]
    return H


def main(dossier):
    P, _, M, Q, matieres, noms = secrete.modele(dossier)
    garde = np.array([secrete.PORTES not in n for n in noms])[Q]
    P = P[garde]
    X = P.reshape(-1, 3)
    arbre = BVHTree.FromPolygons([tuple(p) for p in X.tolist()], [(i, i + 1, i + 2) for i in range(0, len(X), 3)], epsilon=0)
    hauts = np.full((COTE + 20, COTE, 3), np.nan)
    for j in range(COTE + 20):
        for i in range(COTE):
            x, z = X0 + i * PAS, Z0 + j * PAS
            if math.hypot(x, z) > 6.2 + TOTAL and not (abs(x) < 0.7 and z > 0):
                continue
            k = 0
            for y in couches(arbre, x, z):
                if k < 3 and degage(arbre, x, y, z):
                    hauts[j, i, k] = y
                    k += 1
    print(f'  {np.isfinite(hauts).sum()} endroits où tenir debout', flush=True)
    # au bord du vide, on s'arrête : tout autour du pied, il faut du sol
    J, I, K = np.nonzero(np.isfinite(hauts))
    solide = np.zeros(hauts.shape, bool)
    for j, i, k in zip(J, I, K):
        y, bon = hauts[j, i, k], 0
        for dj, di in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            a, b = j + dj, i + di
            if 0 <= a < hauts.shape[0] and 0 <= b < COTE:
                p, _, _, _ = arbre.ray_cast(Vector((X0 + b * PAS, y + 0.6, Z0 + a * PAS)), Vector((0, -1, 0)), 1.05)
                bon += p is not None
        solide[j, i, k] = bon == 4
    hauts = np.where(solide, hauts, np.nan)
    plein = boucher(hauts)
    J, I = np.mgrid[:COTE + 20, :COTE]
    escalier = np.zeros(J.shape, bool)
    for n in ESCALIERS:
        s, c, x, z = math.sin(n * math.pi / 10), math.cos(n * math.pi / 10), X0 + I * PAS, Z0 + J * PAS
        escalier |= (np.abs(x * c - z * s) < 0.5) & (np.abs(x * s + z * c - 3.9 - LARGE) < 1.4)
    hauts = np.where(np.isnan(hauts) & ~escalier[..., None], np.nan, plein)
    hauts[~escalier] = np.where(np.abs(hauts[~escalier][..., None] - PLANCHERS).min(2) < 0.05, hauts[~escalier], np.nan)      # ni sur un fauteuil, ni sur un pupitre
    solide = np.isfinite(hauts)
    # depuis la porte, de proche en proche
    atteint = np.zeros(hauts.shape, bool)
    j0, i0 = round((4.0 + LARGE - Z0) / PAS), round(-X0 / PAS)
    pile = [(j0, i0, k) for k in range(3) if solide[j0, i0, k] and abs(hauts[j0, i0, k]) < 0.2]
    for q in pile:
        atteint[q] = True
    while pile:
        j, i, k = pile.pop()
        for dj, di in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            a, b = j + dj, i + di
            if 0 <= a < hauts.shape[0] and 0 <= b < COTE:
                for c in range(3):
                    if solide[a, b, c] and not atteint[a, b, c] and abs(hauts[a, b, c] - hauts[j, i, k]) <= MARCHE:
                        atteint[a, b, c] = True
                        pile.append((a, b, c))
    hauts[~atteint] = np.nan
    J, I, K = np.nonzero(atteint)
    Y = hauts[J, I, K]
    for nom, a, b in (('en bas', -3, -1.9), ('escaliers', -1.9, -0.1), ('au milieu', -0.1, 0.1), ('escaliers', 0.1, 1.0), ('en haut', 1.0, 2)):
        print(f'  {nom} : {((Y > a) & (Y <= b)).sum() * PAS * PAS:.1f} m²', flush=True)
    J, I, K = np.nonzero(np.isfinite(hauts))
    with open(os.path.join(dossier, 'marche.json'), 'w') as s:      # pour secrete_vue.py
        json.dump([[round(X0 + i * PAS, 3), round(float(hauts[j, i, k]), 3), round(Z0 + j * PAS, 3)] for j, i, k in zip(J.tolist(), I.tolist(), K.tolist())], s)
    # pour la page : la grille déjà tournée comme la galerie, trois couches d'octets (hauteur par pas de 1,5 cm ; 0 : rien)
    doux = adoucir(hauts)
    G = np.where(np.isfinite(doux), np.rint((np.nan_to_num(doux) - secrete.SOL + 2.4) / 0.015) + 1, 0)[::-1, ::-1].astype(np.uint8)
    np.savez(os.path.join(dossier, 'marche.npz'), hauts=hauts, x0=X0, z0=Z0, pas=PAS, page=G.transpose(2, 0, 1), coin=[-(X0 + (COTE - 1) * PAS), secrete.CENTRE - (Z0 + (hauts.shape[0] - 1) * PAS)])


sys.stdout.reconfigure(encoding='utf-8')
main(sys.argv[sys.argv.index('--') + 1])
