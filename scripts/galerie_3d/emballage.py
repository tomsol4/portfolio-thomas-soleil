"""Range la géométrie de la visite en 3D pour le voyage : deux à trois fois moins à télécharger, sans rien perdre.

Des points voisins ont des nombres voisins. Chaque colonne de nombres (tous les x, puis tous les y…) est donc écrite en
différences d'un point au suivant, octets faibles d'un côté, octets forts de l'autre : presque que des petits nombres, que
la compression ordinaire du site (gzip) écrase très bien. La page refait le chemin inverse (deballer, dans musee.js), en
lisant les morceaux dans le même ordre que `lire_salle` ci-dessous.

  colonne   n nombres entiers : z = différence, positive ou négative, repliée (0, -1, 1, -2…) ; un octet de chaque à la suite
  murs      position (3 colonnes de 2 octets), normale (3 × 1), matière (2 × 3), lumière (2 × 2), triangles (2 ou 4 octets)
  objets    position, normale, matière, lumière du jour et des lampes (3 × 1 chacune), triangles
  feuilles  position, axe (2 × 1), tour (1), longueur, largeur (1 × 1), les deux lumières, espèce (1)
"""
import math

UV = 16384            # la matière : au 1/16 384 de mètre
CLARTE_OBJET, TEINTE_OBJET = 1, 2      # finesse des couleurs : la teinte peut être plus grossière que la clarté,
CLARTE_FEUILLE, TEINTE_FEUILLE = 3, 6  # et l'œil ne compte pas les nuances d'une feuille


def colonne(valeurs, octets):
    import numpy as np
    v = np.asarray(valeurs, np.int64).ravel()
    d, tour = np.diff(v, prepend=0), 1 << 8 * octets
    if octets < 3:      # le compteur fait le tour : la page aussi
        d = (d + tour // 2) % tour - tour // 2
    z = np.where(d >= 0, 2 * d, -2 * d - 1)
    assert z.size == 0 or z.max() < tour, 'colonne trop large'
    return b''.join(((z >> 8 * k) & 255).astype(np.uint8).tobytes() for k in range(octets))


def positions(p):
    return b''.join(colonne(p[:, k], 2) for k in range(3))


def normales(n):
    return b''.join(colonne(n[:, k], 1) for k in range(3))


def matiere(uv):
    import numpy as np
    return b''.join(colonne(np.rint(uv[:, k] * UV), 3) for k in range(2))


def couleurs(rvb, clarte, teinte):
    """La clarté, puis les deux écarts de teinte (rouge contre bleu, vert contre les deux)."""
    import numpy as np
    r, v, b = (rvb[:, k].astype(np.float64) for k in range(3))
    return b''.join(colonne(np.rint(x), 1) for x in ((r + 2 * v + b) / 4 / clarte, (r - b) / 2 / teinte, (2 * v - r - b) / 4 / teinte))


def octaedre(d):
    """Une direction en deux nombres : la sphère dépliée sur un carré."""
    import numpy as np
    d = d / np.maximum(np.abs(d).sum(1, keepdims=True), 1e-9)
    p = d[:, :2].copy()
    dessous = d[:, 2] < 0
    signe = np.where(d[:, :2] >= 0, 1.0, -1.0)
    p[dessous] = ((1 - np.abs(d[:, 1::-1])) * signe)[dessous]
    return np.rint(p * 127)


def deplier(p):
    import numpy as np
    x, y = p[:, 0] / 127, p[:, 1] / 127
    z = 1 - np.abs(x) - np.abs(y)
    t = np.maximum(-z, 0)
    d = np.stack([x - np.copysign(t, x), y - np.copysign(t, y), z], 1)
    return d / np.linalg.norm(d, axis=1, keepdims=True)


def repere(a):
    """Deux directions d'équerre avec `a` : le côté d'une feuille n'est plus qu'un angle."""
    import numpy as np
    droit = np.abs(a[:, 1]) < 0.9
    h = np.where(droit[:, None], [[0.0, 1.0, 0.0]], [[1.0, 0.0, 0.0]])
    u = np.cross(h, a)
    u /= np.linalg.norm(u, axis=1, keepdims=True)
    return u, np.cross(a, u)


def le_long(p):
    """L'ordre où des points voisins se suivent (courbe de Morton)."""
    import numpy as np
    c = np.zeros(len(p), np.int64)
    for bit in range(13):
        for k in range(3):
            c |= ((p[:, k].astype(np.int64) >> 3 + bit) & 1) << 3 * bit + k
    return np.argsort(c, kind='stable')


# ---------- Relire, en Python pur (tests) ----------
class Lecteur:
    def __init__(self, octets):
        self.octets, self.ou = octets, 0

    def colonne(self, n, octets):
        ou, tour, a, v = self.ou, 1 << 8 * octets, 0, []
        plans = [self.octets[ou + k * n:ou + (k + 1) * n] for k in range(octets)]
        assert len(plans[-1]) == n, 'fichier trop court'
        for i in range(n):
            z = sum(plan[i] << 8 * k for k, plan in enumerate(plans))
            a += -(z + 1) // 2 if z & 1 else z // 2
            v.append(a % tour if octets < 3 else a)
        self.ou += n * octets
        return v

    def passer(self, n, octets):
        self.ou += n * octets


def lire_salle(octets, plan, salle):
    """Les murs d'une salle : (position des points, triangles) de chacun. Vérifie que le fichier est lu jusqu'au bout."""
    lecteur, murs = Lecteur(octets), []
    for m in plan['maillages']:
        if m['salle'] == salle:
            n = m['sommets']
            points = list(zip(*(lecteur.colonne(n, 2) for _ in range(3))))
            lecteur.passer(n, 3 + 6 + 4)
            murs.append((points, lecteur.colonne(m['indices'], 4 if m['grand'] else 2)))
    for m in plan['objets']:
        if m['salle'] == salle:
            lecteur.passer(m['sommets'], 6 + 3 + 6 + 6)
            lecteur.passer(m['indices'], 4 if m['grand'] else 2)
    for r in plan['ramures']:
        if r['salle'] == salle and 'fichier' not in r:
            lecteur.passer(r['nombre'], 6 + 5 + 6 + 1)
    assert lecteur.ou == len(octets), f'{salle} : {len(octets) - lecteur.ou} octets de trop'
    return murs
