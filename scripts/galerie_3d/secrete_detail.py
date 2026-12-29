"""Ce que l'on ajoute à la salle secrète, sans rien retirer au modèle de Thomas : ses formes, ses matières et ses motifs, menés
jusqu'au détail que l'on voit de près. Appelé par secrete.py (modele), dans les mesures du modèle : y vers le haut, les portes
vers +z, un secteur tous les 18°.

La console reçoit ses interrupteurs, ses cadrans et ses rivets ; la colonne, son verre et sa spirale ; la voûte, un vrai ciel ; la
galerie, des médaillons, des lampes et des échelles ; en bas, des tuyaux, des câbles et un coin pour lire.
"""
import math

import numpy as np

from secrete_large import LARGE, TOTAL, courbe, haut, loin

HAUT = np.array([0.0, 1.0, 0.0])
# matières en plus : couleur, lueur ; genre, métal, rugosité et force sont dans le tableau MATIERES de secrete.py
MATIERES = {'Étoiles': ((0.9, 0.9, 0.9), (1.0, 0.86, 0.66)), 'Constellations': ((0.55, 0.36, 0.16), (1.0, 0.62, 0.28)), 'Cristal': ((0.8, 0.9, 1.0), (0, 0, 0)),
            'Cadran': ((0.8, 0.72, 0.55), (1.0, 0.78, 0.48)), 'Abat-jour': ((0.010, 0.115, 0.060), (0, 0, 0)), 'Ampoule': ((1, 1, 1), (1.0, 0.66, 0.34)), 'Ruban': ((1, 1, 1), (1.0, 0.70, 0.38)),
            'Cuir rouge': ((0.16, 0.025, 0.018), (0, 0, 0)), 'Tapis bleu': ((0.018, 0.035, 0.10), (0, 0, 0)), 'Tapis or': ((0.30, 0.17, 0.05), (0, 0, 0)), 'Câble': ((0.02, 0.02, 0.022), (0, 0, 0)),
            'Cuir brun': ((0.085, 0.040, 0.018), (0, 0, 0)), 'Feuille': ((0.030, 0.095, 0.022), (0, 0, 0)), 'Craie': ((0.62, 0.62, 0.58), (0, 0, 0)), 'Ardoise': ((0.016, 0.022, 0.020), (0, 0, 0)),
            'Laine rouge': ((0.26, 0.030, 0.022), (0, 0, 0)), 'Laine or': ((0.42, 0.24, 0.05), (0, 0, 0)), 'Laine brune': ((0.11, 0.050, 0.022), (0, 0, 0)), 'Laine verte': ((0.055, 0.11, 0.040), (0, 0, 0)), 'Laine bleue': ((0.045, 0.075, 0.17), (0, 0, 0))}


def uni(v):
    v = np.asarray(v, float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


# ---------- Formes : des triangles (n, 3, 3) et leurs normales vers le dehors ----------
def faces(A, B, C, D, dehors):
    P = np.concatenate([np.stack([A, B, C], 1), np.stack([A, C, D], 1)])
    N = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    bon = np.linalg.norm(N, axis=1) > 1e-12
    P, N, d = P[bon], uni(N[bon]), np.concatenate([dehors, dehors])[bon]
    envers = (N * d).sum(1) < 0
    P[envers], N[envers] = P[envers][:, ::-1], -N[envers]
    return P, np.repeat(N[:, None], 3, 1)


def nappe(G, dehors, ferme_u=False, ferme_v=False):
    """Une grille de points (u, v, 3) devient une surface ; dehors : la direction du dehors en chaque point."""
    a, b = (G.shape[0] if ferme_u else G.shape[0] - 1), (G.shape[1] if ferme_v else G.shape[1] - 1)
    i, j = np.meshgrid(np.arange(a), np.arange(b), indexing='ij')
    i, j = i.ravel(), j.ravel()
    k, m = (i + 1) % G.shape[0], (j + 1) % G.shape[1]
    return faces(G[i, j], G[k, j], G[k, m], G[i, m], dehors[i, j] + dehors[k, m] + dehors[i, m] + dehors[k, j])


def tour(profil, n=24, a0=0.0, a1=2 * math.pi):
    """Un profil (rayon, hauteur), de bas en haut par l'extérieur, tourné autour de l'axe."""
    q, plein = np.array(profil, float), abs(a1 - a0 - 2 * math.pi) < 1e-6
    a = np.linspace(a0, a1, n, endpoint=False) if plein else np.linspace(a0, a1, n + 1)
    P, N = [], []
    for (r0, y0), (r1, y1) in zip(q[:-1], q[1:]):
        G = np.stack([np.stack([r * np.sin(a), np.full(len(a), y), r * np.cos(a)], 1) for r, y in ((r0, y0), (r1, y1))])
        d = np.stack([(y1 - y0) * np.sin(a), np.full(len(a), r0 - r1), (y1 - y0) * np.cos(a)], 1)
        p, m = nappe(G, np.stack([d, d]), ferme_v=plein)
        P.append(p), N.append(m)
    return np.concatenate(P), np.concatenate(N)


def tube(pts, r, n=8, ferme=False):
    pts = np.array(pts, float)
    T = uni(np.roll(pts, -1, 0) - np.roll(pts, 1, 0)) if ferme else uni(np.gradient(pts, axis=0))
    u = uni(np.cross(T[0], HAUT if abs(T[0][1]) < 0.9 else [1.0, 0, 0]))
    U = [u]
    for t in T[1:]:
        u = uni(u - t * (u @ t))
        U.append(u)
    U = np.array(U)
    V, a = np.cross(T, U), np.arange(n) * 2 * math.pi / n
    D = U[:, None] * np.cos(a)[None, :, None] + V[:, None] * np.sin(a)[None, :, None]
    return nappe(pts[:, None] + D * (np.asarray(r).reshape(-1, 1, 1) if np.ndim(r) else r), D, ferme_u=ferme, ferme_v=True)


def tore(R, r, n=40, m=8):      # à plat, autour de l'axe
    a = np.arange(n) * 2 * math.pi / n
    return tube(np.stack([R * np.sin(a), 0 * a, R * np.cos(a)], 1), r, m, True)


def boite(x, y, z):      # demi-côtés, autour de zéro
    P, N = [], []
    for axe in range(3):
        for s in (-1, 1):
            d, e = [(1, 2), (2, 0), (0, 1)][axe]
            c = np.zeros((4, 3))
            c[:, axe] = s
            c[:, d], c[:, e] = (-1, 1, 1, -1), (-1, -1, 1, 1)
            c = c * [x, y, z]
            n = np.zeros(3)
            n[axe] = s
            p, m = faces(*(q[None] for q in c), n[None])
            P.append(p), N.append(m)
    return np.concatenate(P), np.concatenate(N)


def coussin(x, y, z, e=0.35, n=22):      # une boîte aux bords bien ronds
    u, v = np.linspace(-math.pi / 2, math.pi / 2, n // 2 + 1), np.arange(n) * 2 * math.pi / n
    p = lambda w, k: np.sign(w) * np.abs(w) ** k
    cu, su = p(np.cos(u), e)[:, None], p(np.sin(u), e)[:, None]
    G = np.stack([cu * p(np.cos(v), e) * x, su * np.ones(n) * y, cu * p(np.sin(v), e) * z], 2)
    return nappe(G, G / [x, y, z], ferme_v=True)


def sphere(r, n=14):
    a = np.linspace(-math.pi / 2, math.pi / 2, n // 2 + 1)
    return tour(np.stack([r * np.cos(a), r * np.sin(a)], 1), n)


def poser(f, ou=(0, 0, 0), x=(1, 0, 0), y=(0, 1, 0), z=(0, 0, 1), k=1.0):
    """La forme, dans un autre repère (x, y, z : ses trois directions)."""
    M = np.array([x, y, z], float)
    P, N = f[0] * k @ M + np.array(ou, float), uni(f[1] @ M)
    return (P, N) if np.linalg.det(M) > 0 else (P[:, ::-1], N[:, ::-1])


def tourne(f, a):      # autour de l'axe de la salle
    c, s = math.cos(a), math.sin(a)
    return poser(f, x=(c, 0, -s), z=(s, 0, c))


class Atelier:
    def __init__(self):
        self.pieces = []

    def __call__(self, morceau, matiere, f, *ou, **repere):
        self.pieces.append((morceau, matiere, *(poser(f, *ou, **repere) if ou or repere else f)))


# ---------- La console ----------
def console(la, h):
    for k in range(6):
        a = k * math.pi / 3
        d, e = np.array([math.sin(a), 0, math.cos(a)]), np.array([math.cos(a), 0, -math.sin(a)])
        bas = uni(0.589 * d - 0.277 * HAUT)
        n = uni(np.cross(bas, e))
        n = n if n[1] > 0 else -n
        O = 0.795 * d + 1.0675 * HAUT
        en = lambda u, v, w=0.0: O + bas * u + e * v + n * w
        pose = lambda quoi, f, u, v, w=0.0: la('Console • commandes', quoi, f, en(u, v, w), e, n, np.cross(e, n))
        # deux filets de laiton, et entre eux les interrupteurs (ou un clavier, sous les deux grands écrans)
        for u in (0.244, 0.319):
            pose('Laiton doré', boite(0.455 + 0.522 * u, 0.0022, 0.0018), u, 0)
        if k % 3 == 0:
            for r, u in enumerate((0.266, 0.297)):
                for v in np.arange(-6.5, 7) * 0.052 + (r - 0.5) * 0.02:
                    pose('Laiton doré', tour([(0.0165, 0), (0.0165, 0.007), (0.0135, 0.009)], 12), u, v)
                    pose('Aluminium ivoire', tour([(0.0135, 0.004), (0.0135, 0.0115), (0.011, 0.0135), (0, 0.0128)], 12), u, v)
        else:
            for i, v in enumerate(np.arange(-5, 6) * 0.082):
                pose('Laiton antique', tour([(0.017, 0), (0.017, 0.004), (0.011, 0.008), (0.009, 0.013), (0, 0.013)], 12), 0.282, v)
                s = 1 if h.random() < 0.5 else -1
                bout = np.array([0, 0.044, 0.018 * s])
                f = tube([(0, 0.008, 0), bout * 0.5, bout], [0.0032, 0.0040, 0.0052], 7)
                pose('Nickel poli', f, 0.282, v)
                pose('Commande · laque rouge' if i % 5 == 2 else 'Nickel poli', poser(sphere(0.0075, 8), bout), 0.282, v)
        # de part et d'autre de la platine : un cadran, une manette, des témoins
        for s in (-1, 1):
            u, v = 0.11, s * 0.395
            if (k + (s > 0)) % 3 == 1:
                for dv in (-0.026, 0.026):
                    pose('Laiton antique', poser(tour([(0.052, -0.006), (0.052, 0.006), (0.044, 0.0065), (0, 0.0065)], 20, -math.pi / 2, math.pi / 2), x=(0, 0, 1), y=(1, 0, 0), z=(0, 1, 0)), u, v + dv)
                    q = h.uniform(-0.6, 0.6)
                    m = np.array([0, math.cos(q), math.sin(q)])
                    pose('Nickel poli', tube([m * 0.045, m * 0.085, m * 0.125], 0.0045, 8), u, v + dv)
                    pose('Commande · laque rouge' if dv < 0 else 'Bakélite', poser(sphere(0.0135, 12), m * 0.13), u, v + dv)
            else:
                pose('Laiton doré', tour([(0.060, 0), (0.060, 0.012), (0.055, 0.016), (0.050, 0.013), (0.050, 0.008)], 28), u, v)
                pose('Cadran', tour([(0.051, 0.008), (0, 0.008)], 28), u, v)
                for g in np.linspace(-2.2, 2.2, 12):
                    pose('Bakélite', poser(boite(0.0009, 0.0006, 0.0045), (0.041 * math.sin(g), 0.0087, -0.041 * math.cos(g)), (math.cos(g), 0, math.sin(g)), HAUT, (-math.sin(g), 0, math.cos(g))), u, v)
                g = h.uniform(-1.8, 1.8)
                pose('Commande · laque rouge', poser(boite(0.0011, 0.0007, 0.019), (0.017 * math.sin(g), 0.0105, -0.017 * math.cos(g)), (math.cos(g), 0, math.sin(g)), HAUT, (-math.sin(g), 0, math.cos(g))), u, v)
                pose('Laiton doré', tour([(0.005, 0.008), (0.005, 0.013), (0, 0.0135)], 10), u, v)
            for j, (u, v) in enumerate(((-0.06, 0.335), (0.0, 0.365), (-0.12, 0.305))):
                pose('Laiton antique', tour([(0.0135, 0), (0.0135, 0.005), (0.010, 0.007)], 12), u, s * v)
                pose(('Voyant ambre', 'Voyant émeraude', 'Diodes au cobalt', 'Voyant rubis')[(k + j + (s > 0)) % 4], poser(sphere(0.0092, 10), (0, 0.006, 0)), u, s * v)
        # les vis le long des arêtes, les rivets du bandeau, et des bras de cuivre dessous
        b = a + math.pi / 6
        q = np.array([math.sin(b), 0, math.cos(b)])
        for t in np.linspace(0.10, 0.92, 8):
            la('Console • commandes', 'Laiton doré', sphere(0.0072, 8), q * (0.60 + 0.655 * t) + HAUT * (1.232 - 0.277 * t))
        for v in np.arange(-5, 6) * 0.112:
            la('Console • commandes', 'Laiton antique', poser(tour([(0.011, 0), (0.0085, 0.005), (0, 0.007)], 10), d * 1.098 + e * v + HAUT * 0.80, e, d, HAUT))
        la('Console • commandes', 'Cuivre martelé', tube([q * r + HAUT * y for r, y in ((0.50, 0.05), (0.56, 0.10), (0.62, 0.22), (0.68, 0.38), (0.80, 0.52), (0.96, 0.60), (1.10, 0.68))], 0.021, 10))
        la('Console • commandes', 'Laiton antique', tour([(0.036, 0), (0.036, 0.02), (0.024, 0.032)], 14), q * 0.50 + HAUT * 0.03)


# ---------- La colonne ----------
def colonne(la):
    la('Colonne • verre', 'Cristal', tour([(0.408, 1.285), (0.408, 3.262)], 48))
    for y, r in ((1.285, 0.0135), (3.235, 0.0135), (1.33, 0.006), (3.19, 0.006)):
        la('Colonne • colliers', 'Laiton doré', poser(tore(0.409, r, 48, 8), (0, y, 0)))
    for d in (0, math.pi):      # une double spirale de cuivre, qui tourne autour des tubes
        a = np.linspace(0, 2 * math.pi * 5.0, 190)
        la('Colonne • spirale', 'Cuivre martelé', tube(np.stack([0.325 * np.sin(a + d), np.linspace(1.24, 3.30, len(a)), 0.325 * np.cos(a + d)], 1), 0.0085, 7))


# ---------- La voûte : un vrai ciel ----------
# étoiles (ascension droite en heures, déclinaison en degrés, éclat), puis les traits entre elles
CIEL = {
    'Grande Ourse': ([(11.06, 61.7, 3), (11.03, 56.4, 2), (11.90, 53.7, 2), (12.26, 57.0, 1), (12.90, 55.9, 3), (13.40, 54.9, 3), (13.79, 49.3, 3)], '0-1 1-2 2-3 3-0 3-4 4-5 5-6'),
    'Petite Ourse': ([(2.53, 89.2, 3), (17.54, 86.6, 1), (16.77, 82.0, 1), (15.73, 77.8, 1), (14.85, 74.2, 3), (15.35, 71.8, 2), (16.29, 75.8, 1)], '0-1 1-2 2-3 3-4 4-5 5-6 6-3'),
    'Cassiopée': ([(0.15, 59.1, 2), (0.68, 56.5, 3), (0.95, 60.7, 3), (1.43, 60.2, 2), (1.91, 63.7, 1)], '0-1 1-2 2-3 3-4'),
    'Céphée': ([(21.31, 62.6, 3), (21.48, 70.6, 2), (23.66, 77.6, 2), (22.83, 66.2, 1), (22.18, 58.2, 1)], '0-1 1-2 2-3 3-0 3-4 4-0'),
    'Dragon': ([(11.52, 69.3, 1), (12.56, 69.8, 1), (14.07, 64.4, 1), (15.42, 59.0, 2), (16.40, 61.5, 2), (17.15, 65.7, 1), (19.21, 67.7, 2), (17.94, 51.5, 3), (17.51, 52.3, 2)], '0-1 1-2 2-3 3-4 4-5 5-6 6-7 7-8'),
    'Orion': ([(5.92, 7.4, 3), (5.42, 6.3, 3), (5.68, -1.9, 2), (5.60, -1.2, 3), (5.53, -0.3, 2), (5.80, -9.7, 2), (5.24, -8.2, 3), (5.59, 9.9, 1)], '0-2 1-4 2-3 3-4 2-5 4-6 5-6 0-7 7-1'),
    'Taureau': ([(4.60, 16.5, 3), (5.44, 28.6, 2), (5.63, 21.1, 1), (4.33, 15.6, 1), (3.79, 24.1, 2)], '0-1 0-2 0-3 3-4'),
    'Gémeaux': ([(7.58, 31.9, 3), (7.76, 28.0, 3), (6.63, 16.4, 2), (6.38, 22.5, 2), (7.34, 22.0, 1), (6.73, 25.1, 1)], '0-1 0-5 5-3 1-4 4-2'),
    'Lion': ([(10.14, 12.0, 3), (10.33, 19.8, 3), (11.24, 20.5, 2), (11.82, 14.6, 3), (11.24, 15.4, 1), (10.28, 23.4, 1), (9.76, 23.8, 1)], '0-1 1-2 2-3 3-4 4-0 1-5 5-6'),
    'Lyre': ([(18.62, 38.8, 3), (18.83, 33.4, 1), (18.98, 32.7, 1), (18.75, 37.6, 1), (18.91, 36.9, 1)], '0-3 3-1 1-2 2-4 4-3'),
    'Cygne': ([(20.69, 45.3, 3), (20.37, 40.3, 2), (19.51, 28.0, 2), (19.75, 45.1, 2), (20.77, 34.0, 2)], '0-1 1-2 3-1 1-4'),
    'Aigle': ([(19.85, 8.9, 3), (19.77, 10.6, 2), (19.92, 6.4, 1), (19.09, 13.9, 1), (19.10, -4.9, 1)], '0-1 0-2 1-3 2-4'),
    'Pégase': ([(23.08, 15.2, 2), (23.06, 28.1, 2), (0.14, 29.1, 3), (0.22, 15.2, 2), (21.74, 9.9, 2), (0.65, 30.9, 1), (1.16, 35.6, 2), (2.06, 42.3, 2)], '0-1 1-2 2-3 3-0 0-4 2-5 5-6 6-7'),
    'Bouvier': ([(14.26, 19.2, 3), (14.75, 27.1, 2), (15.26, 33.3, 1), (15.03, 40.4, 1), (14.53, 38.3, 1), (14.53, 30.4, 1)], '0-1 1-2 2-3 3-4 4-5 5-0'),
    'Scorpion': ([(16.49, -26.4, 3), (16.09, -19.8, 2), (16.01, -22.6, 2), (16.84, -34.3, 2), (17.62, -43.0, 2), (17.56, -37.1, 3)], '1-2 2-0 0-3 3-4 4-5'),
    'Cocher': ([(5.28, 46.0, 3), (5.99, 44.9, 2), (5.99, 37.2, 1), (4.95, 33.2, 1)], '0-1 1-2 2-3 3-0'),
    'Persée': ([(3.41, 49.9, 3), (3.08, 53.5, 2), (3.14, 41.0, 2), (3.96, 40.0, 1), (3.72, 47.8, 1)], '1-0 0-4 4-3 0-2'),
    'Hercule': ([(16.69, 31.6, 1), (17.00, 30.9, 1), (17.25, 36.8, 1), (16.71, 38.9, 1), (16.50, 21.5, 2), (17.25, 24.8, 1)], '0-1 1-2 2-3 3-0 0-4 1-5'),
}
PROFIL = np.array([(0, 5.84), (2.0, 5.79), (3.5, 5.62), (4.8, 5.24), (5.81, 4.74), (6.37, 3.72), (6.48, 3.22)])
ANCIEN = float(np.hypot(*np.diff(PROFIL, axis=0).T).sum())      # sa longueur, avant que la salle s'agrandisse
PROFIL = np.concatenate([a + (b - a) * np.linspace(0, 1, 8, endpoint=False)[:, None] for a, b in zip(PROFIL, PROFIL[1:])] + [PROFIL[-1:]])
PROFIL = np.stack([courbe(PROFIL[:, 0]), haut(PROFIL[:, 1])], 1)


def voute(la, h):
    pas = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(PROFIL, axis=0).T))])
    pas *= ANCIEN / pas[-1]      # les distances du ciel se comptent comme avant

    def point(a, s, retrait=0.012):      # sur la voûte : angle, distance depuis le sommet
        r, y = np.interp(s, pas, PROFIL[:, 0]) * 0.999, np.interp(s, pas, PROFIL[:, 1])
        dr, dy = np.interp(s + 0.05, pas, PROFIL[:, 0]) - np.interp(s - 0.05, pas, PROFIL[:, 0]), np.interp(s + 0.05, pas, PROFIL[:, 1]) - np.interp(s - 0.05, pas, PROFIL[:, 1])
        n = uni([dy * math.sin(a), -abs(dr), dy * math.cos(a)])
        return np.array([r * math.sin(a), y, r * math.cos(a)]) + n * retrait, n
    lieu = lambda ra, dec: (ra / 24 * 2 * math.pi, 1.62 + (90 - dec) / 135 * 5.0)      # l'étoile polaire tout en haut, près des anneaux

    def etoile(a, s, taille):
        p, n = point(a, s)
        x = uni(np.cross(n, HAUT + [0.3, 0, 0.1]))
        la('Voûte • étoiles', 'Étoiles', tour([(taille, 0), (taille * 0.55, taille * 0.35), (0, taille * 0.45)], 8), p, x, n, np.cross(x, n))
    for pts, traits in CIEL.values():
        for ra, dec, e in pts:
            etoile(*lieu(ra, dec), 0.010 + 0.0075 * e)
        for t in traits.split():
            i, j = map(int, t.split('-'))
            (a, s), (b, u) = lieu(*pts[i][:2]), lieu(*pts[j][:2])
            b = a + (b - a + math.pi) % (2 * math.pi) - math.pi
            n = 8
            m = [(a + (b - a) * w, s + (u - s) * w) for w in np.linspace(0.05, 0.95, n + 1)]
            la('Voûte • étoiles', 'Constellations', tube([point(*x, 0.006)[0] for x in m], 0.0042, 4))
    for _ in range(420):      # et la poussière du ciel, plus serrée le long de la Voie lactée
        a, s = h.uniform(0, 2 * math.pi), 1.7 + 4.75 * h.random() ** 0.75
        if h.random() < 0.6:
            s = 3.9 + 1.7 * math.sin(a + 1.1) + h.normal(0, 0.42)
        if 1.7 < s < 6.5:
            etoile(a, s, h.uniform(0.0055, 0.0105))
    for s in (2.55, 4.15, 5.55):      # trois cercles de laiton
        la('Voûte • étoiles', 'Laiton antique', tube([point(a, s, 0.004)[0] for a in np.arange(160) * 2 * math.pi / 160], 0.009, 5, True))


# ---------- La galerie ----------
def galerie(la, h, base):
    medaillons, livres = base
    secteur = lambda n: (np.array([math.sin(n * math.pi / 10), 0, math.cos(n * math.pi / 10)]), np.array([math.cos(n * math.pi / 10), 0, -math.sin(n * math.pi / 10)]))
    for i, n in enumerate((2, 4, 6, 8, 11, 13, 16)):      # au-dessus des bibliothèques basses, ses médaillons, en grand, éclairés par derrière
        d, e = secteur(n)
        c = d * loin(6.272) + HAUT * 2.93
        repere = dict(x=-e, y=-d, z=HAUT)
        la('Galerie • médaillons', 'Laiton antique', tour([(0.455, -0.02), (0.455, 0.012), (0.44, 0.020), (0.415, 0.020), (0.41, 0.012), (0, 0.012)], 64), c, **repere)
        la('Galerie • médaillons', 'Alvéoles · lumière', tour([(0.500, -0.03), (0.500, -0.006), (0.47, -0.004)], 64), c, **repere)
        P, N = medaillons[i % len(medaillons)]
        la('Galerie • médaillons', 'Bronze', (P * [0.40, 0.40, 1.4] @ np.array([-e, HAUT, -d]) + c - d * 0.012, uni(N @ np.array([-e, HAUT, -d]))))
    for n, s in ((5, 0.33), (12, -0.33)):      # une échelle contre les hautes bibliothèques
        d, e = secteur(n)
        for v in (-0.19, 0.19):
            la('Galerie • échelles', 'Noyer ciré', poser(boite(0.019, 1.20, 0.013), d * loin(5.60) + e * (s + v) + HAUT * 2.35, e, uni(HAUT + d * 0.035), d))
            la('Galerie • échelles', 'Laiton doré', poser(tour([(0.024, -0.02), (0.027, 0), (0.024, 0.02)], 12), d * loin(5.555) + e * (s + v) + HAUT * 1.165))
        for y in np.arange(1.42, 3.5, 0.27):
            la('Galerie • échelles', 'Noyer ciré', poser(tube([(-0.18, 0, 0), (0, 0, 0), (0.18, 0, 0)], 0.0135, 8), d * (loin(5.56) + 0.035 * (y - 1.16)) + e * s + HAUT * y, e))
        la('Galerie • échelles', 'Laiton doré', tube([d * loin(5.585) + e * v + HAUT * 3.40 for v in np.linspace(-0.95, 0.95, 12)], 0.011, 8))
    objets = [lampe, spheres, longue_vue, lampe, lampe, spheres, lampe]
    for n, objet in zip((2, 4, 6, 8, 11, 13, 16), objets):      # sur les bibliothèques basses, là où les livres laissent la place
        d, e = secteur(n)
        P = livres.reshape(-1, 3)
        P = P[(P[:, 1] > 2.215) & (P @ d > loin(5.5))]
        v = np.sort(np.concatenate([[-0.92, 0.92], P[np.abs(P @ e) < 0.95] @ e]))
        i = np.argmax(np.diff(v))
        if v[i + 1] - v[i] > 0.30:
            objet(la, d * loin(6.05) + e * (v[i] + v[i + 1]) / 2 + HAUT * 2.209, e, d, 1.0)


def lampe(la, p, e, d, k):
    la('Galerie • lampes', 'Laiton doré', tour([(0.072, 0), (0.072, 0.012), (0.05, 0.022), (0.016, 0.035), (0.011, 0.06), (0.011, 0.25), (0.018, 0.262), (0.011, 0.275), (0.011, 0.31), (0, 0.32)], 20), p, k=k)
    a = np.linspace(-0.2, math.pi + 0.2, 13)
    G = np.stack([np.stack([np.full(13, x), 0.27 + r * np.sin(a) * 0.75, r * np.cos(a)], 1) for x, r in ((-0.13, 0.060), (-0.125, 0.068), (0.125, 0.068), (0.13, 0.060))])
    la('Galerie • lampes', 'Abat-jour', nappe(G, G - [0, 0.25, 0]), p, e, HAUT, d, k)
    la('Galerie • lampes', 'Ampoule', poser(tube([(-0.09, 0.285, 0), (0, 0.285, 0), (0.09, 0.285, 0)], 0.013, 8)), p, e, HAUT, d, k)


def spheres(la, p, e, d, k):
    la('Galerie • sphères', 'Laiton antique', tour([(0.075, 0), (0.075, 0.012), (0.03, 0.03), (0.012, 0.05), (0.012, 0.09), (0, 0.095)], 20), p, k=k)
    c = p + HAUT * 0.235 * k
    for i, (r, x, z) in enumerate(((0.145, 0.0, 0.0), (0.138, 1.35, 0.4), (0.130, 0.5, 1.2), (0.122, 2.2, 0.8), (0.145, 1.5708, 0.0))):
        m = np.array([[math.cos(z), math.sin(z), 0], [-math.sin(z) * math.cos(x), math.cos(z) * math.cos(x), math.sin(x)], [math.sin(z) * math.sin(x), -math.cos(z) * math.sin(x), math.cos(x)]])
        la('Galerie • sphères', 'Laiton doré' if i % 2 else 'Cuivre martelé', tore(r, 0.0045, 40, 6), c, *m, k)
    la('Galerie • sphères', 'Commande · turquoise', sphere(0.036, 16), c, k=k)
    la('Galerie • sphères', 'Nickel poli', tube([(0, -0.15, 0), (0, 0, 0), (0, 0.15, 0)], 0.003, 6), c, k=k)


def longue_vue(la, p, e, d, k):
    axe = uni(e * 0.9 + HAUT * 0.42 - d * 0.2)
    x = uni(np.cross(axe, HAUT))
    c = p + HAUT * 0.21 * k
    for a in np.arange(3) * 2 * math.pi / 3:
        la('Galerie • longue-vue', 'Noyer ciré', tube([c, p + (e * math.sin(a) + d * math.cos(a)) * 0.10 * k], 0.007, 7))
    for m, q in (('Laiton doré', [(0.020, -0.22), (0.020, -0.10)]), ('Cuir rouge', [(0.026, -0.10), (0.026, 0.05)]), ('Laiton doré', [(0.029, 0.05), (0.033, 0.055), (0.033, 0.20), (0.036, 0.205), (0.036, 0.225), (0.030, 0.225), (0.030, 0.215), (0, 0.215)])):
        la('Galerie • longue-vue', m, tour(q, 18), c, x, axe, np.cross(x, axe), k)


# ---------- En bas ----------
TOUR = float(loin(5.99))      # le mur du bas


def dessous(la, h):
    for y, r, m in ((-1.90, 0.036, 'Cuivre martelé'), (-1.80, 0.020, 'Laiton antique'), (0.80, 0.030, 'Cuivre martelé')):      # des tuyaux font le tour
        a = np.linspace(0.21, 2 * math.pi - 0.21, 120)      # sauf devant la porte
        la('Fosse • tuyaux', m, tube(np.stack([TOUR * np.sin(a), np.full(120, y), TOUR * np.cos(a)], 1), r, 9))
        for n in range(20):
            q = n * math.pi / 10 + math.pi / 20 + 0.045 * (1 if n < 19 else -1) + 0.02 * (n in (0, 19))
            la('Fosse • tuyaux', 'Laiton doré', poser(tour([(r, -0.018), (r * 1.55, -0.018), (r * 1.55, 0.018), (r, 0.018)], 12), (TOUR * math.sin(q), y, TOUR * math.cos(q)), (math.sin(q), 0, math.cos(q)), (math.cos(q), 0, -math.sin(q)), HAUT))
    for i in range(36):      # sous le plateau, des câbles du réacteur jusqu'au bord
        a, b = i * math.pi / 18 + h.uniform(-0.05, 0.05), i * math.pi / 18 + h.uniform(-0.16, 0.16)
        r, creux = np.linspace(1.24, 2.90 + LARGE, 14), h.uniform(0.02, 0.05)
        q = a + (b - a) * np.linspace(0, 1, 14)
        m = ('Câble', 'Câble', 'Cuivre martelé', 'Commande · laque rouge', 'Câble', 'Acier · bleu de Prusse')[i % 6]
        la('Fosse • câbles', m, tube(np.stack([r * np.sin(q), -0.262 - creux * np.sin(np.linspace(0, math.pi, 14)), r * np.cos(q)], 1), h.uniform(0.008, 0.016), 6))
    for R in (1.75, 2.35, 3.05, 3.65):
        la('Fosse • câbles', 'Gunmetal', poser(tore(R, 0.014, 60, 6), (0, -0.252, 0)))
    # sous le bord du plateau, un ruban de lumière chaude : sans lui, tout l'étage du bas est dans le noir
    la('Fosse • ruban', 'Laiton antique', tour([(2.956 + LARGE, -0.226), (2.956 + LARGE, -0.240), (2.949 + LARGE, -0.240), (2.949 + LARGE, -0.226)], 120))
    la('Fosse • ruban', 'Laiton antique', tour([(2.913 + LARGE, -0.226), (2.913 + LARGE, -0.240), (2.906 + LARGE, -0.240), (2.906 + LARGE, -0.226)], 120))
    la('Fosse • ruban', 'Ruban', tour([(2.949 + LARGE, -0.234), (2.913 + LARGE, -0.234)], 120))
    for i in range(4):      # sur le réacteur, des vannes et leurs manomètres
        a = i * math.pi / 2 + math.pi / 12
        d, e = np.array([math.sin(a), 0, math.cos(a)]), np.array([math.cos(a), 0, -math.sin(a)])
        repere = dict(x=e, y=d, z=np.cross(e, d))
        p = d * 1.36 + HAUT * -1.79
        la('Fosse • vannes', 'Laiton antique', tour([(0.022, -0.10), (0.022, 0.03), (0.034, 0.035), (0.034, 0.05), (0, 0.055)], 12), p, **repere)
        la('Fosse • vannes', 'Commande · laque rouge', poser(tore(0.075, 0.010, 28, 8), (0, 0.045, 0)), p, **repere)
        for q in range(5):
            c = np.array([math.sin(q * 2 * math.pi / 5), 0, math.cos(q * 2 * math.pi / 5)])
            la('Fosse • vannes', 'Commande · laque rouge', tube([HAUT * 0.045, HAUT * 0.045 + c * 0.075], 0.0055, 6), p, **repere)
        p = p + e * 0.26 + HAUT * 0.02 - d * 0.015
        la('Fosse • vannes', 'Laiton doré', tour([(0.062, -0.09), (0.062, 0.016), (0.052, 0.018), (0.052, 0.008)], 24), p, **repere)
        la('Fosse • vannes', 'Cadran', tour([(0.053, 0.008), (0, 0.008)], 24), p, **repere)
        g = h.uniform(-1.6, 1.6)
        la('Fosse • vannes', 'Bakélite', poser(boite(0.0015, 0.001, 0.021), (0.016 * math.sin(g), 0.0105, 0.016 * math.cos(g)), (math.cos(g), 0, -math.sin(g)), HAUT, (math.sin(g), 0, math.cos(g))), p, **repere)
    coin(la, h, 4.5)
    malles(la, h, 14.0)


def coin(la, h, secteur):
    """Un coin pour lire : un tapis, un fauteuil de cuir, une lampe, des livres."""
    a, bas = secteur * math.pi / 10, -2.058
    d, e = np.array([math.sin(a), 0, math.cos(a)]), np.array([math.cos(a), 0, -math.sin(a)])
    c = d * (3.72 + LARGE) + HAUT * bas
    for r0, r1, m in ((1.12, 1.06, 'Tapis or'), (1.06, 0.92, 'Tapis bleu'), (0.92, 0.88, 'Tapis or'), (0.88, 0.50, 'Cuir rouge'), (0.50, 0.46, 'Tapis or'), (0.46, 0.0, 'Tapis bleu')):
        la('Fosse • tapis', m, tour(([(1.125, 0), (1.12, 0.010)] if r0 > 1.1 else []) + [(r0, 0.010), (r1, 0.010)], 64), c)
    for i in range(12):      # des rosaces dorées
        q = i * math.pi / 6
        la('Fosse • tapis', 'Tapis or', poser(tour([(0.085, 0.0115), (0.070, 0.0115)], 20), c + (d * math.cos(q) + e * math.sin(q)) * 0.69))
    f = c + d * 0.42 + e * 0.12 + HAUT * 0.010      # le fauteuil regarde la colonne
    x, z = uni(e + d * 0.18), -uni(d - e * 0.18)
    siege = lambda m, g, ou: la('Fosse • fauteuil', m, poser(g, ou), f, x, HAUT, z)
    siege('Noyer ciré', boite(0.36, 0.035, 0.34), (0, 0.17, 0))
    for i in (-1, 1):
        for j in (-1, 1):
            siege('Noyer ciré', tour([(0.016, 0), (0.026, 0.06), (0.020, 0.135)], 10), (0.31 * i, 0, 0.29 * j))
        siege('Cuir rouge', coussin(0.085, 0.185, 0.36, 0.45), (0.345 * i, 0.375, 0.01))
        siege('Cuir rouge', coussin(0.095, 0.075, 0.37, 0.8), (0.345 * i, 0.555, 0.01))
        for y in np.arange(5) * 0.06 + 0.25:
            siege('Laiton doré', sphere(0.008, 8), (0.345 * i, y, 0.372))
    siege('Cuir rouge', coussin(0.262, 0.085, 0.32, 0.4), (0, 0.29, 0.05))
    dos = uni([0, 1, -0.20])
    siege('Cuir rouge', poser(coussin(0.36, 0.42, 0.095, 0.45), (0, 0.72, -0.31), y=dos, z=uni(np.cross([1, 0, 0], dos))), (0, 0, 0))
    for y in (0.62, 0.76, 0.90):      # capitons
        for v in (-0.17, 0, 0.17) if y != 0.76 else (-0.085, 0.085):
            siege('Laiton antique', sphere(0.010, 8), (v, y, -0.205 - 0.20 * (y - 0.72)))
    t = c - e * 0.72 + d * 0.30 + HAUT * 0.010      # une petite table, sa lampe
    la('Fosse • table', 'Noyer ciré', tour([(0.15, 0), (0.15, 0.02), (0.03, 0.05), (0.022, 0.12), (0.03, 0.25), (0.022, 0.40), (0.05, 0.47), (0.235, 0.49), (0.245, 0.50), (0.245, 0.515), (0.235, 0.52), (0, 0.52)], 28), t)
    lampe(la, t + HAUT * 0.52 + d * 0.08, uni(e + d * 0.3), uni(d - e * 0.3), 1.15)
    for i, (m, g) in enumerate((('Cuir rouge', 0.3), ('Tapis bleu', -0.2), ('Tapis or', 0.55))):
        u, w = e * math.cos(g) + d * math.sin(g), d * math.cos(g) - e * math.sin(g)
        livre(la, t - d * 0.09 + e * 0.05 + HAUT * (0.52 + 0.035 * i), u, w, m, 0.075, 0.105 - 0.008 * i, 0.0165)
    for i in range(6):      # et une pile par terre
        g = h.uniform(-0.5, 0.5)
        livre(la, c + e * 0.78 + d * 0.38 + HAUT * (0.010 + 0.043 * i), e * math.cos(g) + d * math.sin(g), d * math.cos(g) - e * math.sin(g), ('Cuir rouge', 'Tapis bleu', 'Noyer ciré', 'Tapis or', 'Abat-jour', 'Cuir rouge')[i], h.uniform(0.09, 0.12), h.uniform(0.13, 0.16), 0.021)


def livre(la, p, u, w, m, x, z, y):
    la('Fosse • livres', 'Tranche des volumes', boite(x - 0.006, y - 0.004, z - 0.005), p + HAUT * y, u, HAUT, w)
    for s in (-1, 1):
        la('Fosse • livres', m, boite(x, 0.002, z), p + HAUT * (y + s * (y - 0.002)), u, HAUT, w)
    la('Fosse • livres', m, boite(0.002, y, z), p + HAUT * y - u * x, u, HAUT, w)


def malles(la, h, secteur):
    """En face, des malles de voyage."""
    bas = -2.058
    for ou, g, (x, y, z), m in (((5.02, 0.0, 0), 0.10, (0.46, 0.25, 0.27), 'Cuir rouge'), ((5.02, 0.06, 0.52), 0.32, (0.33, 0.17, 0.21), 'Noyer ciré'), ((5.05, 0.05, 0), -0.25, (0.27, 0.32, 0.25), 'Noyer ciré')):
        a = (secteur - (y > 0.3)) * math.pi / 10
        d, e = np.array([math.sin(a), 0, math.cos(a)]), np.array([math.cos(a), 0, -math.sin(a)])
        c = d * (ou[0] + TOTAL) + e * ou[1] + HAUT * (bas + ou[2] + y)
        u, w = e * math.cos(g) + d * math.sin(g), d * math.cos(g) - e * math.sin(g)
        pose = lambda q, f, *t: la('Fosse • malles', q, poser(f, *t), c, u, HAUT, w)
        pose(m, coussin(x, y, z, 0.12, 40), (0, 0, 0))
        for v in (-0.62, 0.62):      # des sangles de laiton
            pose('Laiton antique', boite(0.021, y + 0.006, z + 0.006), (v * x, 0, 0))
        pose('Laiton antique', boite(x + 0.004, 0.008, z + 0.004), (0, y * 0.42, 0))
        pose('Laiton doré', boite(0.036, 0.042, 0.012), (0, y * 0.42, -z - 0.004))
        for i in (-1, 1):
            for j in (-1, 1):
                for l in (-1, 1):
                    pose('Laiton doré', coussin(0.036, 0.036, 0.036, 0.4, 12), (i * (x - 0.026), j * (y - 0.026), l * (z - 0.026)))


def ajouter(P, N, M, Q, noms_matieres, noms):
    """Les morceaux en plus : (morceau, matière, points, normales)."""
    h, la = np.random.default_rng(11), Atelier()
    k = noms.index('Sas • médaillons gallifréens')
    ici = (Q == k) & (M == noms_matieres.index('Bronze')) & (P[:, 0, 0] > 0)
    p, n = P[ici], N[ici]
    c = p.mean(1)[:, 1]
    bord = np.sort(c)
    coupes = bord[1:][np.diff(bord) > 0.03]
    rang, medaillons = np.searchsorted(coupes, c, 'right'), []
    for i in range(rang.max() + 1):      # chacun est ramené à un rayon de 1
        q, m = p[rang == i], n[rang == i]
        milieu = (q.reshape(-1, 3).min(0) + q.reshape(-1, 3).max(0)) / 2
        rayon = (q.reshape(-1, 3)[:, 1].max() - q.reshape(-1, 3)[:, 1].min()) / 2
        if len(q) > 200:
            w = q - milieu
            medaillons.append((np.stack([w[..., 0] / rayon, w[..., 1] / rayon, w[..., 2]], -1) * [1, 1, -1], m * [1, 1, -1]))
    console(la, h)
    colonne(la)
    voute(la, h)
    galerie(la, h, (medaillons, P[np.array(['les livres' in x for x in noms])[Q]]))
    dessous(la, h)
    import secrete_neuf      # il se sert des formes d'ici
    secrete_neuf.ajouter(la, h, noms, P, Q)
    return la.pieces
