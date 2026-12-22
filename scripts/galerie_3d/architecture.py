"""Le musée de la visite en 3D : bâtiment, lumières, accrochage. Du Python pur, sans Blender.

Tout part d'ici : cuisson.py (Blender) y lit la scène pour calculer la lumière, exporter.py pour écrire les fichiers
du site. Les deux voient donc exactement la même géométrie.

Repère de three.js : x vers l'est, y vers le haut, z vers le sud ; en mètres. Un seul bâtiment, des murs de 60 cm,
six salles en boucle autour d'un hall, basses et serrées pour que les photos dominent ; chacune a sa matière et son jour :

      ┌──────────── montagne ────────────┐        hall      plâtre lisse, verrière à caissons
      │   lames de chêne, grande baie    │        toulouse  brique, terre cuite, volets bleu pastel
  ┌───┴──────────────┐ hall ┌────────────┴───┐    couvent   chaux, voûte, trois baies profondes
  │     couvent      │      │     garde      │    garde     terre et poutres, un rai de soleil
  └──────┬───────────┤      ├───────────┬────┘    messe     octogone tendu de damas, coupole
         │ toulouse  │      │   messe   │         montagne  jour filtré, paysage au bout du hall
         └───────────┴──────┴───────────┘

Un « pan » est une surface d'un seul tenant (un mur avec ses portes, une voûte…) : une seule pièce dans la carte de
lumière, donc aucun raccord visible.
"""
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OPT = ROOT / 'images' / 'optimized'
ACCROCHAGE = ROOT / 'data' / 'galerie-accrochage.json'
PLINTHE = 0.012      # joint creux au pied des murs (hauteur)
OEIL = 1.6

# ---------- Matières ----------
# albedo : couleur (linéaire) vue par le calcul de lumière et par la page ; motif : texture procédurale de la page ;
# « pose » : dalles, lames ou briques dessinées par la page (hauteur, longueur) ; poli : force des reflets du sol ;
# ton : force des nuances ; varie : écart de ton d'une pièce à l'autre
MATIERES = {
    'platre_lisse': {'albedo': [0.78, 0.76, 0.725], 'motif': 'chaux', 'relief': 0.10, 'ton': 0.3},
    'enduit_rose': {'albedo': [0.60, 0.475, 0.375], 'motif': 'chaux', 'relief': 0.28, 'ton': 0.45},
    'brique': {'albedo': [0.42, 0.185, 0.115], 'motif': 'pierre', 'relief': 0.9, 'ton': 0.9, 'pose': [0.062, 0.42], 'joint': 0.012,
               'mortier': [0.50, 0.40, 0.31], 'varie': 0.55},
    'chaux_couvent': {'albedo': [0.74, 0.705, 0.64], 'motif': 'chaux', 'relief': 0.42, 'ton': 0.55},
    'terre': {'albedo': [0.37, 0.285, 0.205], 'motif': 'chaux', 'relief': 0.42, 'ton': 0.7},
    # au plafond, la lumière rase le relief : presque lisse, sinon l'enduit a l'air froissé
    'terre_plafond': {'albedo': [0.37, 0.285, 0.205], 'motif': 'chaux', 'relief': 0.08, 'ton': 0.5},
    'chaux_voute': {'albedo': [0.74, 0.705, 0.64], 'motif': 'chaux', 'relief': 0.12, 'ton': 0.45},
    'damas': {'albedo': [0.088, 0.027, 0.025], 'motif': 'damas', 'relief': 0.14, 'ton': 1.2},
    'couronne': {'albedo': [0.20, 0.075, 0.062]},
    'bois_blanc': {'albedo': [0.73, 0.70, 0.65], 'motif': 'chaux', 'relief': 0.08, 'ton': 0.22},
    'coupole': {'albedo': [0.62, 0.56, 0.46], 'motif': 'chaux', 'relief': 0.07, 'ton': 0.35},
    'platre': {'albedo': [0.83, 0.82, 0.80]},
    'pierre': {'albedo': [0.335, 0.305, 0.26], 'motif': 'pierre', 'relief': 0.4, 'pose': [0.8, 1.6], 'joint': 0.004, 'poli': 0.7, 'flou': 0.34},
    'pierre_couvent': {'albedo': [0.44, 0.385, 0.30], 'motif': 'pierre', 'relief': 1.1, 'pose': [0.6, 0.9], 'joint': 0.007, 'poli': 0.3, 'flou': 0.6},
    'terre_cuite': {'albedo': [0.29, 0.155, 0.105], 'motif': 'pierre', 'relief': 0.7, 'pose': [0.3, 0.3], 'joint': 0.006, 'varie': 0.4, 'poli': 0.32, 'flou': 0.6},
    'pierre_nue': {'albedo': [0.50, 0.455, 0.385], 'motif': 'pierre', 'relief': 0.2, 'ton': 0.5},
    'chene': {'albedo': [0.43, 0.285, 0.165], 'motif': 'chene', 'relief': 0.6},
    'chene_poutre': {'albedo': [0.35, 0.255, 0.175], 'motif': 'chene', 'relief': 0.4},
    'chene_sol': {'albedo': [0.42, 0.29, 0.175], 'motif': 'chene', 'relief': 0.6, 'pose': [0.2, 2.4], 'joint': 0.002, 'poli': 0.36, 'flou': 0.6},
    'chene_fume': {'albedo': [0.125, 0.088, 0.061], 'motif': 'chene', 'relief': 0.7, 'pose': [0.2, 2.4], 'joint': 0.002, 'poli': 0.3, 'flou': 0.75},
    'chene_noir': {'albedo': [0.085, 0.060, 0.043], 'motif': 'chene', 'relief': 0.7},
    'pastel': {'albedo': [0.20, 0.32, 0.41]},
    'noir': {'albedo': [0.012, 0.012, 0.012], 'metal': 0.3, 'rugosite': 0.5},
}
# rails et projecteurs prennent la couleur de leur plafond : on ne doit voir que les photos
RAILS = {'hall': 'platre', 'toulouse': 'chene_poutre', 'couvent': 'chaux_couvent', 'garde': 'chene_noir', 'messe': 'coupole', 'montagne': 'chene'}

# Cadres : baguette (largeur, épaisseur), couleur, passe-partout (part du petit côté)
CADRES = {
    'hall': {'baguette': 0.022, 'epaisseur': 0.045, 'couleur': [0.010, 0.010, 0.010], 'metal': 0.0, 'marge': 0.13},
    'toulouse': {'baguette': 0.018, 'epaisseur': 0.045, 'couleur': [0.012, 0.012, 0.013], 'metal': 0.0, 'marge': 0.15},
    'couvent': {'baguette': 0.026, 'epaisseur': 0.045, 'couleur': [0.055, 0.034, 0.022], 'metal': 0.0, 'marge': 0.16},
    'garde': {'baguette': 0.026, 'epaisseur': 0.045, 'couleur': [0.035, 0.021, 0.013], 'metal': 0.0, 'marge': 0.14},
    'messe': {'baguette': 0.030, 'epaisseur': 0.045, 'couleur': [0.50, 0.33, 0.13], 'metal': 1.0, 'marge': 0.11},
    'montagne': {'baguette': 0.026, 'epaisseur': 0.05, 'couleur': [0.46, 0.31, 0.18], 'metal': 0.0, 'marge': 0.10},
}
PASSE = [0.88, 0.868, 0.838]      # carton du passe-partout

# ---------- Salles ----------
# entree : où l'on arrive (x, z, cap) ; exposition : comme un œil qui s'habitue, réglée après la cuisson
SALLES = {
    'hall': {'titre': 'Hall', 'clarte': 1.1, 'hauteur': 4.6, 'entree': [0, 6.3, 0.0], 'teinte': '#dedad2', 'fond': '#b3aea5'},
    'toulouse': {'titre': 'Toulouse', 'lien': '../../albums/argentique_toulouse.html', 'hauteur': 3.9,
                 'entree': [-6.2, 3.95, math.radians(90)], 'teinte': '#c98a68', 'fond': '#bd9f88'},
    'couvent': {'titre': 'Couvent', 'lien': '../../albums/Argentique.html', 'hauteur': 4.9,
                'entree': [-6.5, -3.35, math.radians(90)], 'teinte': '#d9cfbb', 'fond': '#b5a893'},
    'garde': {'titre': 'La Garde', 'clarte': 0.86, 'lien': '../../albums/la_garde.html', 'hauteur': 4.5, 'sombre': True,
              'entree': [6.5, -3.35, math.radians(-90)], 'teinte': '#a98a66', 'fond': '#8d7657'},
    'messe': {'titre': 'Messe', 'clarte': 0.8, 'lien': '../../albums/messe.html', 'hauteur': 5.6, 'sombre': True,
              'entree': [6.15, 4.65, math.radians(-90)], 'teinte': '#8a3a34', 'fond': '#43110f'},
    'montagne': {'titre': 'Échappées en montagne', 'lien': '../../albums/montagne.html', 'hauteur': 4.3,
                 'entree': [0, -7.5, 0.0], 'teinte': '#d3b48a', 'fond': '#c3b7aa'},
}
VISITE = ['hall', 'toulouse', 'couvent', 'montagne', 'garde', 'messe']   # l'ordre de la boucle


# ---------- Vecteurs ----------
def add(a, b, k=1.0):
    return (a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k)


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def norm(a):
    k = math.sqrt(dot(a, a)) or 1.0
    return (a[0] / k, a[1] / k, a[2] / k)


HAUT = (0.0, 1.0, 0.0)


def brisee(points):
    """Ligne brisée [(a, y)…] vue comme une fonction : murs et voûtes qui se touchent suivent exactement les mêmes points."""
    def f(a):
        for (a0, y0), (a1, y1) in zip(points, points[1:]):
            if a <= a1:
                return y0 + (y1 - y0) * min(max((a - a0) / (a1 - a0), 0), 1)
        return points[-1][1]
    return f


class Musee:
    def __init__(self, accrochage=None):
        self.pans, self.lumieres, self.obstacles, self.passages, self.textes = [], [], [], [], []
        self.oeuvres, self.cimaises, self.objets, self.lueurs, self.rails, self.dos = [], {}, [], [], [], []
        self.salles = {k: dict(v) for k, v in SALLES.items()}
        self.choix = accrochage or json.loads(ACCROCHAGE.read_text(encoding='utf-8'))
        for bati in (self.hall, self.toulouse, self.couvent, self.garde, self.messe, self.montagne):
            bati()
        self.accrocher()

    # ---------- Pans ----------
    def pan(self, salle, matiere, sommets, faces, lm, uv=None, normales=None, finesse=1.0):
        """Une surface. sommets [(x, y, z)], faces [(i, j, k)…], lm : coordonnées à plat en mètres (carte de lumière),
        uv : coordonnées de la matière en mètres (lm par défaut)."""
        if normales is None:
            n = norm(cross(sub(sommets[faces[0][1]], sommets[faces[0][0]]), sub(sommets[faces[0][2]], sommets[faces[0][0]])))
            normales = [n] * len(sommets)
        self.pans.append({'salle': salle, 'matiere': matiere, 'sommets': sommets, 'faces': faces, 'lm': lm, 'uv': uv or lm,
                          'normales': normales, 'finesse': finesse})
        return self.pans[-1]

    def plan(self, salle, matiere, o, ex, ey, morceaux, uv0=(0.0, 0.0), finesse=1.0):
        """Pan plat : `morceaux` = polygones convexes [(a, b)…] dans le repère (o ; ex, ey), vus du côté ex × ey."""
        sommets, faces, lm = [], [], []
        for poly in morceaux:
            aire = sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1] for i in range(len(poly)))
            if abs(aire) < 1e-7:
                continue
            base = len(sommets)
            for a, b in (poly if aire > 0 else poly[::-1]):
                sommets.append(add(add(o, ex, a), ey, b))
                lm.append((a, b))
            faces += [(base, base + i, base + i + 1) for i in range(1, len(poly) - 1)]
        n = norm(cross(ex, ey))
        return self.pan(salle, matiere, sommets, faces, lm, [(a + uv0[0], b + uv0[1]) for a, b in lm], [n] * len(sommets), finesse)

    def mur(self, salle, matiere, p0, p1, haut, trous=(), profil=None, coupes=(), nom=None, finesse=1.0):
        """Mur de p0 à p1 (x, z), de gauche à droite pour qui le regarde. trous : (a0, a1, b0, b1) ; ou, pour des baies
        cintrées, (a0, a1, fonction a → (b0, b1)). profil : hauteur du mur en a (sous une voûte)."""
        ex = norm((p1[0] - p0[0], 0.0, p1[1] - p0[1]))
        long = math.dist(p0, p1)
        o = (p0[0], 0.0, p0[1])
        formes = [(t[0], t[1], t[2]) if callable(t[2]) else (t[0], t[1], (lambda a, b=t[2], c=t[3]: (b, c))) for t in trous]
        cuts = {0.0, long, *coupes}
        for a0, a1, _ in formes:
            cuts |= {a0, a1}
        cuts = sorted(c for c in cuts if -1e-9 <= c <= long + 1e-9)
        top = profil or (lambda a: haut)
        morceaux = []
        for a0, a1 in zip(cuts, cuts[1:]):
            if a1 - a0 < 1e-6:
                continue
            m = (a0 + a1) / 2
            vides = sorted((f for f in formes if f[0] < m < f[1]), key=lambda f: f[2](m)[0])
            bas0 = bas1 = PLINTHE
            for f in vides:
                (l0, h0), (l1, h1) = f[2](a0), f[2](a1)
                if min(l0, l1) > PLINTHE:
                    morceaux.append([(a0, bas0), (a1, bas1), (a1, l1), (a0, l0)])
                bas0, bas1 = h0, h1
            morceaux.append([(a0, bas0), (a1, bas1), (a1, top(a1)), (a0, top(a0))])
        pan = self.plan(salle, matiere, o, ex, HAUT, morceaux, uv0=(p0[0] * 0.37 + p0[1] * 0.61, 0), finesse=finesse)
        n = cross(ex, HAUT)
        # sous le sol, le mur continue : le reflet d'un sol poli ne voit pas la salle d'à côté par-dessous
        for poly in [m for m in morceaux if m[0][1] == PLINTHE and m[1][1] == PLINTHE]:
            a0, a1, base = poly[0][0], poly[1][0], len(pan['sommets'])
            for a, y in ((a0, -1.2), (a1, -1.2), (a1, 0), (a0, 0)):
                pan['sommets'].append(add(add(o, ex, a), HAUT, y))
                pan['lm'].append((a, PLINTHE))
                pan['uv'].append((a, PLINTHE))
                pan['normales'].append(n)
            pan['faces'] += [(base, base + 1, base + 2), (base, base + 2, base + 3)]
        # derrière, une doublure plus large que le mur (pour le calcul seulement) : aucun jour ne filtre dans les angles
        etire = lambda a: a - 0.25 if a < 1e-6 else a + 0.25 if a > long - 1e-6 else a
        for poly in morceaux:
            self.dos.append([add(add(add(o, ex, etire(a)), HAUT, y - (0.3 if y == PLINTHE else 0)), n, -0.02) for a, y in poly])
        # joint creux au pied du mur : une ombre fine entre le mur et le sol
        sols, a = [f for f in formes if f[2]((f[0] + f[1]) / 2)[0] < 0.01], 0.0
        for f in sorted(sols) + [(long, long, None)]:
            if f[0] > a + 0.01:
                b0, b1 = a - (0.03 if a < 1e-6 else 0), f[0] + (0.03 if f[0] > long - 1e-6 else 0)      # sans fente dans les angles
                q = add(add(o, ex, b0), n, -0.02)
                self.objets.append({'salle': salle, 'matiere': 'noir', 'fond': matiere, 'quad': [add(q, HAUT, -0.15), add(add(q, ex, b1 - b0), HAUT, -0.15), add(add(q, ex, b1 - b0), HAUT, PLINTHE + 0.03), add(q, HAUT, PLINTHE + 0.03)]})
            a = f[1]
        if nom:
            self.cimaises[(salle, nom)] = (o, ex, n, 0.0, long)
        return o, ex, n

    def cimaise(self, salle, nom, mur, a0, a1):
        """Portion d'un mur où l'on accroche des photos."""
        o, ex, n = mur
        self.cimaises[(salle, nom)] = (o, ex, n, a0, a1)

    def sol(self, salle, matiere, x0, x1, z0, z1, y=0.0, finesse=1.0):
        self.plan(salle, matiere, (x0, y, z1), (1, 0, 0), (0, 0, -1), [[(0, 0), (x1 - x0, 0), (x1 - x0, z1 - z0), (0, z1 - z0)]],
                  uv0=(x0, -z1), finesse=finesse)

    def plafond(self, salle, matiere, x0, x1, z0, z1, y, trous=(), finesse=0.6):
        """Plafond percé de rectangles (x0, x1, z0, z1)."""
        xs = sorted({x0, x1, *(v for t in trous for v in t[:2])})
        zs = sorted({z0, z1, *(v for t in trous for v in t[2:])})
        morceaux = []
        for a0, a1 in zip(xs, xs[1:]):
            for b0, b1 in zip(zs, zs[1:]):
                mx, mz = (a0 + a1) / 2, (b0 + b1) / 2
                if not any(t[0] < mx < t[1] and t[2] < mz < t[3] for t in trous):
                    morceaux.append([(a0 - x0, b0 - z0), (a1 - x0, b0 - z0), (a1 - x0, b1 - z0), (a0 - x0, b1 - z0)])
        self.plan(salle, matiere, (x0, y, z0), (1, 0, 0), (0, 0, 1), morceaux, finesse=finesse)

    def pave(self, salle, matiere, lo, hi, sans='', finesse=1.0, fil='x'):
        """Pavé ; sans : faces omises, parmi « x X y Y z Z » (minuscule : le côté bas de l'axe). fil : sens du bois."""
        (x0, y0, z0), (x1, y1, z1) = lo, hi
        dx, dy, dz = x1 - x0, y1 - y0, z1 - z0
        cotes = {'X': ((x1, y0, z1), (0, 0, -1), HAUT, dz, dy), 'x': ((x0, y0, z0), (0, 0, 1), HAUT, dz, dy),
                 'Z': ((x0, y0, z1), (1, 0, 0), HAUT, dx, dy), 'z': ((x1, y0, z0), (-1, 0, 0), HAUT, dx, dy),
                 'Y': ((x0, y1, z1), (1, 0, 0), (0, 0, -1), dx, dz), 'y': ((x0, y0, z0), (1, 0, 0), (0, 0, 1), dx, dz)}
        for k, (o, ex, ey, a, b) in cotes.items():
            if k in sans or a < 1e-6 or b < 1e-6:
                continue
            p = self.plan(salle, matiere, o, ex, ey, [[(0, 0), (a, 0), (a, b), (0, b)]], uv0=(o[0] * 1.7 + o[2], o[1] + o[2] * 0.83), finesse=finesse)
            if k in 'Yy' and fil == 'z':
                p['uv'] = [(v, u) for u, v in p['uv']]

    def porte(self, a, b, axe, centre, large, haut, plans, habit='pierre_nue'):
        """Passage entre deux salles, percé dans l'épaisseur du mur : plans = (premier, second) plan de mur.
        Un encadrement et un seuil d'une seule pièce ; la page y fait aussi passer le visiteur."""
        p, q = plans
        c0, c1 = centre - large / 2, centre + large / 2
        P = (lambda w, y, c: (w, y, c)) if axe == 'x' else (lambda w, y, c: (c, y, w))
        d = q - p
        vers = (1, 0, 0) if axe == 'x' else (0, 0, 1)
        long = (0, 0, 1) if axe == 'x' else (1, 0, 0)
        moins = lambda v: (-v[0], -v[1], -v[2])
        rect = lambda u, v: [[(0, 0), (u, 0), (u, v), (0, v)]]

        def face(o, ex, ey, u, v, vue, mat):
            if dot(cross(ex, ey), vue) < 0:
                o, ex = add(o, ex, u), moins(ex)
            self.plan(a, mat, o, ex, ey, rect(u, v), uv0=(o[0], -o[2]) if ey != HAUT else (0, 0), finesse=0.8)
        bord = 0.008      # l'habillage dépasse d'autant du mur
        face(P(p - bord, 0, c0), vers, HAUT, d + 2 * bord, haut, long, habit)
        face(P(p - bord, 0, c1), vers, HAUT, d + 2 * bord, haut, moins(long), habit)
        face(P(p - bord, haut, c0), vers, long, d + 2 * bord, large, (0, -1, 0), habit)
        face(P(p, 0, c0), vers, long, d, large, HAUT, habit)
        # le chant de l'habillage, visible de face autour de l'ouverture
        e = 0.085
        for w, vue in ((p - bord, moins(vers)), (q + bord, vers)):
            salle = a if w < (p + q) / 2 else b
            for o, u, v in ((P(w, 0, c0 - e), e, haut + e), (P(w, 0, c1), e, haut + e), (P(w, haut, c0), large, e)):
                ex = long
                if dot(cross(ex, HAUT), vue) < 0:
                    o, ex = add(o, ex, u), moins(ex)
                self.plan(salle, habit, o, ex, HAUT, rect(u, v), finesse=1.2)
        pad = 0.7
        r = [p - pad, q + pad, c0, c1] if axe == 'x' else [c0, c1, p - pad, q + pad]
        points = [P(p - 1.0, 0, centre), P(q + 1.0, 0, centre)]
        self.passages.append({'salles': [a, b], 'rect': [round(v, 3) for v in r], 'points': [[round(v[0], 3), round(v[2], 3)] for v in points]})

    # ---------- Lumières ----------
    def aire(self, nom, centre, vers, haut, large, hauteur, puissance, couleur=(1, 1, 1), ouverture=180):
        """Panneau lumineux (ciel derrière une vitre) : centre, direction éclairée, taille (large × hauteur), watts."""
        self.lumieres.append({'type': 'aire', 'nom': nom, 'centre': centre, 'vers': norm(vers), 'haut': haut, 'taille': [large, hauteur],
                              'puissance': puissance, 'couleur': couleur, 'ouverture': ouverture})

    def lueur(self, salle, points, bas, haut=None):
        """Vitre ou verrière vue par le visiteur : polygone convexe et sa luminance (dégradé de bas en haut)."""
        self.lueurs.append({'salle': salle, 'points': points, 'bas': bas, 'haut': haut or bas})

    def banc(self, salle, cx, cz, long, axe='x', matiere='chene', large=0.40, haut=0.44):
        """Banc : trois planches de bois, une assise et deux pieds en retrait."""
        hx, hz = (long / 2, large / 2) if axe == 'x' else (large / 2, long / 2)
        self.pave(salle, matiere, (cx - hx, haut - 0.06, cz - hz), (cx + hx, haut, cz + hz), finesse=1.6, fil=axe)
        for s in (-1, 1):
            c = s * (long / 2 - 0.28)
            px, pz, dx, dz = (cx + c, cz, 0.025, large / 2 - 0.05) if axe == 'x' else (cx, cz + c, large / 2 - 0.05, 0.025)
            self.pave(salle, matiere, (px - dx, 0, pz - dz), (px + dx, haut - 0.06, pz + dz), sans='yY', finesse=1.6)
        self.obstacles.append([round(v, 3) for v in (cx - hx, cx + hx, cz - hz, cz + hz)])

    def rail(self, salle, p0, p1, y, plafond=None):
        """Rail d'éclairage fin, de la couleur du plafond, suspendu à des câbles s'il est loin."""
        self.rails.append((salle, p0, p1))
        self.objets.append({'salle': salle, 'matiere': RAILS[salle], 'rail': [p0[0], y, p0[1], p1[0], y, p1[1]], 'plafond': plafond})

    def titre(self, salle, texte, mur, a, y, corps, cible=None, encre=(0.03, 0.028, 0.026), aligne='centre', style='titre'):
        o, ex, n = mur
        c = add(add(add(o, ex, a), HAUT, y), n, 0.004)
        self.textes.append({'salle': salle, 'texte': texte, 'centre': c, 'normale': n, 'corps': corps, 'cible': cible, 'encre': encre, 'aligne': aligne, 'style': style})

    def contour(self, salle, points):
        self.salles[salle]['contour'] = [[round(x, 4), round(z, 4)] for x, z in points]

    # ---------- Hall : verrière à caissons ----------
    def hall(self):
        s, x0, x1, z0, z1, h, m = 'hall', -4.6, 4.6, -6.4, 7.6, 4.6, 'platre_lisse'
        self.contour(s, [(x0, z0), (x1, z0), (x1, z1), (x0, z1)])
        self.sol(s, 'pierre', x0, x1, z0, z1)
        ouest = self.mur(s, m, (x0, z1), (x0, z0), h, [(1.85, 4.05, 0, 2.6), (9.95, 11.95, 0, 2.6)])
        est = self.mur(s, m, (x1, z0), (x1, z1), h, [(2.05, 4.05, 0, 2.6), (9.95, 12.15, 0, 2.6)])
        nord = self.mur(s, m, (x0, z0), (x1, z0), h, [(3.1, 6.1, 0, 3.1)])
        self.mur(s, m, (x1, z1), (x0, z1), h, nom='sud')
        self.cimaise(s, 'ouest', ouest, 4.2, 9.8)
        self.cimaise(s, 'est', est, 4.2, 9.8)
        self.cimaise(s, 'nord_gauche', nord, 0, 3.0)
        self.cimaise(s, 'nord_droite', nord, 6.2, 9.2)
        # verrière : 3 × 5 caissons profonds
        vx, vz, nx, nz, e, prof = (-3.0, 3.0), (-5.0, 6.2), 3, 5, 0.26, 0.8
        px, pz = (vx[1] - vx[0]) / nx, (vz[1] - vz[0]) / nz
        trous = [(vx[0] + i * px + e / 2, vx[0] + (i + 1) * px - e / 2, vz[0] + j * pz + e / 2, vz[0] + (j + 1) * pz - e / 2)
                 for i in range(nx) for j in range(nz)]
        self.plafond(s, 'platre', x0, x1, z0, z1, h, trous, finesse=0.7)
        for a0, a1, b0, b1 in trous:
            for p0, p1 in (((a0, b0), (a1, b0)), ((a1, b0), (a1, b1)), ((a1, b1), (a0, b1)), ((a0, b1), (a0, b0))):
                ex = norm((p1[0] - p0[0], 0, p1[1] - p0[1]))
                self.plan(s, 'platre', (p0[0], h, p0[1]), ex, HAUT, [[(0, 0), (math.dist(p0, p1), 0), (math.dist(p0, p1), prof), (0, prof)]], finesse=0.5)
            y = h + prof
            self.lueur(s, [(a0, y, b0), (a1, y, b0), (a1, y, b1), (a0, y, b1)], [3.9, 4.15, 4.45])
        self.aire('verriere', (0, h + prof + 0.02, 0.6), (0, -1, 0), (0, 0, 1), 6, 11.2, 1350, (0.97, 0.985, 1.0))
        for p0, p1 in (((-2.92, -2.6), (-2.92, 3.8)), ((2.92, -2.6), (2.92, 3.8)), ((-4.1, -4.9), (-2.0, -4.9)), ((2.0, -4.9), (4.1, -4.9)), ((-2.9, 6.12), (2.9, 6.12))):
            self.rail(s, p0, p1, h - 0.06)
        for x in (-1.75, 1.75):
            self.banc(s, x, 0.6, 2.2, 'z')
        self.titre(s, 'Toulouse', ouest, 2.95, 2.88, 0.17, 'toulouse')
        self.titre(s, 'Couvent', ouest, 10.95, 2.88, 0.17, 'couvent')
        self.titre(s, 'La Garde', est, 3.05, 2.88, 0.17, 'garde')
        self.titre(s, 'Messe', est, 11.05, 2.88, 0.17, 'messe')
        self.titre(s, 'Échappées en montagne', nord, 4.6, 3.38, 0.17, 'montagne')
        self.titre(s, 'Thomas Soleil', nord, 4.6, 4.02, 0.36)

    # ---------- Toulouse : brique, terre cuite, volets bleu pastel ----------
    def toulouse(self):
        s, x0, x1, z0, z1, h, m = 'toulouse', -13.6, -5.2, 0.3, 7.6, 3.9, 'enduit_rose'
        self.contour(s, [(x0, z0), (x1, z0), (x1, z1), (x0, z1)])
        self.sol(s, 'terre_cuite', x0, x1, z0, z1)
        self.plafond(s, 'platre', x0, x1, z0, z1, h)
        for i in range(8):      # plafond à la française
            x = x0 + 0.5 + i * (x1 - x0 - 1.0) / 7
            self.pave(s, 'chene_poutre', (x - 0.09, h - 0.22, z0), (x + 0.09, h, z1), sans='YzZ', finesse=0.8, fil='z')
        nord = self.mur(s, m, (x0, z0), (x1, z0), h, [(5.8, 7.6, 0, 2.5)])
        est = self.mur(s, m, (x1, z0), (x1, z1), h, [(3.25, 5.45, 0, 2.6)])
        self.mur(s, m, (x1, z1), (x0, z1), h, nom='sud')
        self.cimaise(s, 'nord', nord, 0.2, 5.6)
        # le mur de brique : la grande photo entre deux fenêtres aux volets mi-clos
        bas, haut, prof, vol = 0.55, 2.95, 0.42, 0.26
        baies = [(0.6, 1.55, bas, haut), (5.75, 6.7, bas, haut)]
        ouest = self.mur(s, 'brique', (x0, z1), (x0, z0), h, baies)
        self.cimaise(s, 'ouest', ouest, 1.6, 5.7)
        for b0, b1, _, _ in baies:
            za, zb, g, H = z1 - b0, z1 - b1, x0 - prof, haut - bas
            self.plan(s, 'brique', (x0, bas, za), (-1, 0, 0), HAUT, [[(0, 0), (prof, 0), (prof, H), (0, H)]])
            self.plan(s, 'brique', (g, bas, zb), (1, 0, 0), HAUT, [[(0, 0), (prof, 0), (prof, H), (0, H)]])
            self.plan(s, 'pierre_nue', (g, haut, zb), (1, 0, 0), (0, 0, 1), [[(0, 0), (prof, 0), (prof, za - zb), (0, za - zb)]])
            self.plan(s, 'pierre_nue', (g, bas, za), (1, 0, 0), (0, 0, -1), [[(0, 0), (prof, 0), (prof, za - zb), (0, za - zb)]])
            self.lueur(s, [(g, bas, za), (g, bas, zb), (g, haut, zb), (g, haut, za)], [2.3, 2.0, 1.6], [3.4, 3.1, 2.7])
            v, milieu = x0 - vol, (za + zb) / 2
            for c0, c1 in ((zb, milieu - 0.004), (milieu + 0.004, za)):      # deux battants : cadre et lames inclinées
                for q0, q1, y0, y1 in ((c0, c0 + 0.055, bas, haut), (c1 - 0.055, c1, bas, haut), (c0, c1, bas, bas + 0.09), (c0, c1, haut - 0.08, haut), (c0, c1, 1.70, 1.77)):
                    self.objets.append({'salle': s, 'matiere': 'pastel', 'boite': [v - 0.02, y0, q0, v + 0.02, y1, q1]})
                for k in range(33):
                    y = bas + 0.085 + k * (H - 0.17) / 33
                    # chaque lame : sa face, et dessous l'ombre de la lame voisine
                    for t0, t1, eclat in ((0.24, 1, 0.75), (0, 0.24, 0.22)):
                        a, b = (v - 0.018 + 0.036 * t1, y + 0.071 * t1), (v - 0.018 + 0.036 * t0, y + 0.071 * t0)
                        self.objets.append({'salle': s, 'matiere': 'pastel', 'eclat': eclat, 'quad': [(*a, c0 + 0.055), (*a, c1 - 0.055), (*b, c1 - 0.055), (*b, c0 + 0.055)]})
            self.aire('volets', (x0 - 0.10, (bas + haut) / 2, milieu), (1, -0.25, 0), HAUT, za - zb - 0.1, H - 0.2, 34, (1.0, 0.90, 0.74))
        self.aire('plafonnier', ((x0 + x1) / 2, h - 0.26, (z0 + z1) / 2), (0, -1, 0), (0, 0, 1), 6.4, 5.4, 235, (1.0, 0.93, 0.83))
        self.porte('toulouse', 'hall', 'x', 4.65, 2.2, 2.6, (x1, -4.6))
        self.banc(s, -9.7, 3.95, 1.8, 'z', 'chene_noir')
        for z in (z1 - 1.5, z0 + 1.5):
            self.rail(s, (x0 + 1.0, z), (x1 - 0.8, z), h - 0.25)
        self.rail(s, (x0 + 1.6, 2.4), (x0 + 1.6, 5.5), h - 0.25)
        self.titre(s, 'Couvent', nord, 6.7, 2.78, 0.16, 'couvent')
        self.titre(s, 'Hall', est, 4.35, 2.88, 0.16, 'hall')

    # ---------- Couvent : voûte et trois baies ----------
    def couvent(self):
        s, x0, x1, z0, z1, m = 'couvent', -18.2, -5.2, -6.4, -0.3, 'chaux_couvent'
        self.contour(s, [(x0, z0), (x1, z0), (x1, z1), (x0, z1)])
        naissance, fleche = 3.0, 1.9
        demi, zc = (z1 - z0) / 2, (z0 + z1) / 2
        r = (demi ** 2 + fleche ** 2) / (2 * fleche)
        yc = naissance + fleche - r
        nv, t1 = 48, math.asin(demi / r)
        arc_voute = [(zc + r * math.sin(t), yc + r * math.cos(t)) for t in (-t1 + 2 * t1 * i / nv for i in range(nv + 1))]
        voute = brisee(arc_voute)
        self.sol(s, 'pierre_couvent', x0, x1, z0, z1)
        nord = self.mur(s, m, (x0, z0), (x1, z0), naissance, [(7.75, 9.55, 0, 2.5)])
        sud = self.mur(s, m, (x1, z1), (x0, z1), naissance, [(0.8, 2.6, 0, 2.5)])
        self.cimaise(s, 'nord', nord, 0.2, 7.55)
        self.cimaise(s, 'nord_droite', nord, 9.75, 12.85)
        self.cimaise(s, 'sud', sud, 2.8, 12.6)
        for z, d in ((z0, 0.05), (z1, -0.05)):      # un bandeau de pierre à la naissance de la voûte
            self.pave(s, 'pierre_nue', (x0, naissance - 0.05, min(z, z + d)), (x1, naissance + 0.03, max(z, z + d)), sans='xX' + ('z' if d > 0 else 'Z'), finesse=1.2)
        coupes = [z - z0 for z, _ in arc_voute]
        est = self.mur(s, m, (x1, z0), (x1, z1), 0, [(2.05, 4.05, 0, 2.6)], profil=lambda a: voute(z0 + a), coupes=coupes)
        self.cimaise(s, 'est_gauche', est, 0, 2.0)
        self.cimaise(s, 'est_droite', est, 4.1, 6.1)
        # baies cintrées, larges côté salle, étroites dehors (mur de 1,1 m) : la lumière glisse sur l'ébrasement
        prof, baies, formes, pts_coupe = 1.1, [(demi - 1.25, 0.36, 3.12, 3.72), (demi, 0.46, 3.2, 4.0), (demi + 1.25, 0.36, 3.12, 3.72)], [], {z1 - z for z, _ in arc_voute}
        for c, w, bas, cintre in baies:
            haut_baie = brisee([(c + w * math.sin(math.pi * i / 24), cintre + w * math.cos(math.pi * i / 24)) for i in range(-12, 13)])
            arc = lambda a, f=haut_baie, bas=bas: (bas, f(a))
            formes.append((c - w, c + w, arc))
            pts_coupe |= {c + w * math.sin(math.pi / 2 * i / 12) for i in range(-12, 13)}
        fond = self.mur(s, m, (x0, z1), (x0, z0), 0, formes, profil=lambda a: voute(z1 - a), coupes=pts_coupe)
        self.cimaise(s, 'fond', fond, 0, 6.1)
        for c, w, bas, cintre in baies:
            def tour(w, bas, cintre):   # contour de la baie, dans le sens des aiguilles d'une montre vu de la salle
                pts = [(c - w + 2 * w * i / 4, bas) for i in range(4, 0, -1)] + [(c - w, bas)] + [(c - w, cintre)]
                pts += [(c + w * math.sin(-math.pi / 2 + math.pi * i / 24), cintre + w * math.cos(-math.pi / 2 + math.pi * i / 24)) for i in range(1, 25)]
                return pts + [(c + w, bas)]
            dedans, dehors = tour(w, bas, cintre), tour(w * 0.66, bas + 0.26, cintre + 0.02)
            P = lambda q, d: (x0 - d, q[1], z1 - q[0])
            sommets, lm, faces, normales, abscisse = [], [], [], [], 0.0
            for i, (p, q) in enumerate(zip(dedans, dehors)):
                if i:
                    abscisse += math.dist(p, dedans[i - 1])
                sommets += [P(p, 0), P(q, prof)]
                lm += [(abscisse, 0), (abscisse, prof)]
            for i in range(len(dedans) - 1):
                k = 2 * i
                centre = (x0 - prof / 2, (bas + cintre) / 2 + 0.25, z1 - c)
                n = cross(sub(sommets[k + 2], sommets[k]), sub(sommets[k + 1], sommets[k]))
                if dot(n, sub(centre, sommets[k])) > 0:
                    faces += [(k, k + 2, k + 1), (k + 1, k + 2, k + 3)]
                else:
                    faces += [(k, k + 1, k + 2), (k + 1, k + 3, k + 2)]
            self.lisser(sommets, faces, normales, angle=50)
            self.pan(s, m, sommets, faces, lm, normales=normales, finesse=1.0)
            vitre = [P(q, prof) for q in dehors[:-1]]
            self.lueur(s, vitre[::-1], [0.7, 0.76, 0.84], [1.45, 1.58, 1.72])
            vx, r2, b2, h2 = x0 - prof + 0.02, w * 0.66, bas + 0.26, cintre + 0.02     # fers de la vitre
            self.objets.append({'salle': s, 'matiere': 'noir', 'boite': [vx, b2, z1 - c - 0.009, vx + 0.025, h2 + r2, z1 - c + 0.009]})
            for y in [b2 + (h2 - b2) * k / 3 for k in (1, 2, 3)]:
                self.objets.append({'salle': s, 'matiere': 'noir', 'boite': [vx, y - 0.009, z1 - c - r2, vx + 0.025, y + 0.009, z1 - c + r2]})
            ch = cintre - bas + 0.1
            self.aire('baie', (x0 - prof + 0.03, (bas + 0.55 + cintre + 0.25) / 2, z1 - c), (1, -0.12, 0), HAUT, w * 1.1, ch, 30 * w * ch / 0.5, (0.97, 0.985, 1.0), 100)
            # le soleil voilé derrière la vitre : une tache pâle au milieu de la nef
            self.lumieres.append({'type': 'spot', 'nom': 'jour', 'centre': (x0 - 7.5, 9.6, z1 - c + 0.6), 'cible': (x0 - prof, bas + 1.0, z1 - c), 'demi_angle': 0.14,
                                  'flou': 0.4, 'puissance': 7500, 'couleur': (1.0, 0.95, 0.86), 'rayon': 0.35, 'ambiance': True})
        # la voûte
        sommets, lm, normales, faces = [], [], [], []
        for i in range(nv + 1):
            t = -t1 + 2 * t1 * i / nv
            y, z = yc + r * math.cos(t), zc + r * math.sin(t)
            for x in (x0, x1):
                sommets.append((x, y, z))
                lm.append((x - x0, r * (t + t1)))
                normales.append((0, -math.cos(t), -math.sin(t)))
        for i in range(nv):
            k = 2 * i
            faces += [(k, k + 1, k + 2), (k + 1, k + 3, k + 2)]
        self.pan(s, 'chaux_voute', sommets, faces, lm, normales=normales, finesse=1.0)
        self.aire('plafonnier', ((x0 + x1) / 2, 4.3, zc), (0, -1, 0), (0, 0, 1), 9, 1.6, 90, (1.0, 0.95, 0.87))
        self.porte('couvent', 'hall', 'x', -3.35, 2.0, 2.6, (x1, -4.6))
        self.porte('couvent', 'toulouse', 'z', -6.9, 1.8, 2.5, (-0.3, 0.3))
        self.banc(s, -12.2, zc, 2.2, 'x', 'chene_noir')
        for z in (z0 + 1.15, z1 - 1.15):
            self.rail(s, (x0 + 1.4, z), (x1 - 1.0, z), 3.55, voute(z))
        self.titre(s, 'Hall', est, 3.05, 2.88, 0.16, 'hall')
        self.titre(s, 'Échappées en montagne', nord, 8.65, 2.76, 0.13, 'montagne')
        self.titre(s, 'Toulouse', sud, 1.7, 2.76, 0.16, 'toulouse')

    @staticmethod
    def lisser(sommets, faces, normales, angle=40):
        """Normales douces sur une surface courbe, nettes aux arêtes : ici, moyenne des faces voisines proches."""
        plates = [norm(cross(sub(sommets[b], sommets[a]), sub(sommets[c], sommets[a]))) for a, b, c in faces]
        limite = math.cos(math.radians(angle))
        for i in range(len(sommets)):
            autour = [plates[k] for k, f in enumerate(faces) if i in f]
            total = (0.0, 0.0, 0.0)
            for n in autour:
                if dot(n, autour[0]) > limite:
                    total = add(total, n)
            normales.append(norm(total))

    # ---------- La Garde : un rai de soleil ----------
    def garde(self):
        s, x0, x1, z0, z1, h, m = 'garde', 5.2, 18.2, -6.4, -0.3, 4.5, 'terre'
        self.contour(s, [(x0, z0), (x1, z0), (x1, z1), (x0, z1)])
        self.sol(s, 'chene_fume', x0, x1, z0, z1)
        self.plafond(s, 'terre_plafond', x0, x1, z0, z1, h)
        ouest = self.mur(s, m, (x0, z1), (x0, z0), h, [(2.05, 4.05, 0, 2.6)])
        nord = self.mur(s, m, (x0, z0), (x1, z0), h, [(3.45, 5.25, 0, 2.5)])
        self.mur(s, m, (x1, z0), (x1, z1), h, nom='est')
        f0, f1, bas, haut, prof = 12.9, 14.1, 2.75, 4.1, 0.35          # la fenêtre haute (x, y)
        sud = self.mur(s, m, (x1, z1), (x0, z1), h, [(7.75, 9.55, 0, 2.5), (x1 - f1, x1 - f0, bas, haut)])
        self.cimaise(s, 'nord_gauche', nord, 0.2, 3.3)
        self.cimaise(s, 'nord', nord, 5.4, 12.8)
        self.cimaise(s, 'sud_gauche', sud, 0.2, 7.6)
        self.cimaise(s, 'sud_droite', sud, 9.7, 12.8)
        self.cimaise(s, 'ouest_droite', ouest, 4.1, 6.1)
        for o, ex in (((f1, bas, z1), (0, 0, 1)), ((f0, bas, z1 + prof), (0, 0, -1))):
            self.plan(s, m, o, ex, HAUT, [[(0, 0), (prof, 0), (prof, haut - bas), (0, haut - bas)]])
        self.plan(s, m, (f0, haut, z1), (1, 0, 0), (0, 0, 1), [[(0, 0), (f1 - f0, 0), (f1 - f0, prof), (0, prof)]])
        self.plan(s, 'pierre_nue', (f0, bas, z1 + prof), (1, 0, 0), (0, 0, -1), [[(0, 0), (f1 - f0, 0), (f1 - f0, prof), (0, prof)]])
        g = z1 + prof
        self.lueur(s, [(f1, bas, g), (f0, bas, g), (f0, haut, g), (f1, haut, g)], [1.3, 1.25, 1.1], [2.3, 2.2, 2.0])
        self.aire('fenetre', ((f0 + f1) / 2, (bas + haut) / 2, g - 0.02), (0, -0.2, -1), HAUT, f1 - f0, haut - bas, 26, (0.90, 0.94, 1.0))
        # le soleil descend de droite à gauche, comme dans la chapelle de ses photos, et se pose au sol sans toucher un tirage
        el, az = math.radians(46), math.radians(28)
        vers = (math.cos(el) * math.sin(az), math.sin(el), math.cos(el) * math.cos(az))
        self.soleil = {'vers': vers, 'force': 11, 'couleur': (1.0, 0.88, 0.70), 'salle': s,
                       'fenetre': {'x': [f0, f1], 'y': [bas, haut], 'z': [z1, g]}}
        self.aire('plafonnier', ((x0 + x1) / 2, h - 0.34, (z0 + z1) / 2), (0, -1, 0), (0, 0, 1), 11, 4.2, 200, (1.0, 0.90, 0.76))
        for i in range(7):   # poutres sombres
            x = x0 + 1.0 + i * (x1 - x0 - 2.0) / 6
            self.pave(s, 'chene_noir', (x - 0.11, h - 0.3, z0), (x + 0.11, h, z1), sans='YzZ', finesse=0.7, fil='z')
        self.porte('hall', 'garde', 'x', -3.35, 2.0, 2.6, (4.6, x0))
        self.banc(s, 10.4, -3.35, 1.8, 'z', 'chene_noir')
        for z in (z0 + 1.5, z1 - 1.5):
            self.rail(s, (x0 + 0.9, z), (x1 - 0.9, z), h - 0.32)
        self.rail(s, (x1 - 2.4, -4.4), (x1 - 2.4, -2.3), h - 0.32)
        ivoire = (1.35, 1.26, 1.08)
        self.titre(s, 'Échappées en montagne', nord, 4.35, 2.78, 0.145, 'montagne', ivoire)
        self.titre(s, 'Messe', sud, 8.65, 2.78, 0.16, 'messe', ivoire)
        self.titre(s, 'Hall', ouest, 3.05, 2.88, 0.16, 'hall', ivoire)

    # ---------- Messe : octogone sous un oculus ----------
    def messe(self):
        s, cx, cz, ap, h, m = 'messe', 9.55, 4.65, 4.35, 4.2, 'damas'
        R = ap / math.cos(math.pi / 8)
        coin = lambda k, rayon=R: (cx + rayon * math.cos(math.pi / 8 + k * math.pi / 4), cz + rayon * math.sin(math.pi / 8 + k * math.pi / 4))
        pts = [coin(k) for k in range(8)]          # k = 0 : est-sud-est, puis vers le sud (z croît)
        self.contour(s, pts)
        cote = math.dist(pts[0], pts[1])
        centre = [(x - cx, -(z - cz)) for x, z in pts]
        self.plan(s, 'chene_fume', (cx, 0, cz), (1, 0, 0), (0, 0, -1), [centre[::-1]], uv0=(cx, -cz))
        noms = {0: 'sud_est', 1: 'sud', 2: 'sud_ouest', 3: 'ouest', 4: 'nord_ouest', 5: 'nord', 6: 'nord_est', 7: 'est'}
        murs = {}
        for k, nom in noms.items():     # pan entre les coins k et k + 1, vu de l'intérieur : de k (gauche) à k + 1 (droite)
            p0, p1 = pts[k], pts[(k + 1) % 8]
            trou = {'ouest': [(cote / 2 - 1.1, cote / 2 + 1.1, 0, 2.6)], 'nord': [(cote / 2 - 0.9, cote / 2 + 0.9, 0, 2.5)]}.get(nom, [])
            murs[nom] = self.mur(s, m, p0, p1, h, trou, nom=None if trou else nom)
        # une corniche plate passe de l'octogone au cercle, puis une coupole lisse monte jusqu'à l'oculus
        rc, r1, y1, y2, pas = 3.95, 1.0, 5.75, 6.5, 8
        bord = [(pts[k][0] + (pts[(k + 1) % 8][0] - pts[k][0]) * i / pas, pts[k][1] + (pts[(k + 1) % 8][1] - pts[k][1]) * i / pas) for k in (3, 4, 5, 6, 7, 0, 1, 2) for i in range(pas)]     # le raccord tombe au-dessus de l'entrée
        angles = [math.atan2(z - cz, x - cx) for x, z in bord]
        rond = lambda a, r: (cx + r * math.cos(a), cz + r * math.sin(a))
        n = len(bord)
        morceaux = []
        for i in range(n):
            k = (i + 1) % n
            morceaux.append([(x - cx, z - cz) for x, z in (bord[i], bord[k], rond(angles[k], rc), rond(angles[i], rc))])
        self.plan(s, 'couronne', (cx, h, cz), (1, 0, 0), (0, 0, 1), morceaux, finesse=1.0)
        # profil de la coupole : un arc de cercle, vertical au départ, puis le puits de l'oculus
        a1 = math.acos(r1 / rc)
        profil = [(rc * math.cos(a1 * q / 18), h + (y1 - h) * math.sin(a1 * q / 18) / math.sin(a1)) for q in range(19)]
        tours = angles + [angles[0] + 2 * math.pi]
        for j in range(1, len(tours)):
            while tours[j] < tours[j - 1]:
                tours[j] += 2 * math.pi
        sommets, lm, normales, faces, long = [], [], [], [], 0.0
        for q, (r, y) in enumerate(profil):
            if q:
                long += math.dist(profil[q], profil[q - 1])
            (r0, ya), (r2, yb) = profil[max(q - 1, 0)], profil[min(q + 1, 18)]
            for a in tours:
                x, z = rond(a, r)
                sommets.append((x, y, z))
                lm.append(((a - tours[0]) * 2.6, long))
                normales.append(norm((-(yb - ya) * math.cos(a), r2 - r0, -(yb - ya) * math.sin(a))))
        L = len(tours)
        for q in range(18):
            for i in range(L - 1):
                k = q * L + i
                faces += [(k, k + 1, k + L), (k + 1, k + L + 1, k + L)]
        self.pan(s, 'coupole', sommets, faces, lm, normales=normales, finesse=0.8)
        for i in range(n):      # le puits
            (x0, z0), (x1, z1) = rond(tours[i], r1), rond(tours[i + 1], r1)
            w = math.dist((x0, z0), (x1, z1))
            self.plan(s, 'platre', (x0, y1, z0), norm((x1 - x0, 0, z1 - z0)), HAUT, [[(0, 0), (w, 0), (w, y2 - y1), (0, y2 - y1)]], finesse=0.4)
        for k in range(8):      # une moulure ivoire couronne les murs
            p, q, p2, q2 = coin(k), coin(k + 1), coin(k, R - 0.07), coin(k + 1, R - 0.07)
            ex, L2 = norm((q2[0] - p2[0], 0, q2[1] - p2[1])), math.dist(p2, q2)
            self.plan(s, 'coupole', (p2[0], h - 0.13, p2[1]), ex, HAUT, [[(0, 0), (L2, 0), (L2, 0.13), (0, 0.13)]], finesse=2.0)
            v = cross(ex, HAUT)
            loc = [(-(c[0] - p2[0]) * ex[0] - (c[1] - p2[1]) * ex[2], -(c[0] - p2[0]) * v[0] - (c[1] - p2[1]) * v[2]) for c in (p2, q2, q, p)]
            self.plan(s, 'coupole', (p2[0], h - 0.13, p2[1]), (-ex[0], 0, -ex[2]), (-v[0], 0, -v[2]), [loc], finesse=1.2)
        self.lueur(s, [(rond(a, r1)[0], y2, rond(a, r1)[1]) for a in angles], [3.4, 3.4, 3.2])
        self.aire('oculus', (cx, y2 - 0.02, cz), (0, -1, 0), (0, 0, 1), 1.7, 1.7, 360, (1.0, 0.96, 0.89))
        # une lueur chaude, cachée sur la corniche, éclaire la coupole par en dessous
        self.aire('corniche', (cx, h + 0.12, cz), (0, 1, 0), (0, 0, 1), 4.6, 4.6, 170, (1.0, 0.86, 0.68))
        # banc octogonal au centre
        q, haut = 0.47, 0.44
        cr = [coin(k, q) for k in range(8)]
        self.plan(s, 'chene_noir', (cx, haut, cz), (1, 0, 0), (0, 0, -1), [[(x - cx, -(z - cz)) for x, z in cr][::-1]], finesse=1.5)
        for k in range(8):
            a, b = cr[(k + 1) % 8], cr[k]
            self.plan(s, 'chene_noir', (a[0], 0.06, a[1]), norm((b[0] - a[0], 0, b[1] - a[1])), HAUT,
                      [[(0, 0), (math.dist(a, b), 0), (math.dist(a, b), haut - 0.06), (0, haut - 0.06)]], uv0=(k * 1.3, k * 0.7), finesse=1.5)
            (xa, za), (xb, zb) = coin(k + 1, q - 0.05), coin(k, q - 0.05)
            self.objets.append({'salle': s, 'matiere': 'noir', 'quad': [(xa, 0.0, za), (xb, 0.0, zb), (xb, 0.06, zb), (xa, 0.06, za)]})
        self.obstacles.append([round(v, 3) for v in (cx - 0.44, cx + 0.44, cz - 0.44, cz + 0.44)])
        self.porte('hall', 'messe', 'x', 4.65, 2.2, 2.6, (4.6, cx - ap))
        self.porte('garde', 'messe', 'z', cx, 1.8, 2.5, (-0.3, 0.3))
        rail = [coin(k, (ap - 1.7) / math.cos(math.pi / 8)) for k in range(8)]
        for k in range(8):
            self.rail(s, rail[k], rail[(k + 1) % 8], 4.32, 5.0)
        creme = (1.35, 1.26, 1.08)
        self.titre(s, 'Hall', murs['ouest'], cote / 2, 2.88, 0.16, 'hall', creme)
        self.titre(s, 'La Garde', murs['nord'], cote / 2, 2.78, 0.16, 'garde', creme)

    # ---------- Montagne : lames de chêne et grande baie ----------
    def montagne(self):
        s, x0, x1, z0, z1, h, m = 'montagne', -11.4, 11.4, -14.2, -7.0, 3.9, 'bois_blanc'
        self.contour(s, [(x0, z0), (x1, z0), (x1, z1), (x0, z1)])
        self.sol(s, 'chene_sol', x0, x1, z0, z1)
        w0, w1, bas, haut, prof = 8.2, 14.6, 0.5, 3.2, 0.6
        nord = self.mur(s, m, (x0, z0), (x1, z0), h, [(w0, w1, bas, haut)])
        sud = self.mur(s, m, (x1, z1), (x0, z1), h, [(0.95, 2.75, 0, 2.5), (9.9, 12.9, 0, 3.1), (20.05, 21.85, 0, 2.5)])
        self.mur(s, m, (x1, z0), (x1, z1), h, nom='est')
        self.mur(s, m, (x0, z1), (x0, z0), h, nom='ouest')
        self.cimaise(s, 'nord_gauche', nord, 0.2, 8.0)
        self.cimaise(s, 'nord_droite', nord, 14.8, 22.6)
        self.cimaise(s, 'sud_gauche', sud, 2.9, 9.7)
        self.cimaise(s, 'sud_droite', sud, 13.1, 19.9)
        # la baie : ébrasement de chêne, large appui où s'asseoir
        X0, X1, g = x0 + w0, x0 + w1, z0 - prof
        for o, ex in (((X0, bas, z0), (0, 0, -1)), ((X1, bas, g), (0, 0, 1))):
            p = self.plan(s, 'chene', o, ex, HAUT, [[(0, 0), (prof, 0), (prof, haut - bas), (0, haut - bas)]])
            p['uv'] = [(v, u) for u, v in p['uv']]      # le fil du bois monte le long des montants
        self.plan(s, 'chene', (X0, haut, g), (1, 0, 0), (0, 0, 1), [[(0, 0), (X1 - X0, 0), (X1 - X0, prof), (0, prof)]])
        self.plan(s, 'chene', (X0, bas, z0), (1, 0, 0), (0, 0, -1), [[(0, 0), (X1 - X0, 0), (X1 - X0, prof), (0, prof)]])
        for x in (X0 + 0.02, -1.07, 1.07, X1 - 0.02):
            self.objets.append({'salle': s, 'matiere': 'noir', 'boite': [x - 0.02, bas, g, x + 0.02, haut, g + 0.06]})
        for y in (bas + 0.02, haut - 0.02):
            self.objets.append({'salle': s, 'matiere': 'noir', 'boite': [X0, y - 0.02, g, X1, y + 0.02, g + 0.06]})
        self.aire('baie', ((X0 + X1) / 2, (bas + haut) / 2, g + 0.03), (0, -0.1, 1), HAUT, X1 - X0, haut - bas, 380, (0.88, 0.94, 1.0))
        # le paysage : une photo tendue sur un arc de cercle, loin derrière la vitre
        self.vue = {'x': [X0, X1], 'fenetre': [bas, haut], 'z': g - 0.08, 'centre': [0, -10.6], 'rayon': 40, 'arc': 3.0, 'y': [-41, 27]}
        # plafond : lames de chêne sous un jour diffus
        n, e, hl = 32, 0.07, 0.36
        for i in range(n + 1):
            x = x0 + 0.35 + i * (x1 - x0 - 0.7) / n
            self.pave(s, 'chene', (x - e / 2, h, z0), (x + e / 2, h + hl, z1), sans='YzZ', finesse=0.42, fil='z')
        yv = h + 1.0
        for p0, p1 in (((x0, z0), (x1, z0)), ((x1, z0), (x1, z1)), ((x1, z1), (x0, z1)), ((x0, z1), (x0, z0))):
            L = math.dist(p0, p1)
            self.plan(s, 'platre', (p0[0], h, p0[1]), norm((p1[0] - p0[0], 0, p1[1] - p0[1])), HAUT, [[(0, 0), (L, 0), (L, 1.0), (0, 1.0)]], finesse=0.35)
        self.lueur(s, [(x0, yv, z0), (x1, yv, z0), (x1, yv, z1), (x0, yv, z1)], [3.0, 2.95, 2.85])
        self.aire('verriere', (0, yv - 0.02, (z0 + z1) / 2), (0, -1, 0), (0, 0, 1), x1 - x0, z1 - z0, 1750, (1.0, 0.98, 0.94))
        self.porte('montagne', 'hall', 'z', 0, 3.0, 3.1, (z1, -6.4))
        self.porte('montagne', 'couvent', 'z', -9.55, 1.8, 2.5, (z1, -6.4))
        self.porte('montagne', 'garde', 'z', 9.55, 1.8, 2.5, (z1, -6.4))
        for x in (-2.6, 2.6):      # face à la baie, en laissant le recul qu'il faut devant les deux grandes photos
            self.banc(s, x, -10.6, 1.7, 'x', 'chene_noir')
        for p0, p1 in (((x0 + 0.9, z0 + 1.5), (x1 - 0.9, z0 + 1.5)), ((x0 + 0.9, z1 - 1.5), (x1 - 0.9, z1 - 1.5)), ((x0 + 1.9, -12.2), (x0 + 1.9, -9.0)), ((x1 - 1.9, -12.2), (x1 - 1.9, -9.0))):
            self.rail(s, p0, p1, h - 0.03)
        self.titre(s, 'La Garde', sud, 1.85, 2.78, 0.16, 'garde')
        self.titre(s, 'Hall', sud, 11.4, 3.38, 0.16, 'hall')
        self.titre(s, 'Couvent', sud, 20.95, 2.78, 0.16, 'couvent')

    # ---------- Accrochage ----------
    def accrocher(self):
        """Place les photos choisies (data/galerie-accrochage.json) : à surface égale, axe à 1,58 m, écarts réguliers."""
        rails = {'hall': 4.47, 'toulouse': 3.58, 'couvent': 3.48, 'garde': 4.11, 'montagne': 3.8}
        spots = {'hall': 40, 'toulouse': 30, 'couvent': 30, 'garde': 27, 'messe': 56, 'montagne': 46}
        teinte = {'hall': (1, 0.965, 0.91), 'toulouse': (1, 0.95, 0.88), 'couvent': (1, 0.90, 0.76), 'garde': (1, 0.88, 0.72), 'messe': (1, 0.90, 0.75), 'montagne': (1, 0.96, 0.9)}
        for salle, choix in self.choix['salles'].items():
            style = CADRES[salle]
            numero = 0
            for nom, photos in choix['murs'].items():
                if (salle, nom) not in self.cimaises:
                    raise ValueError(f'Mur inconnu : {salle} / {nom} (possibles : {[c[1] for c in self.cimaises if c[0] == salle]})')
                o, ex, n, a0, a1 = self.cimaises[(salle, nom)]
                cadres = []
                for p in photos:
                    p = {'photo': p} if isinstance(p, str) else p
                    cle = 'projet_perso_' + p['photo']
                    tailles, ratio = exports(cle)
                    t = p.get('taille', choix['taille'])
                    w, h = t * math.sqrt(ratio), t / math.sqrt(ratio)
                    marge = style['marge'] * min(w, h)
                    cadres.append((cle, tailles, w, h, marge, w + 2 * (marge + style['baguette']), h + 2 * (marge + style['baguette'])))
                libre = (a1 - a0) - sum(c[5] for c in cadres)
                if libre < 0.3 * (len(cadres) + 1):
                    raise ValueError(f'Mur trop chargé : {salle} / {nom}, {libre:.2f} m libres pour {len(cadres)} photos')
                ecart = min(libre / (len(cadres) + 1), 1.15)
                a = (a0 + a1) / 2 - (sum(c[5] for c in cadres) + ecart * (len(cadres) - 1)) / 2
                for cle, tailles, w, h, marge, W, H in cadres:
                    numero += 1
                    y = max(1.58, 0.5 + H / 2)
                    c = add(add(o, ex, a + W / 2), HAUT, y)
                    self.oeuvres.append({'id': f'{salle}_{numero}', 'salle': salle, 'mur': nom, 'photo': cle, 'tailles': tailles, 'centre': c, 'normale': n,
                                         'droite': ex, 'w': w, 'h': h, 'marge': marge, 'cadre': [W, H]})
                    a += W + ecart
                    if salle in spots:
                        recul = 1.7 if salle == 'messe' else 2.4 if H > 2.6 else 1.5      # une très grande photo s'éclaire de plus loin
                        source = add(c, n, recul)
                        source = (source[0], rails.get(salle, 4.25), source[2])
                        # le projecteur se fixe au point le plus proche d'un rail
                        points = []
                        for _, p0, p1 in [r for r in self.rails if r[0] == salle]:
                            dx, dz = p1[0] - p0[0], p1[1] - p0[1]
                            u = min(max(((source[0] - p0[0]) * dx + (source[2] - p0[1]) * dz) / (dx * dx + dz * dz), 0), 1)
                            points.append((p0[0] + dx * u, p0[1] + dz * u))
                        rail = min(points, key=lambda q: math.dist(q, (source[0], source[2])))
                        if math.dist(rail, (source[0], source[2])) < 1.1:
                            source = (rail[0], source[1], rail[1])
                        cible = add(c, HAUT, -0.05)
                        d = math.dist(source, cible)
                        demi = math.atan(0.78 * max(W, H) / d)      # un bord très doux : l'œil va au tirage, pas au halo
                        self.lumieres.append({'type': 'spot', 'nom': self.oeuvres[-1]['id'], 'centre': source, 'cible': cible, 'demi_angle': min(demi, 0.8), 'flou': 1.0,
                                              'puissance': spots[salle] * d * d, 'couleur': teinte[salle], 'rayon': 0.04, 'salle': salle})
                        if (salle, nom) != ('couvent', 'fond'):     # celui-là reste caché
                            self.objets.append({'salle': salle, 'matiere': RAILS[salle], 'projecteur': [*source, *cible], 'plafond': None})


def exports(cle):
    """Largeurs disponibles d'une photo dans images/optimized, et son rapport largeur / hauteur."""
    largeurs = sorted(int(p.stem[len(cle) + 1:]) for p in OPT.glob(f'{cle}-*.webp') if p.stem[len(cle) + 1:].isdigit())
    if not largeurs:
        raise ValueError(f'Photo sans export web : {cle} (lancer d’abord python scripts/build.py)')
    return largeurs, rapport(OPT / f'{cle}-{largeurs[0]}.webp')


def rapport(fichier):
    """Largeur / hauteur d'un fichier WebP, lu dans son en-tête (sans bibliothèque)."""
    t = fichier.read_bytes()[:40]
    genre = t[12:16]
    if genre == b'VP8X':
        w, h = 1 + int.from_bytes(t[24:27], 'little'), 1 + int.from_bytes(t[27:30], 'little')
    elif genre == b'VP8L':
        b = int.from_bytes(t[21:25], 'little')
        w, h = 1 + (b & 0x3FFF), 1 + ((b >> 14) & 0x3FFF)
    else:
        w, h = int.from_bytes(t[26:28], 'little') & 0x3FFF, int.from_bytes(t[28:30], 'little') & 0x3FFF
    return w / h


# ---------- Cartes de lumière ----------
def ranger(rects, cote):
    """Range des rectangles (largeur, hauteur) dans un carré (« ligne d'horizon ») ; None si ça ne tient pas."""
    ordre = sorted(range(len(rects)), key=lambda i: (-rects[i][1], -rects[i][0]))
    horizon, places = [(0, 0, cote)], [None] * len(rects)     # morceaux (x, y, largeur)
    for i in ordre:
        w, h = rects[i]
        mieux = None
        for k in range(len(horizon)):
            x, y, reste, j = horizon[k][0], 0, w, k
            if x + w > cote:
                break
            while reste > 0:
                y = max(y, horizon[j][1])
                reste -= horizon[j][2]
                j += 1
            if y + h <= cote and (mieux is None or y < mieux[1]):
                mieux = (x, y)
        if mieux is None:
            return None
        x, y = mieux
        places[i] = (x, y)
        neuf = []
        for hx, hy, hw in horizon:
            if hx + hw <= x or hx >= x + w:
                neuf.append((hx, hy, hw))
                continue
            if hx < x:
                neuf.append((hx, hy, x - hx))
            if hx + hw > x + w:
                neuf.append((x + w, hy, hx + hw - x - w))
        neuf.append((x, y + h, w))
        neuf.sort()
        horizon = [neuf[0]]
        for seg in neuf[1:]:
            if seg[1] == horizon[-1][1]:
                horizon[-1] = (horizon[-1][0], horizon[-1][1], horizon[-1][2] + seg[2])
            else:
                horizon.append(seg)
    return places


def cartes(musee, cote=2048, bord=4, plafond=72):
    """Coordonnées de chaque pan dans la carte de lumière de sa salle (« uv1 », 0 à 1) ; les photos y ont aussi leur
    place. Chaque pan couvre des pixels entiers : aucun n'est calculé à cheval sur un angle."""
    for salle in musee.salles:
        pieces = [p for p in musee.pans if p['salle'] == salle] + [o for o in musee.oeuvres if o['salle'] == salle]
        boites = []
        for p in pieces:
            if 'lm' in p:
                xs, ys = [a for a, _ in p['lm']], [b for _, b in p['lm']]
                boites.append((min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys), p['finesse']))
            else:
                boites.append((0, 0, p['w'] + 2 * p['marge'], p['h'] + 2 * p['marge'], 1.0))

        def essai(densite):
            tailles = [(math.ceil(max(w, 0.01) * densite * f) + 1, math.ceil(max(h, 0.01) * densite * f) + 1) for _, _, w, h, f in boites]
            couche = [t[1] > t[0] for t in tailles]      # les pièces hautes sont couchées
            rects = [((t[1], t[0]) if c else t) for t, c in zip(tailles, couche)]
            places = ranger([(w + 2 * bord, h + 2 * bord) for w, h in rects], cote)
            return places and (tailles, couche, places)
        bas, haut, garde = 4.0, float(plafond), None
        if (r := essai(haut)):
            garde, bas = r, haut
        else:
            for _ in range(14):
                m = (bas + haut) / 2
                if (r := essai(m)):
                    garde, bas = r, m
                else:
                    haut = m
        musee.salles[salle]['densite'] = round(bas, 1)
        for p, (x0, y0, w, h, _), (tw, th), c, (px, py) in zip(pieces, boites, *garde):
            def place(a, b):
                u, v = (a - x0) / max(w, 1e-9) * tw, (b - y0) / max(h, 1e-9) * th
                if c:
                    u, v = v, u
                return ((px + bord + u) / cote, (py + bord + v) / cote)
            if 'lm' in p:
                p['uv1'] = [place(a, b) for a, b in p['lm']]
            else:
                p['uv1'] = [place(a, b) for a, b in ((0, 0), (w, 0), (w, h), (0, h))]     # bas gauche, bas droit, haut droit, haut gauche
    return musee


if __name__ == '__main__':
    m = cartes(Musee())
    print(len(m.pans), 'pans ;', len(m.oeuvres), 'photos ;', len(m.lumieres), 'lumières')
    for k, v in m.salles.items():
        print(f"  {k:9s} {sum(p['salle'] == k for p in m.pans):4d} pans, {sum(o['salle'] == k for o in m.oeuvres):2d} photos, carte à {v['densite']} pixels par mètre")
