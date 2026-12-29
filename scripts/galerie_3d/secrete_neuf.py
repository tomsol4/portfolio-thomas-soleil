"""Ce qui habite la place gagnée par secrete_large.py : un sol gravé autour de la console, un planétaire de laiton sous la voûte, des
lanternes, un tapis devant les livres, de quoi s'asseoir, et en bas un atelier. Appelé par secrete_detail.py (ajouter), avec ses formes
et ses matières ; dans les mesures du modèle : y vers le haut, les portes vers +z, un secteur tous les 18°.
"""
import math

import numpy as np

import secrete_detail as S
from secrete_large import haut, loin

HAUT, PLATEAU, GALERIE, FOSSE = S.HAUT, 0.0105, 1.142, -2.058
CADRANS = []      # les cadrans : milieu, face, rayon. Leurs traits et leurs aiguilles sont si près qu'ils y feraient des ombres noires (secrete.py)
AXES = {}      # ce qui tourne ailleurs qu'autour de la colonne : le milieu, l'axe (secrete.py le donne à la page)
uni, tour, tube, tore, boite, coussin, sphere, poser, nappe = S.uni, S.tour, S.tube, S.tore, S.boite, S.coussin, S.sphere, S.poser, S.nappe


def ajouter(la, h, noms, P, Q):
    sol_grave(la, h)
    planetaire(la)
    lanternes(la, h)
    appliques(la, noms, P, Q)
    tapis(la)
    la('Console • commandes', 'Laiton doré', poser(tore(1.315, 0.013, 72, 8), (0, 0.79, 0)))      # une main courante autour de la console
    for k in range(12):
        a = k * math.pi / 6 + math.pi / 12
        la('Console • commandes', 'Laiton antique', tube([(r * math.sin(a), y, r * math.cos(a)) for r, y in ((1.08, 0.755), (1.22, 0.76), (1.315, 0.79))], 0.008, 6))
    meubler(la, h, -17, 3.42, PLATEAU, patere)
    meubler(la, h, 17.5, 3.50, PLATEAU, plante)
    meubler(la, h, 198, 3.48, PLATEAU, plante)
    meubler(la, h, 102.5, 3.30, PLATEAU, siege)      # le long du bord : on tourne à l'aise autour de la console
    meubler(la, h, 252, 3.36, PLATEAU, siege)
    meubler(la, h, 91, 3.38, PLATEAU, the)
    meubler(la, h, 306, 3.70, PLATEAU, gramophone)
    meubler(la, h, 180, 6.72, FOSSE, etabli)
    meubler(la, h, 198, 6.55, FOSSE, tableau)
    meubler(la, h, 234, 7.05, FOSSE, horloge)
    meubler(la, h, 108, 6.35, FOSSE, globe)
    meubler(la, h, 306, 6.75, FOSSE, tonneaux)
    meubler(la, h, 54, 6.75, FOSSE, plante)
    ampoules(la, h)
    for degres, r in ((180, 6.50), (108, 6.35), (306, 6.50)):
        meubler(la, h, degres, r, FOSSE + 1.98, suspension)
    machinerie(la, h)
    for degres in (16.47, 306.0, 343.53):
        meubler(la, h, degres, 7.606, 0, porte)
    horloges(la, h, noms, P, Q)
    carte_du_ciel(la, h, noms, P, Q)


def meubler(la, h, degres, r, y, objet):
    """objet(la, h, pose) : pose(morceau, matière, forme, où) ; x : le long du cercle, z : vers le dehors."""
    a = math.radians(degres)
    d, e = np.array([math.sin(a), 0, math.cos(a)]), np.array([math.cos(a), 0, -math.sin(a)])
    p = d * r + HAUT * y

    def pose(morceau, matiere, f, ou=(0, 0, 0), **repere):
        la(morceau, matiere, poser(f, ou, **repere) if repere else (f[0] + np.array(ou, float), f[1]), p, e, HAUT, d)
    pose.axe = lambda ou: (p + e * ou[0] + HAUT * ou[1] + d * ou[2], d)
    objet(la, h, pose)


# ---------- Le sol du plateau ----------
def ruban(r, l, n=48, a0=0.0, a1=2 * math.pi):      # un filet plat, posé au sol
    return tour([(r + l / 2, 0), (r - l / 2, 0)], n, a0, a1)


def sol_grave(la, h):
    y, nom = PLATEAU + 0.0016, 'Plateau • gravure'
    for r, l in ((2.475, 0.030), (2.545, 0.008), (3.375, 0.008), (3.445, 0.030)):
        la(nom, 'Laiton doré', poser(ruban(r, l, 160), (0, y, 0)))
    for k in range(10):
        a = (k + 0.5) * math.pi / 5
        c = np.array([math.sin(a), 0, math.cos(a)]) * 2.96 + HAUT * y
        cercle = lambda q, r, l, m='Laiton doré', n=40: la(nom, m, ruban(r, l, n), q)
        cercle(c, 0.355, 0.016), cercle(c, 0.325, 0.006), cercle(c, 0.10 + 0.05 * (k % 3), 0.009)
        w, points = h.uniform(0, 2 * math.pi), []
        for i in range(3 + k % 3):      # des cercles accrochés au grand, et les traits qui les relient
            w += 2 * math.pi / (3 + k % 3) + h.uniform(-0.25, 0.25)
            r = h.uniform(0.045, 0.095)
            q = c + np.array([math.sin(w), 0, math.cos(w)]) * (0.318 - r)
            points.append((q, r))
            cercle(q, r, 0.007, n=28)
            if i % 2:
                cercle(q, r * 0.55, 0.005, n=20)
            else:
                la(nom, 'Laiton doré', tour([(r * 0.28, 0), (0, 0)], 16), q)
        for (q, r), (u, t) in zip(points, points[1:] + points[:1]):
            v = uni(u - q)
            A, B = q + v * r, u - v * t
            if np.linalg.norm(u - q) > r + t + 0.02:
                la(nom, 'Laiton doré', poser(trait(np.linalg.norm(B - A), 0.005), (A + B) / 2, v, HAUT, np.cross(v, HAUT)))
        b = k * math.pi / 5      # entre deux gravures, un œil de verre éclairé
        q = np.array([math.sin(b), 0, math.cos(b)]) * 2.96 + HAUT * y
        la(nom, 'Laiton antique', tour([(0.098, 0), (0.092, 0.004), (0.072, 0.004), (0.070, 0.0015)], 32), q)
        la(nom, 'Faisceau au sol', tour([(0.071, 0.0015), (0, 0.0015)], 32), q)
        for r in (2.62, 3.30):
            la(nom, 'Laiton antique', tour([(0.018, 0), (0.014, 0.004), (0, 0.005)], 12), np.array([math.sin(b), 0, math.cos(b)]) * r + HAUT * y)


def trait(l, e):
    return S.faces(*(np.array([[x * l / 2, 0, z * e / 2]]) for x, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))), HAUT[None])


# ---------- Sous la voûte ----------
def planetaire(la):
    """Cinq planètes au bout de bras de laiton ; la page les fait tourner autour de la colonne, chacune à son allure."""
    y0 = 3.335
    for n, (r, y, taille, a, m) in enumerate(((1.62, 3.44, 0.062, 0.4, 'Cuivre martelé'), (2.06, 3.52, 0.105, 2.3, 'Laiton antique'), (2.56, 3.40, 0.115, 4.1, 'Commande · turquoise'), (3.12, 3.56, 0.20, 5.4, 'Bronze'), (3.74, 3.46, 0.155, 1.3, 'Table de commande · champagne'))):
        nom, d = f'Planétaire {n + 1}', np.array([math.sin(a), 0, math.cos(a)])
        e, base = np.cross(HAUT, d), y0 + 0.030 * n
        la(nom, 'Laiton doré', tour([(0.445, base - 0.012), (0.470, base - 0.012), (0.470, base + 0.012), (0.445, base + 0.012)], 48))
        haut_bras = y + taille + 0.20
        pts = [d * (0.46 + (r - 0.46) * t) + HAUT * (base + (haut_bras - base) * math.sin(t * math.pi / 2) + 0.10 * math.sin(t * math.pi)) for t in np.linspace(0, 1, 18)]
        la(nom, 'Laiton doré', tube(pts, np.linspace(0.013, 0.007, 18), 8))
        la(nom, 'Laiton doré', tube([pts[-1], d * r + HAUT * (y + taille * 0.9)], 0.0045, 6))
        la(nom, 'Laiton antique', sphere(0.017, 10), pts[-1])
        la(nom, m, sphere(taille, 30), d * r + HAUT * y)
        la(nom, 'Laiton antique', tour([(0.05, -0.05), (0.05, 0.0), (0.02, 0.03), (0, 0.03)], 16), -d * 0.62 + HAUT * base)      # le contrepoids
        la(nom, 'Laiton doré', tube([-d * 0.46 + HAUT * base, -d * 0.62 + HAUT * base], 0.009, 6))
        if n == 3:      # Saturne
            x = uni(d * 0.9 + HAUT * 0.42)
            v = uni(np.cross(x, e))
            for r0, r1 in ((0.27, 0.315), (0.325, 0.375)):
                for s in (1, -1):
                    la(nom, 'Laiton doré' if r0 < 0.3 else 'Laiton antique', tour([(r1, 0), (r0, 0)], 56), d * r + HAUT * y, x, v * s, np.cross(x, v * s))
        if n in (2, 4):      # leurs lunes
            for i in range(1 + (n == 4)):
                q = d * r + HAUT * (y + 0.02 * i) + (e * math.cos(i * 2.2) + d * math.sin(i * 2.2)) * (taille + 0.075)
                la(nom, 'Aluminium ivoire', sphere(0.024, 12), q)
                la(nom, 'Laiton doré', tube([d * r + HAUT * (y + 0.02 * i), q], 0.0025, 5))


def lanternes(la, h):
    for k in range(10):
        a = (k + 0.5) * math.pi / 5
        d = np.array([math.sin(a), 0, math.cos(a)])
        y = 2.62 + 0.14 * (k % 2)
        p, nom = d * 4.62 + HAUT * y, 'Voûte • lanternes'
        la(nom, 'Laiton doré', tube([p + HAUT * 0.15, p + HAUT * 1.2, d * 4.62 + HAUT * 5.20], 0.006, 6))
        la(nom, 'Laiton antique', tour([(0.085, 0.075), (0.090, 0.085), (0.060, 0.115), (0.022, 0.135), (0.016, 0.165), (0, 0.17)], 20), p)
        la(nom, 'Laiton antique', tour([(0, -0.118), (0.030, -0.112), (0.070, -0.090), (0.078, -0.080), (0.070, -0.076)], 20), p)
        la(nom, 'Cristal', tour([(0.072, -0.078), (0.084, 0.0), (0.078, 0.078)], 20), p)
        for i in range(4):
            b = i * math.pi / 2 + a
            q = np.array([math.sin(b), 0, math.cos(b)])
            la(nom, 'Laiton doré', tube([p + q * 0.075 - HAUT * 0.080, p + q * 0.090, p + q * 0.082 + HAUT * 0.080], 0.0042, 5))
        la(nom, 'Ampoule', sphere(0.024, 12), p - HAUT * 0.005)
        la(nom, 'Laiton doré', tube([p - HAUT * 0.09, p - HAUT * 0.03], 0.010, 8))
    for k in range(20):      # des câbles, de la couronne jusqu'aux arcs
        a = k * math.pi / 10 + h.uniform(-0.05, 0.05)
        b, creux = a + h.uniform(-0.12, 0.12), h.uniform(0.25, 0.60)
        t = np.linspace(0, 1, 22)
        r, w, y = 1.15 + (6.35 - 1.15) * t, a + (b - a) * t, 5.55 + (4.75 - 5.55) * t - creux * np.sin(t * math.pi)
        la('Voûte • câbles', ('Câble', 'Câble', 'Cuivre martelé')[k % 3], tube(np.stack([r * np.sin(w), y, r * np.cos(w)], 1), (0.011, 0.016, 0.009)[k % 3], 6))


def appliques(la, noms, P, Q):
    """Au-dessus de chaque bibliothèque, une petite lampe de laiton penchée vers les livres."""
    for i, nom in enumerate(noms):
        if 'menuiseries' in nom:
            p = P[Q == i].reshape(-1, 3)
            c = p.mean(0)
            a = round(math.atan2(c[0], c[2]) / (math.pi / 10)) * math.pi / 10
            d, e = np.array([math.sin(a), 0, math.cos(a)]), np.array([math.cos(a), 0, -math.sin(a)])
            sommet, devant = p[:, 1].max(), (p @ d).min()
            for v in (-0.45, 0.45) if sommet > 2.6 else ():
                o = d * (devant + 0.02) + e * v + HAUT * sommet
                la('Galerie • appliques', 'Laiton doré', tube([o, o + HAUT * 0.07 - d * 0.02, o + HAUT * 0.10 - d * 0.10, o + HAUT * 0.075 - d * 0.18], 0.006, 7))
                la('Galerie • appliques', 'Laiton antique', tube([o - e * 0.13 + HAUT * 0.075 - d * 0.18, o + HAUT * 0.075 - d * 0.18, o + e * 0.13 + HAUT * 0.075 - d * 0.18], 0.021, 12))
                la('Galerie • appliques', 'Ruban', boite(0.115, 0.002, 0.012), o + HAUT * 0.053 - d * 0.18)


def tapis(la):
    a0, a1, y = math.radians(17), math.radians(343), GALERIE + 0.004
    for r0, r1, m in ((7.02, 6.97, 'Tapis or'), (6.97, 6.90, 'Cuir rouge'), (6.90, 6.885, 'Tapis or'), (6.885, 6.415, 'Tapis bleu'), (6.415, 6.40, 'Tapis or'), (6.40, 6.33, 'Cuir rouge'), (6.33, 6.28, 'Tapis or')):
        la('Galerie • tapis', m, tour([(r0, y), (r1, y)], 110, a0, a1))
    for k in range(66):      # des losanges dorés tout du long
        a = a0 + (k + 0.5) * (a1 - a0) / 66
        d, e = np.array([math.sin(a), 0, math.cos(a)]), np.array([math.cos(a), 0, -math.sin(a)])
        c = d * 6.65 + HAUT * (y + 0.0012)
        for r, l in ((0.17, 0.018), (0.07, 0.07)):
            A = [c + d * r, c + e * r * 0.8, c - d * r, c - e * r * 0.8]
            B = [c + (q - c) * max(1 - l / r, 0) for q in A]
            la('Galerie • tapis', 'Tapis or', S.faces(np.array(A), np.array(A[1:] + A[:1]), np.array(B[1:] + B[:1]), np.array(B), np.repeat(HAUT[None], 4, 0)))


def porte(la, h, pose):
    """Les trois portes de la galerie, noires dans le modèle : un liseré de lumière, un hublot d'opale, un volant, des rivets."""
    nom, y = 'Galerie • hublots', 2.50
    bord = np.array([(0.735, 1.80), (0.765, 1.88), (0.765, 2.54), (0.525, 2.985), (0.335, 3.125)])
    bord = np.concatenate([bord * [-1, 1], bord[::-1]])
    filet = lambda m, e, r, z: pose(nom, m, tube([(u * e, 2.35 + (v - 2.35) * e, z) for u, v in bord], r, 8))
    filet('Laiton antique', 1.018, 0.010, -0.006), filet('Ruban', 1.0, 0.0085, -0.010), filet('Laiton antique', 0.982, 0.010, -0.006)
    long = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(bord, axis=0), axis=1))])
    for t in np.linspace(0.08, long[-1] - 0.08, 27):
        u, v = (np.interp(t, long, bord[:, k]) for k in (0, 1))
        pose(nom, 'Laiton antique', tour([(0.013, 0), (0.010, 0.006), (0, 0.009)], 9), (u * 0.925, 2.35 + (v - 2.35) * 0.925, 0), **DEVANT)
    pose(nom, 'Laiton antique', tour([(0.375, 0), (0.375, 0.022), (0.350, 0.040), (0.300, 0.044), (0.282, 0.030), (0.278, 0.006)], 64), (0, y, 0), **DEVANT)
    pose(nom, 'Laiton doré', tore(0.292, 0.008, 64, 7), (0, y, -0.042), **DEVANT)
    pose(nom, 'Cadran', tour([(0.280, 0.007), (0, 0.007)], 48), (0, y, 0), **DEVANT)
    for k in range(12):
        a = k * math.pi / 6 + math.pi / 12
        pose(nom, 'Laiton doré', tour([(0.014, 0), (0.014, 0.007), (0.010, 0.011), (0, 0.012)], 6), (0.330 * math.sin(a), y + 0.330 * math.cos(a), -0.041), **DEVANT)
    cercle = lambda u, v, r, l: pose(nom, 'Bakélite', tour([(r + l / 2, 0), (r + l / 2, 0.006), (r - l / 2, 0.006), (r - l / 2, 0)], max(20, int(r * 200))), (u, y + v, -0.007), **DEVANT)
    cercle(0, 0, 0.245, 0.012), cercle(0, 0, 0.222, 0.004)      # les mêmes cercles que sur le sol
    w, points = h.uniform(0, 2 * math.pi), []
    for i in range(3 + int(h.integers(3))):
        w += h.uniform(1.25, 1.75)
        r = h.uniform(0.035, 0.080)
        p = np.array([math.sin(w), math.cos(w)]) * (0.215 - r)
        cercle(*p, r, 0.007), cercle(*p, r * 0.45, 0.005)
        points.append((p, r))
    for (p, r), (q, t) in zip(points, points[1:]):
        v, l = uni(q - p), np.linalg.norm(q - p)
        if l > r + t + 0.02:
            A, B = p + v * r, q - v * t
            pose(nom, 'Bakélite', tube([(A[0], y + A[1], -0.010), (B[0], y + B[1], -0.010)], 0.003, 5))
    pose(nom, 'Laiton antique', tour([(0.055, 0), (0.050, 0.020), (0.022, 0.030), (0.018, 0.075), (0.030, 0.080), (0.026, 0.100), (0, 0.104)], 22), (0, 1.94, 0), **DEVANT)      # le volant
    pose(nom, 'Laiton doré', tore(0.125, 0.011, 40, 8), (0, 1.94, -0.088), **DEVANT)
    for k in range(5):
        a = k * 2 * math.pi / 5 + 0.3
        pose(nom, 'Laiton doré', tube([(0, 1.94, -0.088), (0.125 * math.sin(a), 1.94 + 0.125 * math.cos(a), -0.088)], 0.007, 7))


# ---------- Les deux murs que l'on a devant soi en haut des escaliers ----------
def au_mur(noms, P, Q, n, y):
    """Le milieu du mur de ce secteur, à cette hauteur : le point, la droite de qui le regarde, et la direction du dehors."""
    a = n * math.pi / 10
    d, e = np.array([math.sin(a), 0, math.cos(a)]), np.array([math.cos(a), 0, -math.sin(a)])
    T = P[np.isin(Q, [k for k, x in enumerate(noms) if 'Fond de galerie' in x])]
    c, face = T.mean(1), np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    aire = np.linalg.norm(face, axis=1)
    ici = (np.abs(c @ e) < 0.7) & (c @ d > 6) & (c[:, 1] > 1.7) & (c[:, 1] < 3.5) & (np.abs(face @ d) > 0.9 * aire)
    p, ordre = c[ici] @ d, np.argsort(c[ici] @ d)
    somme = np.cumsum(aire[ici][ordre])
    return d * (p[ordre][np.searchsorted(somme, somme[-1] / 2)] - 0.012) + HAUT * y, -e, d


def cadran(la, nom, c, droite, d, r, heure, cadre, fond, encre, vrai=''):      # vrai : ses aiguilles tournent, la page les met à l'heure
    repere = dict(x=droite, y=-d, z=HAUT)
    CADRANS.append((c, -d, r * 0.92))
    la(nom, cadre, tour([(r, -0.012), (r * 1.05, 0.004), (r * 1.03, 0.024), (r * 0.94, 0.030), (r * 0.90, 0.012)], 44), c, **repere)
    la(nom, fond, tour([(r * 0.92, 0.011), (r * 0.6, 0.011), (r * 0.25, 0.011), (0, 0.011)], 40), c, **repere)
    def aiguille(a, r0, r1, l, z, nom=nom):
        s, k = math.sin(a), math.cos(a)
        la(nom, encre, boite(l * r, (r1 - r0) * r / 2, 0.0012), c + (droite * s + HAUT * k) * (r0 + r1) / 2 * r - d * z, droite * k - HAUT * s, droite * s + HAUT * k, d)
    for k in range(12):
        aiguille(k * math.pi / 6, 0.74 if k % 3 else 0.68, 0.86, 0.013 if k % 3 else 0.024, 0.0125)
    if vrai:
        AXES[f'{vrai} • heures'] = AXES[f'{vrai} • minutes'] = (c, d)
        aiguille(0, -0.10, 0.50, 0.026, 0.0150, f'{vrai} • heures'), aiguille(0, -0.14, 0.76, 0.016, 0.0175, f'{vrai} • minutes')
    else:
        aiguille(heure / 12 * 2 * math.pi, -0.10, 0.50, 0.026, 0.0150), aiguille(heure % 1 * 2 * math.pi, -0.14, 0.76, 0.016, 0.0175)
    la(nom, 'Laiton doré', tour([(r * 0.045, 0.012), (r * 0.045, 0.021), (0, 0.023)], 14), c, **repere)


def horloges(la, h, noms, P, Q):
    """Dix horloges, dix heures différentes : il est toujours l'heure quelque part. Celle du milieu donne la vraie."""
    c, droite, d = au_mur(noms, P, Q, 9, 2.55)
    styles = (('Laiton doré', 'Cadran', 'Bakélite'), ('Noyer ciré', 'Aluminium ivoire', 'Bakélite'), ('Laiton antique', 'Ardoise', 'Laiton doré'), ('Cuivre martelé', 'Cadran', 'Bakélite'), ('Bakélite', 'Aluminium ivoire', 'Bakélite'))
    for i, (u, v, r) in enumerate(((0.0, 0.10, 0.29), (-0.53, 0.38, 0.17), (0.50, 0.44, 0.145), (-0.60, -0.08, 0.13), (0.54, 0.00, 0.19), (-0.36, -0.46, 0.18), (0.08, -0.46, 0.125), (0.50, -0.50, 0.155), (-0.14, 0.62, 0.105), (0.20, 0.60, 0.075))):
        cadran(la, 'Galerie • horloges', c + droite * u + HAUT * v, droite, d, r, h.uniform(0, 12), *styles[i * 3 % 5], vrai='' if i else 'Horloge murale')


def carte_du_ciel(la, h, noms, P, Q):
    """Un grand cadran d'émail bleu : les étoiles, les constellations, le cercle de l'année, le soleil au milieu."""
    nom = 'Galerie • carte du ciel'
    c, droite, d = au_mur(noms, P, Q, 18, 2.58)
    repere, ou = dict(x=droite, y=-d, z=HAUT), lambda u, v, w=0.0: c + droite * u + HAUT * v - d * w
    disque = lambda m, profil, n, u=0.0, v=0.0, w=0.0: la(nom, m, tour(profil, n), ou(u, v, w), **repere)
    disque('Alvéoles · lumière', [(0.825, -0.02), (0.825, -0.002), (0.79, 0.0)], 72)
    CADRANS.append((c, -d, 0.70))
    disque('Laiton antique', [(0.775, -0.01), (0.775, 0.020), (0.76, 0.032), (0.705, 0.032), (0.695, 0.012)], 88)
    disque('Émail bleu nuit', [(r, 0.012) for r in (0.70, 0.58, 0.45, 0.31, 0.16, 0)], 72)
    def trait_or(a, r0, r1, l, m='Laiton doré', z=0.0135):
        s, k = math.sin(a), math.cos(a)
        la(nom, m, boite(l / 2, (r1 - r0) / 2, 0.0008), ou(s * (r0 + r1) / 2, k * (r0 + r1) / 2, z), droite * k - HAUT * s, droite * s + HAUT * k, d)
    for k in range(72):
        trait_or(k * math.pi / 36, 0.715 if k % 6 else 0.708, 0.745 if k % 6 else 0.755, 0.004 if k % 6 else 0.010, 'Bakélite', 0.0325)
    for k in range(12):
        trait_or(k * math.pi / 6, 0.13, 0.66, 0.0022)
    for r, l, u, v in ((0.665, 0.006, 0, 0), (0.645, 0.002, 0, 0), (0.36, 0.0025, 0, 0), (0.42, 0.007, 0.10, 0.12), (0.395, 0.002, 0.10, 0.12)):
        disque('Laiton doré', [(r + l / 2, 0.0142), (r - l / 2, 0.0142)], 72, u, v)
    for _ in range(9):      # des constellations
        a, r = h.uniform(0, 2 * math.pi), h.uniform(0.22, 0.52)
        p, cap, points = np.array([r * math.sin(a), r * math.cos(a)]), h.uniform(0, 2 * math.pi), []
        for _ in range(h.integers(4, 7)):
            points.append(p)
            cap += h.uniform(-1.1, 1.1)
            q = p + h.uniform(0.06, 0.12) * np.array([math.sin(cap), math.cos(cap)])
            p = q if np.linalg.norm(q) < 0.61 else p * 0.8
        for p, q in zip(points, points[1:]):
            la(nom, 'Constellations', tube([ou(*p, 0.0145), ou(*q, 0.0145)], 0.0016, 4))
        for p in points:
            disque('Étoiles', [(h.uniform(0.0055, 0.0095), 0.0125), (0.002, 0.018), (0, 0.018)], 8, *p)
    for _ in range(80):
        a, r = h.uniform(0, 2 * math.pi), 0.62 * math.sqrt(h.random())
        disque('Étoiles', [(h.uniform(0.0025, 0.0045), 0.0125), (0, 0.0155)], 6, r * math.sin(a), r * math.cos(a))
    disque('Laiton doré', [(0.075, 0.012), (0.070, 0.024), (0.045, 0.031), (0, 0.033)], 32)
    for k in range(16):
        trait_or(k * math.pi / 8 + 0.1, 0.075, 0.125 if k % 2 else 0.105, 0.010 if k % 2 else 0.006, z=0.017)
    for a, l, m, r in ((0.7, 0.60, 'Laiton antique', 0.030), (3.9, 0.44, 'Nickel poli', 0.024)):      # deux aiguilles : le soleil, la lune
        trait_or(a, 0.07, l, 0.009, m, 0.022)
        disque(m, [(r, 0.018), (r, 0.028), (r * 0.6, 0.032), (0, 0.032)], 22, l * math.sin(a), l * math.cos(a))


# ---------- Sur le plateau ----------
def patere(la, h, pose):
    """Un porte-manteau, un chapeau, une très longue écharpe et un parapluie."""
    nom = 'Plateau • porte-manteau'
    pose(nom, 'Noyer ciré', tour([(0.17, 0), (0.17, 0.02), (0.05, 0.05), (0.024, 0.09), (0.020, 0.5), (0.030, 0.55), (0.020, 0.60), (0.018, 1.62), (0.032, 1.67), (0.018, 1.72), (0.026, 1.78), (0, 1.81)], 18))
    for k in range(6):
        a = k * math.pi / 3 + 0.3
        q = np.array([math.sin(a), 0, math.cos(a)])
        pose(nom, 'Noyer ciré', tube([HAUT * 1.60, HAUT * 1.58 + q * 0.09, HAUT * 1.64 + q * 0.17, HAUT * 1.71 + q * 0.18], [0.013, 0.012, 0.010, 0.012], 8))
        pose(nom, 'Laiton doré', sphere(0.015, 10), HAUT * 1.715 + q * 0.18)
    a = 0.3
    q = np.array([math.sin(a), 0, math.cos(a)])
    pose(nom, 'Cuir brun', tour([(0.0, 0.0), (0.135, -0.004), (0.165, 0.008), (0.135, 0.004), (0.088, 0.008), (0.084, 0.09), (0.070, 0.108), (0.03, 0.098), (0, 0.10)], 30), HAUT * 1.715 + q * 0.185, y=uni(HAUT + q * 0.35), x=uni(np.cross(HAUT + q * 0.35, [0, 0, 1.0])), z=uni(np.cross(np.cross(HAUT + q * 0.35, [0, 0, 1.0]), HAUT + q * 0.35)))
    pose(nom, 'Cuir rouge', tour([(0.0895, 0.010), (0.0885, 0.032)], 30), HAUT * 1.715 + q * 0.185, y=uni(HAUT + q * 0.35), x=uni(np.cross(HAUT + q * 0.35, [0, 0, 1.0])), z=uni(np.cross(np.cross(HAUT + q * 0.35, [0, 0, 1.0]), HAUT + q * 0.35)))
    a = 0.3 + 4 * math.pi / 3      # l'écharpe, à cheval sur une patère, un pan bien plus long que l'autre
    q = np.array([math.sin(a), 0, math.cos(a)])
    w = np.cross(HAUT, q)
    chemin = [(-0.045, y) for y in np.linspace(0.62, 1.55, 16)] + [(-0.03, 1.63), (0.0, 1.665), (0.03, 1.63)] + [(0.045 + 0.02 * math.sin(6 * y), y) for y in np.linspace(1.55, 0.10, 26)] + [(0.10, 0.035), (0.20, 0.02), (0.33, 0.018)]
    chemin = np.array(chemin)
    couleurs = ('Laine rouge', 'Laine or', 'Laine brune', 'Laine verte', 'Laine or', 'Laine bleue')
    for i in range(0, len(chemin) - 1):
        c = chemin[i:i + 2]
        G = np.stack([np.stack([q * (0.16 + x + 0.012 * math.sin(3 * u + 9 * y)) + w * u * 0.085 + HAUT * y for u in np.linspace(-1, 1, 7)]) for x, y in c])
        t = uni(np.array([c[1][1] - c[0][1], -(c[1][0] - c[0][0])]))
        n = q * t[0] + HAUT * t[1]
        n = n * (1 if (n @ q) * (1 if i > 17 else -1) >= 0 else -1) if abs(n @ q) > 0.3 else HAUT
        pose(nom, couleurs[(i // 2) % 6], nappe(G, np.tile(n, (2, 7, 1))))
        pose(nom, couleurs[(i // 2) % 6], nappe(G - n * 0.004, np.tile(-n, (2, 7, 1))))
    pose(nom, 'Laiton antique', tour([(0.075, 0), (0.080, 0.30), (0.083, 0.305), (0.076, 0.31), (0.072, 0.02), (0, 0.02)], 20), (0.30, 0, 0.05))
    pose(nom, 'Câble', tube([(0.30, 0.03, 0.05), (0.33, 0.35, 0.07), (0.36, 0.72, 0.085)], [0.006, 0.030, 0.012], 10))
    pose(nom, 'Noyer ciré', tube([(0.36, 0.72, 0.085), (0.37, 0.84, 0.09), (0.355, 0.89, 0.09), (0.325, 0.89, 0.085), (0.315, 0.85, 0.08)], 0.010, 8))


def plante(la, h, pose):
    nom = 'Plantes'
    pose(nom, 'Cuivre martelé', tour([(0.12, 0), (0.16, 0.10), (0.175, 0.24), (0.185, 0.27), (0.178, 0.285), (0.165, 0.27), (0.158, 0.235), (0, 0.235)], 26))
    for i in range(34):
        a, l, monte = i * 2.399, h.uniform(0.38, 0.66), h.uniform(0.35, 1.0)
        q, w = np.array([math.sin(a), 0, math.cos(a)]), np.array([math.cos(a), 0, -math.sin(a)])
        t = np.linspace(0, 1, 9)
        ligne = np.stack([q * (0.02 + l * 0.62 * u) + HAUT * (0.235 + l * monte * 1.35 * u - l * 0.95 * u ** 2.4) for u in t])
        large = 0.030 * np.sin(np.clip(t * 0.93 + 0.07, 0, 1) * math.pi) ** 0.7 + 0.002
        G = np.stack([ligne + w * (large * s)[:, None] - HAUT * (abs(s) * large * -0.45)[:, None] for s in (-1, 0, 1)], 1)
        T = uni(np.gradient(ligne, axis=0))
        n = uni(np.cross(w, T))
        n = n * np.where(n[:, 1:2] < 0, -1, 1)
        pose(nom, 'Feuille', nappe(G, np.repeat(n[:, None], 3, 1)))


def siege(la, h, pose):
    """Un tabouret de cuir à dossier bas, sur un pied de laiton ; il regarde la console."""
    nom = 'Plateau • sièges'
    pose(nom, 'Laiton antique', tour([(0.24, 0), (0.24, 0.012), (0.20, 0.022), (0.045, 0.045), (0.030, 0.07), (0.030, 0.34), (0.045, 0.36), (0.045, 0.40), (0.024, 0.41), (0.024, 0.55), (0.12, 0.575), (0, 0.576)], 32))
    pose(nom, 'Laiton doré', tore(0.175, 0.011, 36, 8), (0, 0.24, 0))
    for k in range(3):
        a = k * 2 * math.pi / 3
        pose(nom, 'Laiton doré', tube([(0.03 * math.sin(a), 0.24, 0.03 * math.cos(a)), (0.175 * math.sin(a), 0.24, 0.175 * math.cos(a))], 0.007, 6))
    pose(nom, 'Cuir rouge', coussin(0.215, 0.052, 0.215, 0.75, 30), (0, 0.620, 0))
    pose(nom, 'Laiton doré', tore(0.212, 0.007, 40, 6), (0, 0.598, 0))
    for v in (-0.09, 0.09):
        pose(nom, 'Laiton antique', tube([(v, 0.575, 0.16), (v, 0.60, 0.235), (v, 0.80, 0.255)], 0.009, 7))
    G = np.stack([np.stack([[0.235 * math.sin(a), y, 0.255 * math.cos(a)] for a in np.linspace(-0.85, 0.85, 14)]) for y in (0.76, 0.785, 0.88, 0.905)])
    dedans, dehors = G * [0.80, 1, 0.80] + [0, 0, 0.0], G
    c = G * [1, 0, 1]
    pose(nom, 'Cuir rouge', nappe(dehors, c)), pose(nom, 'Cuir rouge', nappe(dedans, -c))
    for k, n in ((0, -HAUT), (-1, HAUT)):
        pose(nom, 'Cuir rouge', nappe(np.stack([dehors[k], dedans[k]]), np.tile(n, (2, 14, 1))))
    for k in (0, -1):
        pose(nom, 'Cuir rouge', nappe(np.stack([dehors[:, k], dedans[:, k]]), np.tile(np.array([-1.0 if k == 0 else 1.0, 0, 0]), (2, 4, 1))))


def the(la, h, pose):
    """Un guéridon, et le thé qui attend."""
    nom, y = 'Plateau • thé', 0.62
    pose(nom, 'Noyer ciré', tour([(0.17, 0), (0.17, 0.018), (0.035, 0.05), (0.022, 0.14), (0.032, 0.30), (0.020, 0.50), (0.05, 0.585), (0.255, 0.600), (0.265, 0.608), (0.258, 0.62), (0, 0.62)], 32))
    pose(nom, 'Laiton doré', tour([(0.150, 0.0), (0.158, 0.010), (0.152, 0.010), (0.146, 0.003), (0, 0.003)], 32), (0, y, 0))
    pose(nom, 'Nickel poli', tour([(0.035, 0), (0.060, 0.02), (0.068, 0.055), (0.055, 0.085), (0.034, 0.096), (0.036, 0.100), (0.016, 0.112), (0.006, 0.118), (0.010, 0.126), (0, 0.132)], 24), (0.02, y + 0.003, 0.03))
    pose(nom, 'Nickel poli', tube([(-0.035, y + 0.045, 0.03), (-0.075, y + 0.055, 0.03), (-0.095, y + 0.085, 0.03), (-0.112, y + 0.092, 0.03)], [0.014, 0.010, 0.0075, 0.006], 8))
    pose(nom, 'Bakélite', tube([(0.075, y + 0.080, 0.03), (0.108, y + 0.085, 0.03), (0.115, y + 0.055, 0.03), (0.082, y + 0.030, 0.03)], 0.006, 7))
    for x, z in ((-0.07, -0.075), (0.065, -0.085)):
        pose(nom, 'Aluminium ivoire', tour([(0.050, 0), (0.054, 0.004), (0.022, 0.004), (0.016, 0.008), (0.026, 0.020), (0.036, 0.042), (0.034, 0.042), (0.024, 0.020), (0, 0.018)], 22), (x, y + 0.003, z))
        pose(nom, 'Cuir brun', tour([(0.031, 0.036), (0, 0.036)], 18), (x, y + 0.003, z))
        pose(nom, 'Aluminium ivoire', tube([(x + 0.033, y + 0.038, z), (x + 0.050, y + 0.034, z), (x + 0.045, y + 0.018, z), (x + 0.026, y + 0.016, z)], 0.003, 6))
    livre = lambda ou, m, g: S.livre(lambda a, b, f, p, u, H, w: pose(nom, b, poser(f, p, u, H, w)), np.array(ou, float), np.array([math.cos(g), 0, math.sin(g)]), np.array([-math.sin(g), 0, math.cos(g)]), m, 0.055, 0.080, 0.013)
    livre((0.185, y, 0.07), 'Cuir rouge', 0.5), livre((0.188, y + 0.027, 0.07), 'Tapis bleu', 0.2)


def gramophone(la, h, pose):
    """Un vieux gramophone sur son meuble à disques ; le disque tourne (secrete.js)."""
    nom, y = 'Plateau • gramophone', 0.62
    for x in (-0.175, 0.175):
        for z in (-0.135, 0.135):
            pose(nom, 'Bois noirci', tube([(x, 0, z), (x * 0.96, 0.10, z * 0.96)], [0.012, 0.020], 8))
        pose(nom, 'Noyer ciré', boite(0.012, 0.25, 0.155), (x * 1.08, 0.35, 0))
    for v in (0.112, 0.355, 0.602):
        pose(nom, 'Noyer ciré', boite(0.20, 0.014, 0.165), (0, v, 0))
    pose(nom, 'Bois noirci', boite(0.185, 0.24, 0.006), (0, 0.35, 0.150))
    for bas in (0.126, 0.369):      # les disques, dans leurs pochettes
        x = -0.165
        while x < 0.150:
            l, g = h.uniform(0.004, 0.009), h.uniform(-0.03, 0.03)
            pose(nom, ('Cuir brun', 'Tranche des volumes', 'Cuir rouge', 'Tapis bleu', 'Tapis or', 'Tranche des volumes', 'Laine verte')[int(h.integers(7))], boite(l, 0.100, 0.125), (x + l, bas + 0.101, h.uniform(-0.008, 0.012)), x=uni([1, g, 0]), y=uni([-g, 1, 0]))
            x += 2 * l + h.uniform(0.001, 0.006)
    pose(nom, 'Noyer ciré', boite(0.195, 0.045, 0.165), (0, y + 0.041, 0)), pose(nom, 'Bois noirci', boite(0.205, 0.010, 0.175), (0, y + 0.006, 0)), pose(nom, 'Laiton doré', boite(0.200, 0.005, 0.170), (0, y + 0.088, 0))
    pose(nom, 'Laiton antique', tube([(0.195, y + 0.045, -0.04), (0.245, y + 0.045, -0.04), (0.245, y + 0.10, -0.04)], 0.005, 7)), pose(nom, 'Bakélite', tube([(0.245, y + 0.10, -0.04), (0.280, y + 0.10, -0.04)], [0.010, 0.012], 9))      # la manivelle
    haut = y + 0.093
    pose(nom, 'Laiton antique', tour([(0.120, 0), (0.120, 0.008), (0, 0.008)], 40), (-0.03, haut, -0.015))
    disque = lambda m, profil, n: pose('Disque', m, tour(profil, n), (-0.03, haut, -0.015))
    disque('Bakélite', [(0.143, 0.009), (0.143, 0.012), (0.138, 0.0128), (0.050, 0.0122)], 56), disque('Cuir rouge', [(0.050, 0.0126), (0, 0.0126)], 28), disque('Nickel poli', [(0.004, 0.012), (0.004, 0.022), (0, 0.024)], 8)
    pose('Disque', 'Tapis or', boite(0.020, 0.0004, 0.004), (-0.03, haut + 0.0130, 0.012)), pose('Disque', 'Tapis or', boite(0.013, 0.0004, 0.002), (-0.03, haut + 0.0130, -0.040))
    AXES['Disque'] = (pose.axe((-0.03, haut, -0.015))[0], HAUT)
    # le bras, puis le pavillon : il monte derrière et s'ouvre vers la console
    pose(nom, 'Laiton doré', tour([(0.026, 0), (0.026, 0.02), (0.018, 0.03), (0.018, 0.075), (0, 0.08)], 16), (0.150, haut - 0.004, 0.115))
    pose(nom, 'Nickel poli', tube([(0.150, haut + 0.062, 0.115), (0.142, haut + 0.068, 0.03), (0.100, haut + 0.052, -0.045), (0.066, haut + 0.034, -0.062)], [0.011, 0.009, 0.007, 0.006], 9))
    pose(nom, 'Nickel poli', tour([(0.024, -0.007), (0.024, 0.007), (0, 0.009)], 18), (0.056, haut + 0.034, -0.066), x=(0, 0, 1), y=uni([-0.75, 0.25, -0.6]), z=np.cross((0, 0, 1), uni([-0.75, 0.25, -0.6])))
    t = np.linspace(0, 1, 30)[:, None]
    A, B, C, D = (np.array(q) for q in ((0.150, haut + 0.07, 0.115), (0.155, haut + 0.42, 0.24), (0.045, haut + 0.60, 0.13), (-0.055, haut + 0.50, -0.20)))
    ligne, r = (1 - t) ** 3 * A + 3 * t * (1 - t) ** 2 * B + 3 * t * t * (1 - t) * C + t ** 3 * D, 0.013 + 0.055 * t[:, 0] ** 1.6 + 0.165 * t[:, 0] ** 6
    dehors, dedans = tube(ligne, r, 36), tube(ligne, r - 0.003, 36)
    pose(nom, 'Laiton doré', dehors), pose(nom, 'Cuivre martelé', (dedans[0], -dedans[1]))
    axe = uni(ligne[-1] - ligne[-2])
    cote = uni(np.cross(axe, HAUT))
    pose(nom, 'Laiton antique', tore(r[-1], 0.006, 48, 7), ligne[-1], x=cote, y=axe, z=np.cross(cote, axe))


# ---------- En bas ----------
def suspension(la, h, pose):
    """Une lampe d'atelier : un abat-jour émaillé, et une flaque de lumière dessous."""
    nom = 'Fosse • suspensions'
    pose(nom, 'Câble', tube([(0, 0.98, 0), (0, 0.20, 0)], 0.005, 6)), pose(nom, 'Laiton antique', tour([(0.030, 0.150), (0.030, 0.185), (0.012, 0.205), (0, 0.206)], 16))
    pose(nom, 'Abat-jour', tour([(0.205, 0.0), (0.200, 0.022), (0.120, 0.095), (0.055, 0.140), (0.030, 0.155)], 36)), pose(nom, 'Aluminium ivoire', tour([(0.030, 0.148), (0.055, 0.133), (0.117, 0.088), (0.195, 0.018), (0.205, 0.0)], 36))
    pose(nom, 'Ampoule', tour([(0, 0.004), (0.042, 0.012), (0.070, 0.040), (0.074, 0.070), (0.066, 0.100)], 24))


def engrenage(R, n, ep, moyeu=0.30):
    a = np.arange(n * 4) * 2 * math.pi / (n * 4)
    r = np.where(np.arange(n * 4) % 4 < 2, R, R * (1 - 2.1 / n))
    anneau = lambda r, y: np.stack([r * np.sin(a), np.full(len(a), y), r * np.cos(a)], 1)
    P, N, dedans, plein = [], [], np.full(len(a), R * 0.72), np.ones(len(a))
    for s in (-1, 1):
        for u, v in ((dedans, r), (plein * 1e-3, plein * R * moyeu)):
            f = nappe(np.stack([anneau(u, s * ep / 2), anneau(v, s * ep / 2)]), np.tile(HAUT * s, (2, len(a), 1)), ferme_v=True)
            P.append(f[0]), N.append(f[1])
    for u, sens in ((r, 1), (dedans, -1), (plein * R * moyeu, 1)):
        G = np.stack([anneau(u, -ep / 2), anneau(u, ep / 2)])
        f = nappe(G, G * [sens, 0, sens], ferme_v=True)
        P.append(f[0]), N.append(f[1])
    for k in range(5):
        b = k * 2 * math.pi / 5
        d = np.array([math.sin(b), 0, math.cos(b)])
        f = poser(boite(R * 0.055, ep * 0.42, R * 0.23), d * R * 0.51, np.cross(HAUT, d), HAUT, d)
        P.append(f[0]), N.append(f[1])
    return np.concatenate(P), np.concatenate(N)


DEVANT = dict(x=(1, 0, 0), y=(0, 0, -1), z=(0, 1, 0))      # ce qui est à plat se dresse, tourné vers la salle


def etabli(la, h, pose):
    nom, y = 'Fosse • atelier', 0.88
    pose(nom, 'Noyer ciré', boite(0.98, 0.030, 0.33), (0, y - 0.03, 0))
    for x in (-0.88, 0.88):
        for z in (-0.25, 0.25):
            pose(nom, 'Bois noirci', boite(0.035, (y - 0.06) / 2, 0.035), (x, (y - 0.06) / 2, z))
    pose(nom, 'Bois noirci', boite(0.90, 0.014, 0.27), (0, 0.20, 0))
    for i, x in enumerate((-0.60, -0.20, 0.20, 0.60)):      # des tiroirs
        pose(nom, 'Noyer ciré', boite(0.19, 0.055, 0.012), (x, y - 0.118, -0.315))
        pose(nom, 'Laiton doré', sphere(0.012, 10), (x, y - 0.118, -0.337))
    pose(nom, 'Bois noirci', boite(0.98, 0.36, 0.012), (0, y + 0.40, 0.33))      # le panneau aux outils
    for i, x in enumerate(np.linspace(-0.85, 0.25, 9)):
        l = 0.10 + 0.05 * ((i * 7) % 4)
        pose(nom, ('Cuir rouge', 'Noyer ciré', 'Tapis or')[i % 3], tube([(x, y + 0.62, 0.29), (x, y + 0.56, 0.29), (x, y + 0.52, 0.29)], [0.011, 0.014, 0.009], 8))
        pose(nom, 'Nickel poli', tube([(x, y + 0.52, 0.29), (x, y + 0.52 - l, 0.29)], 0.0045 + 0.001 * (i % 3), 6))
        if i % 3 == 1:
            pose(nom, 'Gunmetal', boite(0.045, 0.018, 0.016), (x, y + 0.52 - l, 0.285))
    for (x, z, R, n) in ((0.52, 0.42, 0.155, 22), (0.735, 0.555, 0.098, 14), (0.755, 0.33, 0.115, 16)):
        pose(nom, ('Laiton doré', 'Cuivre martelé', 'Laiton antique')[n % 3], engrenage(R, n, 0.018), (x, y + z, 0.30), **DEVANT)
    # sur l'établi : un étau, des rouages, une boîte de vis, une lampe, un carnet
    pose(nom, 'Gunmetal', boite(0.055, 0.035, 0.07), (-0.74, y + 0.035, -0.20)), pose(nom, 'Gunmetal', boite(0.062, 0.040, 0.014), (-0.74, y + 0.10, -0.24)), pose(nom, 'Gunmetal', boite(0.062, 0.040, 0.014), (-0.74, y + 0.10, -0.17))
    pose(nom, 'Nickel poli', tube([(-0.74, y + 0.055, -0.20), (-0.74, y + 0.055, -0.36)], 0.011, 8)), pose(nom, 'Nickel poli', tube([(-0.80, y + 0.055, -0.35), (-0.68, y + 0.055, -0.35)], 0.005, 6))
    for i in range(7):
        R = h.uniform(0.025, 0.06)
        pose(nom, ('Laiton doré', 'Laiton antique', 'Cuivre martelé')[i % 3], engrenage(R, 12 + i, 0.008), (-0.30 + 0.11 * i, y + 0.006 + 0.009 * (i % 2), h.uniform(-0.20, 0.0)))
    pose(nom, 'Tranche des volumes', boite(0.155, 0.0008, 0.110), (0.48, y + 0.0012, -0.175), x=(0.985, 0, 0.17), z=(-0.17, 0, 0.985))      # un plan : la colonne, ses cotes
    plan = lambda f, u, v: pose(nom, 'Ardoise', f, np.array([0.48, y + 0.0024, -0.175]) + np.array([0.985, 0, 0.17]) * u + np.array([-0.17, 0, 0.985]) * v, x=(0.985, 0, 0.17), z=(-0.17, 0, 0.985))
    for r in (0.070, 0.052, 0.020):
        plan(ruban(r, 0.0022, 36), -0.050, 0)
    for u0, v0, u1, v1 in ((-0.135, 0, 0.035, 0), (-0.05, -0.09, -0.05, 0.09), (0.060, -0.07, 0.060, 0.07), (0.10, -0.07, 0.10, 0.07), (0.060, -0.07, 0.10, -0.07), (0.060, 0.07, 0.10, 0.07), (0.060, 0.02, 0.10, 0.02), (0.115, -0.07, 0.115, 0.07)):
        plan(poser(trait(math.hypot(u1 - u0, v1 - v0), 0.0018), x=uni([u1 - u0, 0, v1 - v0]), z=np.cross(uni([u1 - u0, 0, v1 - v0]), HAUT)), (u0 + u1) / 2, (v0 + v1) / 2)
    pose(nom, 'Tapis or', tube([(0.39, y + 0.008, -0.20), (0.53, y + 0.008, -0.115)], 0.004, 6))
    pose(nom, 'Cuivre martelé', tour([(0.040, 0), (0.043, 0.095), (0.040, 0.095), (0.037, 0.02), (0, 0.02)], 22), (0.42, y, 0.19))      # des crayons, des pinceaux
    for i in range(7):
        a, l = i * 2.4, h.uniform(0.13, 0.20)
        pose(nom, ('Tapis or', 'Cuir rouge', 'Bois noirci', 'Tapis bleu')[i % 4], tube([(0.42 + 0.012 * math.sin(a), y + 0.02, 0.19 + 0.012 * math.cos(a)), (0.42 + 0.045 * math.sin(a), y + l, 0.19 + 0.045 * math.cos(a))], 0.0042, 6))
    pose(nom, 'Noyer ciré', boite(0.175, 0.008, 0.030), (0.06, y + 0.008, 0.21)), pose(nom, 'Noyer ciré', boite(0.175, 0.005, 0.030), (0.06, y + 0.080, 0.21))      # des éprouvettes
    for x in (-0.11, 0.23):
        pose(nom, 'Noyer ciré', boite(0.006, 0.040, 0.030), (x, y + 0.045, 0.21))
    for i in range(6):
        x = -0.075 + 0.054 * i
        pose(nom, 'Cristal', tour([(0.0, 0.0), (0.012, 0.006), (0.015, 0.02), (0.015, 0.135), (0.018, 0.138)], 14), (x, y + 0.018, 0.21))
        pose(nom, ('Commande · turquoise', 'Commande · laque rouge', 'Abat-jour', 'Tapis or', 'Commande · turquoise', 'Émail bleu nuit')[i], tour([(0.0, 0.002), (0.011, 0.007), (0.0135, 0.02), (0.0135, 0.05 + 0.012 * (i * 5 % 4)), (0, 0.05 + 0.012 * (i * 5 % 4))], 12), (x, y + 0.018, 0.21))
    S.lampe(lambda a, b, f, *t, **k: pose(nom, b, poser(f, *t, **k)), np.array([0.70, y, 0.05]), np.array([1.0, 0, 0]), np.array([0, 0, 1.0]), 1.2)
    S.livre(lambda a, b, f, p, u, H, w: pose(nom, b, poser(f, p, u, H, w)), np.array([-0.45, y, 0.12]), np.array([0.96, 0, 0.28]), np.array([-0.28, 0, 0.96]), 'Cuir rouge', 0.10, 0.14, 0.018)
    pose(nom, 'Noyer ciré', tour([(0.16, 0.50), (0.165, 0.515), (0.155, 0.535), (0, 0.535)], 24), (-0.30, 0, -0.72))      # un tabouret
    for k in range(3):
        a = k * 2 * math.pi / 3 + 0.4
        pose(nom, 'Bois noirci', tube([(-0.30 + 0.09 * math.sin(a), 0.505, -0.72 + 0.09 * math.cos(a)), (-0.30 + 0.18 * math.sin(a), 0, -0.72 + 0.18 * math.cos(a))], 0.014, 8))


def tableau(la, h, pose):
    """Un tableau noir sur son chevalet : les calculs du voyage."""
    nom = 'Fosse • tableau'
    y, z = uni([0, 1, 0.12]), uni([0, -0.12, 1])
    c = np.array([0, 1.12, 0.0])
    plan = lambda m, f, u, v, w=0.0: pose(nom, m, f, c - np.array([1.0, 0, 0]) * u + y * v - z * w, x=(-1, 0, 0), y=-z, z=y)      # la droite de qui le regarde
    plan('Ardoise', boite(0.62, 0.010, 0.42), 0, 0)
    for v in (-0.435, 0.435):
        plan('Noyer ciré', boite(0.655, 0.018, 0.022), 0, v)
    for u in (-0.638, 0.638):
        plan('Noyer ciré', boite(0.022, 0.018, 0.455), u, 0)
    for u in (-0.50, 0.50):
        pose(nom, 'Noyer ciré', tube([c + [u, 0, 0.03] + y * 0.62, c + [u * 1.15, 0, 0.0] - y * 1.135], 0.018, 8))
    pose(nom, 'Noyer ciré', tube([c + [0, 0, 0.04] + y * 0.55, (0, 0, 0.62)], 0.018, 8))
    for u in (-0.16, 0.16):      # une petite lampe au-dessus, penchée vers la craie
        pose(nom, 'Laiton doré', tube([c + [u, 0, 0.0] + y * 0.45, c + [u, 0.06, -0.03] + y * 0.47, c + [u, 0.07, -0.17] + y * 0.47], 0.006, 7))
    pose(nom, 'Laiton antique', tour([(0.0, -0.27), (0.018, -0.27), (0.018, 0.27), (0, 0.27)], 12), c + [0, 0.085, -0.18] + y * 0.47, x=(0, 0, 1), y=(1, 0, 0), z=(0, 1, 0))
    pose(nom, 'Ruban', boite(0.25, 0.006, 0.012), c + [0, 0.060, -0.18] + y * 0.47)
    cercle = lambda u, v, r, l=0.006, a0=0.0, a1=2 * math.pi: plan('Craie', tour([(r + l / 2, 0), (r - l / 2, 0)], max(10, int(r * 160)), a0, a1), u, v, 0.0115)
    ligne = lambda u0, v0, u1, v1, l=0.005: plan('Craie', poser(trait(math.hypot(u1 - u0, v1 - v0), l), x=uni([u1 - u0, 0, v1 - v0]), z=np.cross(uni([u1 - u0, 0, v1 - v0]), HAUT)), (u0 + u1) / 2, (v0 + v1) / 2, 0.0115)
    cercle(-0.30, 0.04, 0.26, 0.008), cercle(-0.30, 0.04, 0.235, 0.004), cercle(-0.36, 0.10, 0.09), cercle(-0.21, -0.02, 0.065), cercle(-0.34, -0.08, 0.05), cercle(-0.36, 0.10, 0.03)
    ligne(-0.30, 0.10, -0.12, 0.22), ligne(-0.25, -0.07, -0.13, -0.16), ligne(-0.30, -0.10, -0.22, -0.03)
    ligne(0.02, -0.30, 0.55, -0.30), ligne(0.06, -0.34, 0.06, 0.02)      # une courbe, ses axes
    u = np.linspace(0.06, 0.54, 26)
    v = -0.28 + 0.26 * np.exp(-((u - 0.30) / 0.10) ** 2) + 0.02 * np.sin(u * 60)
    for a, b, p, q in zip(u, v, u[1:], v[1:]):
        ligne(a, b, p, q, 0.006)
    for rang in range(4):      # des lignes d'écriture
        x = 0.06
        while x < 0.52:
            l = h.uniform(0.015, 0.05)
            g = h.uniform(-0.014, 0.014)
            ligne(x, 0.33 - 0.075 * rang + g, x + l, 0.33 - 0.075 * rang - g, 0.005)
            if h.random() < 0.4:
                ligne(x + l / 2, 0.355 - 0.075 * rang, x + l / 2, 0.31 - 0.075 * rang, 0.005)
            x += l + h.uniform(0.012, 0.03)


def horloge(la, h, pose):
    """Une horloge de parquet : elle retarde, évidemment."""
    nom = 'Fosse • horloge'
    pose(nom, 'Noyer ciré', boite(0.27, 0.19, 0.17), (0, 0.19, 0)), pose(nom, 'Bois noirci', boite(0.29, 0.02, 0.19), (0, 0.02, 0)), pose(nom, 'Bois noirci', boite(0.285, 0.014, 0.185), (0, 0.385, 0))
    for x in (-0.175, 0.175):
        pose(nom, 'Noyer ciré', boite(0.030, 0.46, 0.14), (x, 0.86, 0))
    pose(nom, 'Bois noirci', boite(0.15, 0.46, 0.01), (0, 0.86, 0.12)), pose(nom, 'Noyer ciré', boite(0.205, 0.024, 0.14), (0, 0.424, 0)), pose(nom, 'Noyer ciré', boite(0.205, 0.024, 0.14), (0, 1.30, 0))
    pose(nom, 'Cristal', S.faces(*(np.array([[x * 0.146, 0.86 + y * 0.42, -0.125]]) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))), np.array([[0, 0, -1.0]])))
    pose('Balancier', 'Laiton doré', tube([(0, 1.27, 0.03), (0, 0.70, 0.03)], 0.005, 6)), pose('Balancier', 'Laiton doré', tour([(0.075, -0.008), (0.075, 0.008), (0, 0.014)], 30), (0, 0.62, 0.03), **DEVANT)
    AXES['Balancier'] = pose.axe((0, 1.27, 0.03))
    AXES['Horloge • heures'] = AXES['Horloge • minutes'] = pose.axe((0, 1.60, -0.18))
    for x in (-0.07, 0.075):
        pose(nom, 'Laiton antique', tour([(0.022, 0), (0.024, 0.01), (0.024, 0.15), (0.018, 0.165), (0, 0.17)], 16), (x, 0.92 + x, 0.07)), pose(nom, 'Laiton antique', tube([(x, 1.08 + x, 0.07), (x, 1.28, 0.07)], 0.002, 5))
    pose(nom, 'Noyer ciré', boite(0.27, 0.27, 0.17), (0, 1.60, 0)), pose(nom, 'Bois noirci', boite(0.29, 0.016, 0.19), (0, 1.335, 0)), pose(nom, 'Bois noirci', boite(0.30, 0.018, 0.20), (0, 1.878, 0))
    pose(nom, 'Laiton doré', tour([(0.215, 0), (0.215, 0.018), (0.195, 0.022), (0.185, 0.010)], 48), (0, 1.60, -0.170), **DEVANT)
    pose(nom, 'Cadran', tour([(0.187, 0.008), (0, 0.008)], 40), (0, 1.60, -0.170), **DEVANT)
    for k in range(12):
        a = k * math.pi / 6
        pose(nom, 'Bakélite', boite(0.004 + 0.003 * (k % 3 == 0), 0.018, 0.0015), (0.158 * math.sin(a), 1.60 + 0.158 * math.cos(a), -0.180), x=(math.cos(a), -math.sin(a), 0), y=(math.sin(a), math.cos(a), 0))
    for a, l, e, nom_a in ((0, 0.085, 0.006, 'Horloge • heures'), (0, 0.135, 0.004, 'Horloge • minutes')):
        pose(nom_a, 'Bakélite', boite(e, l / 2, 0.0015), (l / 2 * math.sin(a), 1.60 + l / 2 * math.cos(a), -0.184), x=(math.cos(a), -math.sin(a), 0), y=(math.sin(a), math.cos(a), 0))
    for x in (-0.24, 0, 0.24):
        pose(nom, 'Laiton doré', tour([(0.022, 0), (0.030, 0.03), (0.014, 0.055), (0.006, 0.09), (0, 0.10)], 14), (x, 1.896, -0.10))


def globe(la, h, pose):
    nom, R = 'Fosse • globe', 0.34
    for k in range(3):
        a = k * 2 * math.pi / 3
        q = np.array([math.sin(a), 0, math.cos(a)])
        pose(nom, 'Noyer ciré', tube([q * 0.30, q * 0.34 + HAUT * 0.25, q * 0.40 + HAUT * 0.52, q * 0.42 + HAUT * 0.74], [0.018, 0.022, 0.018, 0.022], 9))
        pose(nom, 'Noyer ciré', tube([q * 0.32 + HAUT * 0.17, HAUT * 0.17], 0.011, 7))
    pose(nom, 'Noyer ciré', tour([(0.385, 0.735), (0.445, 0.735), (0.450, 0.75), (0.445, 0.765), (0.385, 0.765), (0.385, 0.735)], 56))
    x = uni([1, 0.42, 0])
    v = uni(np.cross([0, 0, 1.0], x))
    pose(nom, 'Laiton doré', tore(R + 0.022, 0.009, 56, 8), (0, 0.78, 0), x=x, y=(0, 0, 1), z=np.cross(x, [0, 0, 1.0]))
    pose(nom, 'Émail bleu nuit', sphere(R, 32), (0, 0.78, 0))
    for lat in (-0.9, -0.45, 0, 0.45, 0.9):      # ses méridiens, ses parallèles, et des étoiles
        pose(nom, 'Laiton doré', tore(R * math.cos(lat) + 0.001, 0.0022, 36, 4), np.array([0, 0.78, 0]) + v * R * math.sin(lat), x=x, y=v, z=np.cross(x, v))
    for k in range(6):
        a = k * math.pi / 6
        u = x * math.cos(a) + np.cross(x, v) * math.sin(a)
        pose(nom, 'Laiton doré', tore(R + 0.001, 0.0022, 40, 4), (0, 0.78, 0), x=u, y=np.cross(v, u), z=v)
    for _ in range(46):
        n = uni(h.normal(size=3))
        t = uni(np.cross(n, [0.3, 0.9, 0.1]))
        pose(nom, 'Laiton doré', tour([(0.0065, 0), (0, 0.0035)], 7), np.array([0, 0.78, 0]) + n * R, x=t, y=n, z=np.cross(t, n))


def tonneaux(la, h, pose):
    nom = 'Fosse • réserve'
    for x, z, k in ((-0.38, 0.05, 1.0), (0.30, 0.10, 0.92), (-0.02, -0.46, 0.80)):
        t = np.linspace(-1, 1, 11)
        profil = [(0.0, 0.0), (0.20, 0.0)] + [((0.205 + 0.055 * (1 - u * u)) * 1.0, 0.36 + 0.36 * u) for u in t] + [(0.185, 0.72), (0.185, 0.70), (0, 0.70)]
        pose(nom, 'Noyer ciré', tour(np.array(profil) * k, 26), (x, 0, z))
        for u in (-0.82, -0.40, 0.40, 0.82):
            r = (0.207 + 0.055 * (1 - u * u)) * k
            pose(nom, 'Laiton antique', tour([(r, -0.018), (r + 0.004, -0.016), (r + 0.004, 0.016), (r, 0.018)], 26), (x, (0.36 + 0.36 * u) * k, z))
    pose(nom, 'Noyer ciré', boite(0.27, 0.20, 0.22), (0.92, 0.20, 0.05)), pose(nom, 'Noyer ciré', boite(0.22, 0.16, 0.19), (0.88, 0.56, 0.08), x=uni([1, 0, 0.25]), z=uni([-0.25, 0, 1]))
    for x in (-0.25, 0.25):
        for y in (0.025, 0.375):
            pose(nom, 'Bois noirci', boite(0.022, 0.026, 0.228), (0.92 + x * 0.98, y, 0.05))
    for k in range(5):      # une corde lovée
        pose(nom, 'Tapis or', tore(0.155 - 0.006 * (k % 2), 0.014, 34, 7), (0.30, 0.66 + 0.024 * k, 0.10))


def ampoules(la, h):
    for k in range(14):      # sous la galerie, des ampoules nues au bout de leur fil
        a = (k + 0.5) * 2 * math.pi / 14 + 0.1
        l, d = 0.42 + 0.22 * ((k * 5) % 3) / 2, np.array([math.sin(a), 0, math.cos(a)])
        p = d * 6.42 + HAUT * (0.90 - l)
        la('Fosse • ampoules', 'Câble', tube([d * 6.42 + HAUT * 0.93, p + HAUT * 0.05], 0.0035, 5))
        la('Fosse • ampoules', 'Laiton antique', tour([(0.012, 0), (0.017, 0.004), (0.017, 0.05), (0.006, 0.062), (0, 0.064)], 14), p)
        la('Fosse • ampoules', 'Ampoule', tour([(0, -0.052), (0.014, -0.049), (0.026, -0.034), (0.027, -0.022), (0.014, -0.004), (0.011, 0.002)], 14), p)


def machinerie(la, h):
    R = float(loin(5.99))
    for k in range(20):      # des colonnes montantes le long du mur du bas, avec leurs brides ; une vanne sur trois
        if k in (0,):
            continue
        a = k * math.pi / 10 + math.pi / 20 - 0.055
        d, e = np.array([math.sin(a), 0, math.cos(a)]), np.array([math.cos(a), 0, -math.sin(a)])
        p, m = d * (R - 0.085), ('Cuivre martelé', 'Gunmetal', 'Laiton antique')[k % 3]
        la('Fosse • tuyaux', m, tube([p + d * 0.09 + HAUT * -1.90, p + HAUT * -1.86, p + HAUT * -1.80, p + HAUT * 0.70, p + HAUT * 0.76, p + d * 0.09 + HAUT * 0.80], 0.022, 7))
        for y in (-1.45, -0.55, 0.35):
            la('Fosse • tuyaux', 'Laiton doré', tour([(0.022, -0.016), (0.035, -0.016), (0.035, 0.016), (0.022, 0.016)], 9), p + HAUT * y)
        if k % 3 == 1:
            q, repere = p + HAUT * -0.95 - d * 0.02, dict(x=e, y=-d, z=HAUT)
            la('Fosse • vannes', 'Laiton antique', tour([(0.030, -0.03), (0.034, 0.02), (0.014, 0.03), (0.012, 0.075), (0, 0.08)], 12), q, **repere)
            la('Fosse • vannes', 'Commande · laque rouge', poser(tore(0.070, 0.009, 20, 6), (0, 0.07, 0)), q, **repere)
            for i in range(4):
                b = i * math.pi / 2 + 0.3 * k
                la('Fosse • vannes', 'Commande · laque rouge', tube([(0, 0.07, 0), (0.070 * math.sin(b), 0.07, 0.070 * math.cos(b))], 0.005, 6), q, **repere)
        if k % 3 == 2:
            q, repere, g = p + HAUT * -0.62 - d * 0.03, dict(x=e, y=-d, z=HAUT), h.uniform(-1.8, 1.8)
            la('Fosse • vannes', 'Laiton doré', tour([(0.070, -0.01), (0.070, 0.022), (0.060, 0.025), (0.060, 0.012)], 26), q, **repere)
            la('Fosse • vannes', 'Cadran', tour([(0.061, 0.012), (0, 0.012)], 26), q, **repere)
            la('Fosse • vannes', 'Commande · laque rouge', boite(0.0016, 0.001, 0.024), q - d * 0.0145 + (e * math.sin(g) + HAUT * math.cos(g)) * 0.018, e * math.cos(g) - HAUT * math.sin(g), -d, e * math.sin(g) + HAUT * math.cos(g))
    # une grande horlogerie contre le mur du fond, face à la porte
    a = math.radians(144)
    d, e = np.array([math.sin(a), 0, math.cos(a)]), np.array([math.cos(a), 0, -math.sin(a)])
    for i, (u, v, r, n, z, m) in enumerate(((0, -0.72, 0.46, 40, 0.0, 'Laiton antique'), (0.62, -0.42, 0.245, 21, 0.0, 'Cuivre martelé'), (-0.55, -0.32, 0.205, 18, 0.0, 'Laiton doré'), (0.10, -0.10, 0.17, 15, 0.055, 'Bronze'), (0.88, -0.86, 0.225, 19, 0.0, 'Laiton doré'), (-0.70, -0.98, 0.27, 24, 0.055, 'Cuivre martelé'))):
        c = d * (R - 0.20 - z) + e * u + HAUT * v
        AXES[f'Rouage {i + 1}'] = (c, d)
        la(f'Rouage {i + 1}', m, engrenage(r, n, 0.030, 0.22), c, e, -d, HAUT)
        la(f'Rouage {i + 1}', 'Nickel poli', tour([(0.030, -0.16), (0.030, 0.035), (0.022, 0.045), (0, 0.047)], 14), c, e, -d, HAUT)
