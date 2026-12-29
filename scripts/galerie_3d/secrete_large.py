"""On était à l'étroit dans la salle secrète : 95 cm autour de la console, 35 cm devant les livres. Ici, tout s'écarte de la console sans
qu'elle bouge : le plateau gagne LARGE mètres tout autour, la galerie LIVRES de plus, et la voûte monte de HAUTEUR. Appelé par secrete.py
(modele), dans les mesures du modèle : y vers le haut, les portes vers +z.

Rien n'est déformé de ce que l'œil connaît : les portes, le pont et les escaliers gardent leur largeur ; un hublot, une vis, un livre sont
déplacés d'un bloc. Seuls les sols, les murs, les rampes et la voûte s'étirent.
"""
import math
import re

import numpy as np

LARGE, LIVRES, HAUTEUR = 1.10, 0.50, 0.60
TOTAL = LARGE + LIVRES
ESCALIERS = (2, 7, 9, 12, 16, 18)      # leurs secteurs de 18° ; les portes sont dans le secteur 0


def pas(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def loin(r):
    """Le nouveau rayon : un anneau de plancher en plus autour des dalles du plateau, un autre devant les livres."""
    r = np.asarray(r, float)
    return r + LARGE * np.clip((r - 2.40) / 0.10, 0, 1) + LIVRES * np.clip((r - 5.05) / 0.40, 0, 1)


def courbe(r):      # la même chose pour la voûte et ses arcs, sans cassure
    r = np.asarray(r, float)
    return r + LARGE * pas((r - 1.35) / 3.25) + LIVRES * pas((r - 4.9) / 1.4)


def haut(y):
    y = np.asarray(y, float)
    return y + HAUTEUR * pas((y - 3.6) / 2.0)


def tourner(r, neuf, a):
    """L'angle, une fois plus loin : la largeur des portes et des escaliers est gardée, l'écart se répartit entre eux."""
    centres = np.radians([18 * n for n in (0, *ESCALIERS, 20)])
    a = np.mod(a, 2 * math.pi)
    i = np.clip(np.searchsorted(centres, a, 'right') - 1, 0, len(centres) - 2)
    porte = np.interp(r, [3.4, 4.4], [0.80, 1.15])
    marche = 0.56 * (1 - pas((r - 5.2) / 0.4))
    largeur = lambda k: np.where((k == 0) | (k == len(centres) - 1), porte, marche)
    r, neuf = np.maximum(r, 1e-6), np.maximum(neuf, 1e-6)
    ecart, t = centres[i + 1] - centres[i], a - centres[i]
    g, d = largeur(i) / r, largeur(i + 1) / r
    trop = np.minimum(1, 0.9 * ecart / np.maximum(g + d, 1e-9))
    g, d, k = g * trop, d * trop, r / neuf
    milieu = g * k + (t - g) / np.maximum(ecart - g - d, 1e-9) * (ecart - (g + d) * k)
    return centres[i] + np.where(t <= g, t * k, np.where(t >= ecart - d, ecart - (ecart - t) * k, milieu))


def morceaux(P, Q, cles):
    """Le numéro de la pièce à laquelle appartient chaque triangle : tout ce qui se touche, dans le même morceau du modèle."""
    _, F = np.unique(cles(np.rint(P.reshape(-1, 3) * 4096), np.repeat(Q, 3)), return_inverse=True)
    F = F.reshape(-1, 3)
    rang = np.arange(F.max() + 1)
    while True:
        avant = rang.copy()
        np.minimum.at(rang, F.ravel(), np.repeat(rang[F].min(1), 3))
        rang = rang[rang]
        if (avant == rang).all():
            break
    return np.unique(rang[F[:, 0]], return_inverse=True)[1]


def elargir(P, Q, noms, cles):
    P0, P = P, P.copy()
    dans = lambda *mots: np.isin(Q, [k for k, x in enumerate(noms) if any(m in x for m in mots)])
    C = morceaux(P0, Q, cles)
    n, nb = C.max() + 1, np.bincount(C)

    def etendue(v):
        a, b = np.full(n, np.inf), np.full(n, -np.inf)
        np.minimum.at(a, C, v.min(1)), np.maximum.at(b, C, v.max(1))
        return b - a
    centre = np.stack([np.bincount(C, P0[..., k].mean(1)) / nb for k in range(3)], 1)
    a = np.arctan2(centre[:, 0], centre[:, 2])
    s, c = np.sin(a)[C][:, None], np.cos(a)[C][:, None]
    cote, fond, hauteur = etendue(P0[..., 0] * c - P0[..., 2] * s), etendue(P0[..., 0] * s + P0[..., 2] * c), etendue(P0[..., 1])
    rond = np.abs(cote / np.maximum(hauteur, 1e-6) - 1) < 0.08
    bloc = (np.maximum(cote, fond) < np.where(rond, 0.80, 0.50))[C] & ~(dans('Pupitres') & (np.maximum(cote, fond) > 0.07)[C]) & ~dans('les livres', 'Dôme', 'Ossature')      # un livre s'épaissit un peu : sinon il y aurait des trous

    # 1. les surfaces s'étirent, point par point
    voute = dans('Dôme', 'Ossature')
    r, w = np.hypot(P0[..., 0], P0[..., 2]), np.arctan2(P0[..., 0], P0[..., 2])
    neuf = np.where(voute[:, None], courbe(r), loin(r))
    b = tourner(r, neuf, w)
    P[..., 0], P[..., 2] = neuf * np.sin(b), neuf * np.cos(b)
    # 2. les petites pièces suivent d'un bloc, tournées comme l'endroit où elles sont
    rc = np.hypot(centre[:, 0], centre[:, 2])
    nc = loin(rc)
    bc = tourner(rc, nc, a)
    k, tour = C[bloc], (bc - a)[C[bloc]][:, None]
    x, z = P0[bloc][..., 0] - centre[k, 0][:, None], P0[bloc][..., 2] - centre[k, 2][:, None]
    P[bloc, :, 0] = (nc * np.sin(bc))[k][:, None] + x * np.cos(tour) + z * np.sin(tour)
    P[bloc, :, 2] = (nc * np.cos(bc))[k][:, None] - x * np.sin(tour) + z * np.cos(tour)
    # 3. les portes, le pont et les escaliers : tout droit vers le dehors, sans changer de largeur
    droit = dans('Pont des portes', 'rampes filantes', 'Sas', 'Portes jumelles')
    P[droit] = P0[droit]
    P[droit, :, 2] = loin(P0[droit][..., 2])
    for i, nom in enumerate(noms):
        if re.match('Montée|Descente|Mains courantes', nom):
            q, ici = math.radians(18 * int(re.search(r'(\d+)\s*$', nom).group(1))), Q == i
            P[ici] = P0[ici] + LARGE * np.array([math.sin(q), 0, math.cos(q)])
    # 4. la console, la colonne et le réacteur ne bougent pas ; les anneaux du plafond grandissent avec la salle
    fixe = dans('Socle hexagonal', 'Colonne', 'Couronne', 'Réacteur')
    P[fixe] = P0[fixe]
    P[..., 1] = haut(P0[..., 1])
    for i, nom in enumerate(noms):
        if nom.startswith('Anneau gallifréen'):
            ici = Q == i
            P[ici] = P0[ici] * [1.25, 1, 1.25]
            P[ici, :, 1] += float(haut(P0[ici][..., 1].mean()) - P0[ici][..., 1].mean())
    return P
