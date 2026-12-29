"""La maison de lumière de la visite en 3D : bâtiment, soleil, accrochage. Du Python pur, sans Blender.

Tout part d'ici : cuisson.py (Blender) y lit la scène pour calculer la lumière, exporter.py pour écrire les fichiers
du site. Les deux voient donc exactement la même géométrie.

Repère de three.js : x vers l'est, y vers le haut, z vers le sud ; en mètres. Un cloître à ciel ouvert, son bassin, et
autour de lui des salles qui ont chacune leur lumière. Chacune n'a qu'une porte, sur le cloître : on n'est jamais perdu.

              ┌─────────── montagne ───────────┐
              │  grande baie sur les sommets   │        toulouse  brique, soleil du soir à travers une claustra
   ┌──────────┴──┬───────── porte ─────────┬───┴──────┐ couvent   berceau blanc, trois lancettes
   │   couvent   │  ░ arcades ░░░░░░░░░░░  │  garde   │ montagne  belvédère de chêne
   └──────────┬──┤  ░  ┌─────────────┐  ░  ├──┬───────┘ garde     charpente sombre, un seul rai de soleil
              │  │  ░  │   bassin    │  ░  │  │         messe     rotonde à caissons, clarté sous l'oculus
   ┌──────────┴──┤  ░  │  et arbre   │  ░  ├──┴───────┐ salon     « chez vous » : un tirage à sa vraie taille
   │  toulouse   │  ░  └─────────────┘  ░  │  messe   │
   └─────────────┴───────── porte ─────────┴──────────┘
                           porche ─ salon
"""
import json
import math
import random
from pathlib import Path

from batir import HAUT, Chantier, add, arc, brisee, cintre, cross, dot, norm, sub

ROOT = Path(__file__).resolve().parents[2]
OPT = ROOT / 'images' / 'optimized'
ACCROCHAGE = ROOT / 'data' / 'galerie-accrochage.json'
OEIL = 1.6
CIEL = 1.35      # force du ciel dans la cour

# ---------- Matières ----------
# albedo : couleur (linéaire) vue par le calcul de lumière et par la page ; motif : texture (matieres.py) ;
# « pose » : dalles, lames ou briques dessinées par la page (hauteur, longueur) ; poli : force des reflets ;
# ton : force des nuances ; varie : écart de ton d'une pièce à l'autre ; droit : les joints s'alignent d'un rang à l'autre
MATIERES = {
    # le cloître
    'chaux': {'albedo': [0.755, 0.705, 0.625], 'motif': 'chaux', 'relief': 0.5, 'ton': 0.5},
    'chaux_voute': {'albedo': [0.77, 0.73, 0.655], 'motif': 'chaux', 'relief': 0.3, 'ton': 0.4},
    'calcaire': {'albedo': [0.50, 0.435, 0.345], 'motif': 'pierre', 'relief': 0.35, 'ton': 0.8, 'pose': [0.72, 1.35], 'joint': 0.004, 'varie': 0.22, 'poli': 0.62, 'flou': 0.42},
    'calcaire_arc': {'albedo': [0.60, 0.53, 0.43], 'motif': 'pierre', 'relief': 0.35, 'ton': 0.6},
    'calcaire_cour': {'albedo': [0.53, 0.465, 0.37], 'motif': 'pierre', 'relief': 0.8, 'ton': 0.9, 'pose': [0.55, 0.85], 'joint': 0.008, 'varie': 0.3},
    'margelle': {'albedo': [0.40, 0.355, 0.29], 'motif': 'pierre', 'relief': 0.4, 'ton': 0.8, 'pose': [2.0, 1.27], 'joint': 0.005, 'varie': 0.2},
    'margelle_bloc': {'albedo': [0.40, 0.355, 0.29], 'motif': 'pierre', 'relief': 0.4, 'ton': 0.8},      # d'une seule pièce
    'pierre_taille': {'albedo': [0.50, 0.43, 0.32], 'motif': 'pierre', 'relief': 1.0, 'ton': 1.1, 'pose': [0.28, 0.55], 'joint': 0.010, 'mortier': [0.56, 0.49, 0.39], 'varie': 0.4},
    'eau': {'albedo': [0.022, 0.032, 0.029]},
    'tuile': {'albedo': [0.46, 0.215, 0.115], 'motif': 'terre', 'relief': 0.4, 'ton': 1.0, 'pose': [0.36, 0.21], 'joint': 0.0, 'varie': 0.6, 'droit': True},
    'humus': {'albedo': [0.085, 0.072, 0.045], 'motif': 'terre', 'relief': 2.0, 'ton': 2.0},
    'ecorce': {'albedo': [0.27, 0.235, 0.19], 'motif': 'chene', 'relief': 2.0, 'ton': 1.6},
    'bronze': {'albedo': [0.16, 0.115, 0.06], 'metal': 1},
    'terre_cuite': {'albedo': [0.50, 0.255, 0.150], 'motif': 'terre', 'relief': 0.35, 'ton': 1.2},
    'citron': {'albedo': [0.80, 0.56, 0.05]},
    # toulouse
    'badigeon': {'albedo': [0.70, 0.625, 0.535], 'motif': 'chaux', 'relief': 0.45, 'ton': 0.55},
    'brique': {'albedo': [0.40, 0.200, 0.138], 'motif': 'terre', 'relief': 0.9, 'ton': 1.0, 'pose': [0.062, 0.40], 'joint': 0.011, 'mortier': [0.55, 0.45, 0.36], 'varie': 0.5},
    'brique_seule': {'albedo': [0.40, 0.200, 0.138], 'motif': 'terre', 'relief': 0.9, 'ton': 1.0},
    'briquette': {'albedo': [0.27, 0.150, 0.105], 'motif': 'terre', 'relief': 0.6, 'ton': 0.9, 'pose': [0.075, 0.30], 'chevron': True, 'joint': 0.005, 'varie': 0.45, 'poli': 0.30, 'flou': 0.6},
    # couvent
    'chaux_couvent': {'albedo': [0.71, 0.68, 0.625], 'motif': 'chaux', 'relief': 0.55, 'ton': 0.45},
    'chaux_berceau': {'albedo': [0.71, 0.68, 0.625], 'motif': 'chaux', 'relief': 0.25, 'ton': 0.35},
    'dalles_couvent': {'albedo': [0.35, 0.31, 0.25], 'motif': 'pierre', 'relief': 0.7, 'ton': 0.9, 'pose': [0.62, 1.0], 'joint': 0.006, 'varie': 0.25, 'poli': 0.42, 'flou': 0.5},
    # la garde
    'ocre': {'albedo': [0.44, 0.305, 0.18], 'motif': 'chaux', 'relief': 0.6, 'ton': 0.8},
    'dalles_garde': {'albedo': [0.235, 0.20, 0.155], 'motif': 'pierre', 'relief': 0.9, 'ton': 1.0, 'pose': [0.6, 0.9], 'joint': 0.007, 'varie': 0.35, 'poli': 0.36, 'flou': 0.55},
    'volige': {'albedo': [0.19, 0.128, 0.08], 'motif': 'lames', 'relief': 0.7, 'pose': [0.17, 3.0], 'joint': 0.004, 'varie': 0.5},
    'chene_noir': {'albedo': [0.105, 0.07, 0.045], 'motif': 'chene', 'relief': 0.8, 'ton': 1.0},
    'noyer': {'albedo': [0.25, 0.158, 0.096], 'motif': 'chene', 'relief': 0.6, 'ton': 1.0},
    # messe
    'stuc': {'albedo': [0.098, 0.046, 0.036], 'motif': 'chaux', 'relief': 0.45, 'ton': 0.9},
    'coupole': {'albedo': [0.60, 0.53, 0.425], 'motif': 'pierre', 'relief': 0.2, 'ton': 0.5},
    'marbre': {'albedo': [0.058, 0.050, 0.043], 'motif': 'marbre', 'relief': 0.15, 'ton': 2.4, 'pose': [0.8, 0.8], 'droit': True, 'joint': 0.003, 'varie': 0.35},      # mat : Thomas n'y veut aucun reflet
    # montagne
    'chaux_froide': {'albedo': [0.72, 0.705, 0.67], 'motif': 'chaux', 'relief': 0.4, 'ton': 0.45},
    'meleze': {'albedo': [0.36, 0.245, 0.150], 'motif': 'lames', 'relief': 0.5, 'pose': [0.14, 3.2], 'joint': 0.003, 'varie': 0.35},
    'chene': {'albedo': [0.37, 0.255, 0.158], 'motif': 'chene', 'relief': 0.6},
    'chene_sol': {'albedo': [0.335, 0.238, 0.153], 'motif': 'lames', 'relief': 0.6, 'pose': [0.22, 2.6], 'joint': 0.0025, 'varie': 0.3, 'poli': 0.42, 'flou': 0.55},
    # salon
    'mur_salon': {'albedo': [0.70, 0.665, 0.605], 'motif': 'chaux', 'relief': 0.18, 'ton': 0.25},
    'parquet': {'albedo': [0.38, 0.255, 0.155], 'motif': 'lames', 'relief': 0.5, 'pose': [0.095, 0.57], 'chevron': True, 'joint': 0.0015, 'varie': 0.3, 'poli': 0.34, 'flou': 0.55},
    'lin': {'albedo': [0.60, 0.545, 0.465], 'motif': 'toile', 'relief': 0.8, 'ton': 0.8},
    'lin_clair': {'albedo': [0.74, 0.705, 0.64], 'motif': 'toile', 'relief': 0.8, 'ton': 0.7},
    'lin_sauge': {'albedo': [0.27, 0.29, 0.21], 'motif': 'toile', 'relief': 0.8, 'ton': 0.8},
    'lin_rouille': {'albedo': [0.36, 0.165, 0.09], 'motif': 'toile', 'relief': 0.8, 'ton': 0.8},
    'tapis': {'albedo': [0.63, 0.585, 0.51], 'motif': 'toile', 'relief': 2.2, 'ton': 1.8},
    'gres': {'albedo': [0.34, 0.30, 0.25], 'motif': 'pierre', 'relief': 0.4, 'ton': 0.9},
    'papier': {'albedo': [0.72, 0.68, 0.60]},
    'livre': {'albedo': [0.13, 0.15, 0.13]},
    'platre': {'albedo': [0.82, 0.80, 0.765]},
    'noir': {'albedo': [0.012, 0.012, 0.012], 'metal': 0.3},
}

# Cadres : baguette (largeur, épaisseur), couleur, passe-partout (part du petit côté)
CADRES = {
    'hall': {'baguette': 0.020, 'epaisseur': 0.045, 'couleur': [0.014, 0.012, 0.010], 'metal': 0.0, 'marge': 0.12},
    'toulouse': {'baguette': 0.018, 'epaisseur': 0.045, 'couleur': [0.012, 0.012, 0.012], 'metal': 0.0, 'marge': 0.15},
    'couvent': {'baguette': 0.024, 'epaisseur': 0.045, 'couleur': [0.060, 0.038, 0.024], 'metal': 0.0, 'marge': 0.16},
    'garde': {'baguette': 0.026, 'epaisseur': 0.045, 'couleur': [0.030, 0.019, 0.012], 'metal': 0.0, 'marge': 0.13},
    'messe': {'baguette': 0.026, 'epaisseur': 0.045, 'couleur': [0.48, 0.32, 0.13], 'metal': 1.0, 'marge': 0.10},
    'montagne': {'baguette': 0.026, 'epaisseur': 0.05, 'couleur': [0.40, 0.265, 0.155], 'metal': 0.0, 'marge': 0.10},
}
PASSE = [0.88, 0.868, 0.838]      # carton du passe-partout

# ---------- Salles ----------
# entree : où l'on arrive (x, z, cap) ; expo : comment l'œil s'habitue à chaque salle, le jour et la nuit, sans effacer
# l'écart entre elles ; lampes : leur force le jour et la nuit ;
# carte : côté de la carte de lumière ; annexe : pas de photo de la visite
R90 = math.radians(90)
CANAPE = 2.30      # largeur du canapé, en mètres : le repère de taille donné sous les formats
SALLES = {
    'hall': {'titre': 'Cloître', 'expo': [2.05, 2.4], 'lampes': [0.62, 1.0], 'carte': 3072, 'phrase': 'Une porte par série.',
             # en sortant d'une salle, on revient au bord du bassin
             'retours': {'toulouse': [-4.8, 4.8, -R90 / 2], 'couvent': [-4.8, -4.8, -1.5 * R90], 'montagne': [0, -5.32, 2 * R90], 'garde': [4.8, 4.8, R90 / 2], 'messe': [4.8, 4.8, R90 / 2]},
             'ciel': True, 'expo_cour': [1.42, 2.5], 'entree': [0, 5.32, 0.0, 0.05], 'debout': [0, 7.3, 0.0, 0.05], 'teinte': '#e6dccb', 'fond': '#b9ad99'},
    'toulouse': {'titre': 'Toulouse', 'phrase': 'À l’argentique.', 'expo': [1.85, 3.0], 'lampes': [1, 1.1], 'carte': 2048, 'lien': '../../albums/argentique_toulouse.html', 'entree': [-12.7, 8.6, R90], 'teinte': '#d39a78', 'fond': '#b98d72'},
    'couvent': {'titre': 'Couvent', 'phrase': 'Au couvent, à l’argentique.', 'expo': [1.05, 2.6], 'lampes': [1, 1.3], 'carte': 2048, 'lien': '../../albums/Argentique.html', 'entree': [-12.7, -8.6, R90], 'teinte': '#e9e3d6', 'fond': '#b9b09f'},
    'montagne': {'titre': 'Montagne', 'phrase': 'Mes photos de rando, en 2025.', 'expo': [1.15, 2.6], 'lampes': [1, 1.1], 'carte': 2048, 'lien': '../../albums/montagne.html', 'entree': [4.6, -12.1, 0.40], 'debout': [-1.4, -12.0, 0.48], 'teinte': '#d8b98f', 'fond': '#b7aa97'},
    'garde': {'titre': 'La Garde', 'phrase': 'Le monastère de La Garde, en février 2026.', 'expo': [1.7, 2.4], 'lampes': [1, 1], 'carte': 2048, 'lien': '../../albums/la_garde.html', 'sombre': True, 'entree': [12.7, -8.6, -R90], 'teinte': '#a9875b', 'fond': '#4b3a27'},
    'messe': {'titre': 'Messe', 'phrase': 'Des messes que j’ai photographiées en 2026.', 'expo': [1.6, 2.2], 'lampes': [1, 1], 'carte': 2048, 'lien': '../../albums/messe.html', 'sombre': True, 'entree': [12.35, 8.6, -R90], 'teinte': '#7b4034', 'fond': '#2b1713'},
    'porche': {'titre': 'Entrée', 'retours': {k: [1.0, 13.45, R90] for k in ('hall', 'toulouse', 'couvent', 'montagne', 'garde', 'messe')}, 'mots': [-2.2, 2.55, 1.4], 'expo': [1.6, 2.6], 'lampes': [1, 1.3], 'carte': 1024, 'annexe': True, 'sombre': True, 'entree': [1.4, 14.79, 0.827], 'etroit': [1.65, 15.45, 0.95], 'debout': [0, 14.4, 0.0], 'teinte': '#8d8069', 'fond': '#57493a'},
    'salon': {'titre': 'Chez vous', 'phrase': 'Un tirage, accroché à sa vraie taille.', 'expo': [1.34, 1.6], 'lampes': [1, 1.5], 'carte': 1536, 'annexe': True, 'entree': [4.35, 13.9, -R90], 'teinte': '#ece4d6', 'fond': '#b9afa0'},
}
VISITE = ['hall', 'toulouse', 'couvent', 'montagne', 'garde', 'messe']   # l'ordre de la boucle

PORTE = (1.1, 1.95)      # demi-largeur, naissance de l'arc des portes
E = 0.018                # arêtes adoucies de la pierre
LIN = lambda r, g, b: tuple((c / 255 / 12.92 if c < 10 else ((c / 255 + 0.055) / 1.055) ** 2.4) for c in (r, g, b))


def cour(k):
    """Repère d'un côté du cloître (0 nord, 1 est, 2 sud, 3 ouest) : a vers la droite quand on lui fait face, d depuis le centre."""
    return lambda a, y, d: [(a, y, -d), (d, y, a), (-a, y, d), (-d, y, -a)][k]


class Musee(Chantier):
    def __init__(self, accrochage=None):
        super().__init__()
        self.salles = {k: dict(v) for k, v in SALLES.items()}
        self.choix = accrochage or json.loads(ACCROCHAGE.read_text(encoding='utf-8'))
        self.feuilles = []
        for bati in (self.hall, self.porche, self.toulouse, self.couvent, self.montagne, self.garde, self.messe, self.salon):
            bati()
        self.accrocher()
        self.poser_joints()

    # ---------- La pose des sols ----------
    def paver(self, pan, fil='a', u=None, v=None):
        """Cale les dalles ou les lames d'un pan sur sa pièce : un nombre entier de rangs d'un mur à l'autre, des rangs qui
        finissent sur une dalle entière ou sur une demie. Jamais de bande trop fine au pied d'un mur. fil : l'axe du pan que
        suivent les rangs ; u, v : (début, longueur, nombre) le long des rangs et en travers, si ce n'est pas tout le pan."""
        spec, lm = MATIERES[pan['matiere']], pan['lm'] if fil == 'a' else [(b, a) for a, b in pan['lm']]
        haut, long = spec['pose']
        tout = [(min(p[k] for p in lm), max(p[k] for p in lm) - min(p[k] for p in lm), None) for k in (0, 1)]
        (u0, U, nu), (v0, V, nv) = u or tout[0], v or tout[1]
        if spec.get('chevron'):      # les chevrons se centrent : le même zigzag de part et d'autre de la pièce
            bande = long / math.sqrt(2)
            k = max(1, round(V / bande)) * bande / V
            pan['uv'] = [((a - u0 - U / 2) * k, (b - v0) * k) for a, b in lm]
            return pan
        rangs = nv or max(1, round(V / haut))
        if spec['motif'] == 'lames':      # des lames coupées à toutes les longueurs : seuls les rangs se calent
            ku = 1.0
        else:
            ku = (nu or max(1.0, round(U / long) if spec.get('droit') else round(2 * U / long) / 2)) * long / U
        pan['uv'] = [((a - u0) * ku, (b - v0) * rangs * haut / V) for a, b in lm]
        return pan

    # ---------- Portes ----------
    def porte(self, salle, mur, c, w=PORTE[0], naiss=PORTE[1], prof=0.6, vers='hall', jour=(1.0, 0.95, 0.87), force=0.55, sol='calcaire'):
        """Passage en plein cintre dans l'épaisseur du mur, vu depuis `salle` ; `force` : la clarté qui en vient."""
        o, ex, n = mur
        P = lambda a, y, d: add(add(add(o, ex, a), HAUT, y), n, -d)
        contour = [(c - w, 0)] + arc(c, w, naiss) + [(c + w, 0)]
        self.ebrasement(salle, 'calcaire_arc', mur, contour, contour, prof, chanfrein=E, chanfrein2=E, salle2=vers, finesse=0.8)
        L = 2 * (w + E)
        seuil = self.plan(salle, sol, P(c - w - E, 0, 0), ex, tuple(-v for v in n), [[(0, 0), (L, 0), (L, prof), (0, prof)]], finesse=0.8)
        self.paver(seuil, u=None if sol == 'parquet' else (0, L, 2))      # deux grandes pierres
        haut = naiss + w
        self.cache(salle, [P(c - w - 0.4, -0.1, prof + 0.03), P(c + w + 0.4, -0.1, prof + 0.03), P(c + w + 0.4, haut + 0.4, prof + 0.03), P(c - w - 0.4, haut + 0.4, prof + 0.03)])
        self.cache(vers, [P(c - w - 0.4, -0.1, prof - 0.05), P(c + w + 0.4, -0.1, prof - 0.05), P(c + w + 0.4, haut + 0.4, prof - 0.05), P(c - w - 0.4, haut + 0.4, prof - 0.05)])
        large, h = 2 * w * 0.94, haut * 0.86
        self.aire(salle, 'porte', P(c, h / 2, prof - 0.04), n, HAUT, large, h, math.pi * large * h * force, jour)
        q0, q1 = P(c - w, 0, -0.7), P(c + w, 0, prof + 0.7)
        rect = [min(q0[0], q1[0]), max(q0[0], q1[0]), min(q0[2], q1[2]), max(q0[2], q1[2])]
        self.passages.append({'salles': [salle, vers], 'rect': [round(v, 3) for v in rect], 'axe': 'x' if abs(n[0]) > 0.5 else 'z'})

    # ---------- Le cloître ----------
    def hall(self):
        s, C, M, X, naiss, r = 'hall', 6.0, 6.6, 10.6, 3.3, 2.0
        w, na, centres = 0.88, 2.2, (-4.8, -2.4, 0.0, 2.4, 4.8)
        for q in ((-X, X, -X, -M), (-X, X, M, X), (-X, -M, -X, X), (M, X, -X, X), (-C, C, -C, C)):
            self.rectangle(s, *q)
        # sols : le déambulatoire poli, la cour, la margelle
        # les rangs suivent chaque galerie ; un joint tombe au pied du mur et un autre au pied des arcades
        for q, fil, bord in (((-X, X, -X, -C), 'a', M - C), ((-X, X, C, X), 'a', 0), ((-X, -C, -C, C), 'b', 0), ((C, X, -C, C), 'b', M - C)):
            self.paver(self.sol(s, 'calcaire', *q, finesse=1.35), fil, v=(bord, X - M, 6))
        b, m = 3.5, 3.82
        self.paver(self.sol(s, 'calcaire_cour', -C, C, -C, C, trous=[(-m, m, -m, m)], finesse=1.2), u=(0, 2 * C, 15), v=(0, 2 * C, 22))
        rebord = self.sol(s, 'margelle', -m, m, -m, m, trous=[(-b, b, -b, b)], finesse=1.2)
        dalle = MATIERES['margelle']['pose'][1]
        for i in range(0, len(rebord['lm']), 4):      # six longues pierres par côté, dans le sens de l'eau
            quatre = [(x - m, y - m) for x, y in rebord['lm'][i:i + 4]]
            couche = abs(sum(y for _, y in quatre)) / 4 > b
            rebord['uv'][i:i + 4] = [((x + m) * 6 * dalle / (2 * m), abs(y) - b + 0.5) if couche else ((y + b) * 6 * dalle / (2 * b), abs(x) - b + 0.5) for x, y in quatre]
        self.portes = {0: [0.0], 1: [-8.6, 8.6], 2: [0.0], 3: [-8.6, 8.6]}
        murs = {}
        for k in range(4):
            R = cour(k)
            T = lambda a, d: (R(a, 0, d)[0], R(a, 0, d)[2])
            centre = lambda p: (-p[0], 0, -p[2])
            # le mur d'arcades : sa face sur la cour, sa face sur la galerie, et l'épaisseur des arches
            face = self.mur(s, 'chaux', T(-C, C), T(C, C), 5.62, [cintre(c + C, w + E, na) for c in centres], pied=False, finesse=1.25)
            self.mur(s, 'chaux', T(M, M), T(-M, M), naiss, [cintre(M - c, w + E, na) for c in centres], finesse=1.0)
            for c in centres:
                contour = [(c + C - w, 0)] + arc(c + C, w, na) + [(c + C + w, 0)]
                self.ebrasement(s, 'calcaire_arc', face, contour, contour, M - C, chanfrein=E, chanfrein2=E, finesse=1.1)
                p, q = R(c - w, 0, C - 0.7), R(c + w, 0, M + 0.7)
                self.passages.append({'salles': [s, s], 'rect': [round(v, 3) for v in (min(p[0], q[0]), max(p[0], q[0]), min(p[2], q[2]), max(p[2], q[2]))], 'axe': 'z' if k % 2 == 0 else 'x'})
            # le mur du fond, percé des portes des salles
            murs[k] = self.mur(s, 'chaux', T(-X, X), T(X, X), naiss, [cintre(a + X, PORTE[0] + E, PORTE[1]) for a in self.portes[k]], finesse=1.0)
            # la voûte en berceau, coupée d'onglet aux angles
            nv = 28
            t = [-math.pi / 2 + math.pi * i / nv for i in range(nv + 1)]
            d = [8.6 + r * math.sin(v) for v in t]
            y = [naiss + r * math.cos(v) for v in t]
            grille = [[R(-d[i], y[i], d[i]), R(d[i], y[i], d[i])] for i in range(nv + 1)]
            lm = [[(-d[i], r * (t[i] + math.pi / 2)), (d[i], r * (t[i] + math.pi / 2))] for i in range(nv + 1)]
            axe = R(0, naiss, 8.6)
            self.nappe(s, 'chaux_voute', grille, lambda p, k=k: sub((p[0], naiss, axe[2]) if k % 2 == 0 else (axe[0], naiss, p[2]), p), lm=lm, finesse=0.62)
            # arcs doubleaux, posés sur des corbeaux
            for a, l in ((-6.3, 0.30), (-3.6, 0.17), (-1.2, 0.17), (1.2, 0.17), (3.6, 0.17), (6.3, 0.30)):
                r2, nr = r - 0.10, 24
                tr = [-math.pi / 2 + math.pi * i / nr for i in range(nr + 1)]
                Q = lambda a, rr, v: R(a, naiss + rr * math.cos(v), 8.6 + rr * math.sin(v))
                dedans = lambda p, k=k: sub((p[0], naiss, axe[2]) if k % 2 == 0 else (axe[0], naiss, p[2]), p)
                debut = len(self.pans)
                self.nappe(s, 'calcaire_arc', [[Q(a - l, r2, v), Q(a + l, r2, v)] for v in tr], dedans, finesse=0.75)
                for c0 in (-1, 1):
                    cote = sub(R(c0, 0, 0), R(0, 0, 0))
                    self.nappe(s, 'calcaire_arc', [[Q(a + c0 * l, r2, v), Q(a + c0 * l, r + 0.01, v)] for v in tr], lambda p, cote=cote: cote, finesse=0.75, normales=lambda p, cote=cote: cote)
                for p in self.pans[debut:]:
                    p['doubleau'] = True      # aucune ombre nette là-haut : l'export en ôte le grain
                for d0, d1 in ((X - 0.15, X), (M, M + 0.15)):
                    self.pave(s, 'calcaire_arc', R(a - l - 0.02, naiss - 0.15, d0), R(a + l + 0.02, naiss, d1), objet=True, pas=0.15)
            # corniche et tuiles, au-dessus de la cour
            profil = [(0.0, 5.62), (0.045, 5.62), (0.055, 5.67), (0.10, 5.735), (0.165, 5.775), (0.18, 5.78), (0.18, 5.84), (0.26, 5.84)]
            self.nappe(s, 'calcaire_arc', [[R(-(C - p), yy, C - p), R(C - p, yy, C - p)] for p, yy in profil], lambda p: add(centre(p), HAUT, -4.0), plate=True, finesse=0.9)
            pas, onde = 0.0525, lambda a: 0.05 * math.cos(2 * math.pi * a / 0.21)
            n = round(2 * C / pas)
            rangs = [(0.31, 5.835, 0), (0.33, 5.875, 1)] + [(0.33 - dd, 5.875 + dd * 0.30 + e, 1) for dd, e in ((0.36, 0.012), (0.361, 0.028), (0.72, 0.012), (0.721, 0.028), (1.5, 0.0))]
            tuiles, plis = [], []
            for p, yy, o in rangs:
                tuiles.append([R(-C + j * pas, yy + onde(-C + j * pas) * (1 if o else 0.9), C - p) for j in range(n + 1)])
            cum = [0.0]
            for (p, yy, _), (p2, y2, _) in zip(rangs, rangs[1:]):
                cum.append(cum[-1] + math.hypot(p2 - p, y2 - yy))
            # une tuile par onde, d'un creux à l'autre, et un rang par marche du toit
            self.nappe(s, 'tuile', tuiles, lambda p: add(centre(p), HAUT, 6.0), lm=[[(j * pas, v) for j in range(n + 1)] for v in cum], finesse=0.9,
                       uv=[[(-C + j * pas + 0.105, v * 0.36) for j in range(n + 1)] for v in (0.0, 0.05, 0.99, 1.01, 1.99, 2.01, 4.2)])
            self.plan(s, 'chaux', R(-C, 5.80, C - 0.12), sub(R(1, 0, 0), R(0, 0, 0)), HAUT, [[(0, 0), (2 * C, 0), (2 * C, 0.14), (0, 0.14)]], finesse=0.6)
        self.cimaise(s, 'nord_gauche', murs[0], 0.9, 9.1)
        self.cimaise(s, 'nord_droite', murs[0], 12.1, 20.3)
        self.cimaise(s, 'est', murs[1], 5.6, 15.6)
        self.cimaise(s, 'sud_gauche', murs[2], 0.9, 9.1)
        self.cimaise(s, 'sud_droite', murs[2], 12.1, 20.3)
        self.cimaise(s, 'ouest', murs[3], 5.6, 15.6)
        self.murs_cloitre = murs
        self.cache(s, [(-1.6, -0.1, 11.15), (1.6, -0.1, 11.15), (1.6, 3.4, 11.15), (-1.6, 3.4, 11.15)])
        for k, a, texte, cible, cote in ((3, -8.6, 'Toulouse', 'toulouse', 1), (3, 8.6, 'Couvent', 'couvent', -1), (0, 0.0, 'Montagne', 'montagne', 1), (1, -8.6, 'La Garde', 'garde', 1), (1, 8.6, 'Messe', 'messe', -1)):
            self.titre(s, texte, murs[k], a + X + cote * (PORTE[0] + 0.62), 1.74, 0.155, cible)
        for k in range(4):      # une lanterne par travée, suspendue à la clé de la voûte
            R = cour(k)
            for a in centres:
                x, _, z = R(a, 0, 8.6)
                self.tour(s, 'noir', (x, 3.06, z), [(0.006, 0.02), (0.006, 2.24)], 6)
                self.tour(s, 'noir', (x, 3.02, z), [(0.0, 0.055), (0.03, 0.05), (0.095, 0.015), (0.095, 0.0), (0.0, 0.0)], 18)
                self.tour(s, 'noir', (x, 2.72, z), [(0.0, 0.012), (0.088, 0.012), (0.088, 0.0), (0.0, 0.0)], 18)
                self.lanternes.append({'salle': s, 'centre': (x, 2.732, z), 'rayon': 0.078, 'haut': 0.288})
                self.point(s, 'lanterne', (x, 2.875, z), 15, (1.0, 0.66, 0.34), 0.06)
        # le bassin : une eau noire presque au ras du sol, qu'on traverse sur des dalles
        for o, ex in (((-b, -0.09, -b), (1, 0, 0)), ((b, -0.09, b), (-1, 0, 0)), ((-b, -0.09, b), (0, 0, -1)), ((b, -0.09, -b), (0, 0, 1))):
            chant = self.plan(s, 'margelle', o, ex, HAUT, [[(0, 0), (2 * b, 0), (2 * b, 0.09), (0, 0.09)]], finesse=1.0)
            chant['uv'] = [((x + m - b) * 6 * dalle / (2 * m) if ex[0] else x * 6 * dalle / (2 * b), y + 0.4) for x, y in chant['lm']]      # les joints du dessus continuent
        self.eau = {'y': -0.035, 'demi': b}
        self.sol(s, 'eau', -b, b, -b, b, y=-0.035, finesse=1.0)
        pas = 2 * b / 6
        for i in range(6):
            z = -b + pas * (i + 0.5)
            self.pave(s, 'calcaire_arc', (-0.48, -0.09, z - 0.48), (0.48, 0.0, z + 0.48), sans='y', finesse=1.4)
        self.obstacle(-b, -0.48, -b, b, 0.14)
        self.obstacle(0.48, b, -b, b, 0.14)
        # l'arbre, dans une fosse de pierre au milieu de l'eau
        ax, az, h = 2.2, -1.5, 0.66
        self.arbre = [ax, az]
        for x0, x1, z0, z1 in ((-h, h, -h, -h + 0.12), (-h, h, h - 0.12, h), (-h, -h + 0.12, -h + 0.12, h - 0.12), (h - 0.12, h, -h + 0.12, h - 0.12)):
            self.pave(s, 'margelle_bloc', (ax + x0, -0.09, az + z0), (ax + x1, 0.075, az + z1), sans='y', finesse=1.2)
        self.sol(s, 'humus', ax - h + 0.12, ax + h - 0.12, az - h + 0.12, az + h - 0.12, y=0.045)
        self.olivier(s, ax, 0.03, az)
        self.bougainvillier(s)
        for x, z, graine in ((-1.2, -5.5, 1), (1.2, -5.5, 2), (-1.2, 5.5, 3), (1.2, 5.5, 4)):
            self.citronnier(s, x, z, graine)
        self.clocher(s)
        # le soleil vient du sud-sud-ouest, assez bas : les arches s'allongent dans la galerie nord
        az_, el = math.radians(25), math.radians(37)
        self.soleil(s, (-math.sin(az_) * math.cos(el), math.sin(el), math.cos(az_) * math.cos(el)), 6.2, (1.0, 0.885, 0.735), 0.53)

    def clocher(self, s):
        """Un clocher-mur à deux cloches au-dessus de l'aile nord, comme à La Garde."""
        z, e, bas, haut, demi = -8.4, 0.55, 6.0, 8.95, 1.5
        toit = lambda a: haut + 0.72 * (1 - abs(a - demi) / demi)
        baies = [(0.9, 0.39, 8.05, 7.05), (2.1, 0.39, 8.05, 7.05)]
        face = self.mur(s, 'pierre_taille', (-demi, z), (demi, z), 0, [cintre(c, w, n, bas=b) for c, w, n, b in baies], profil=toit, coupes=[demi], bas=bas, pied=False, finesse=1.1)
        for c, w, n, b in baies:
            contour = [(c - w, b)] + arc(c, w, n) + [(c + w, b)]
            self.ebrasement(s, 'pierre_taille', face, contour, contour, e, finesse=0.9)
            self.plan(s, 'pierre_taille', (-demi + c - w, b, z), (1, 0, 0), (0, 0, -1), [[(0, 0), (2 * w, 0), (2 * w, e), (0, e)]], finesse=0.8)
            x = -demi + c
            self.poutre(s, 'chene_noir', (x - w - 0.02, n + 0.13, z - e / 2), (x + w + 0.02, n + 0.13, z - e / 2), 0.13, 0.15, bouts=False)
            cloche = [(0.03, 0.0), (0.105, -0.015), (0.125, -0.06), (0.135, -0.20), (0.165, -0.33), (0.215, -0.42), (0.235, -0.45), (0.215, -0.452), (0.15, -0.40)]
            self.tour(s, 'bronze', (x, n + 0.05, z - e / 2), cloche, 22)
        for a in (-1, 1):
            self.plan(s, 'pierre_taille', (a * demi, bas, z if a > 0 else z - e), (0, 0, -a), HAUT, [[(0, 0), (e, 0), (e, haut - bas), (0, haut - bas)]], uv0=(0, bas), finesse=0.8)
            self.poutre(s, 'calcaire_arc', (a * (demi + 0.12), toit(0) + 0.0, z - e / 2), (0, toit(demi) + 0.055, z - e / 2), e + 0.14, 0.10, pas=0.4)

    def olivier(self, s, x, y, z):
        """Un olivier : un tronc noueux à trois brins, une couronne légère. Chaque feuille est vraie."""
        alea = random.Random(11)
        def tube(pts, rayons, cotes, tors=0.0):
            g, uv, a, file = [], [], (1, 0, 0), 0.0
            for i, (p, r) in enumerate(zip(pts, rayons)):
                axe = norm(sub(pts[min(i + 1, len(pts) - 1)], pts[max(i - 1, 0)]))
                a = norm(add(a, axe, -dot(a, axe)))      # le repère glisse le long de la branche, sans se retourner
                b = cross(axe, a)
                l = []
                file += math.dist(p, pts[i - 1]) if i else 0
                uv.append([(file, 6.28 * rayons[0] * j / cotes) for j in range(cotes + 1)])
                for j in range(cotes + 1):
                    t = 2 * math.pi * j / cotes + tors * i
                    k = r * (1 + (0.16 * math.sin(3 * t + i * 0.9) + 0.08 * math.sin(5 * t - i * 0.6) if cotes > 7 else 0))
                    l.append(add(add(p, a, k * math.cos(t)), b, k * math.sin(t)))
                g.append(l)
            milieu = lambda p: min(pts, key=lambda q: math.dist(p, q))
            self.nappe(s, 'ecorce', g, lambda p: sub(p, milieu(p)), uv=uv, objet=True, ferme=True)
        def rameau(p, d, r, long, niveau, brin=None):
            n = max(3, int(long / 0.13)) if niveau < 3 else 4
            pts, dirs, c = [p], [d], d
            for _ in range(n):
                c = norm(add(add(c, (alea.gauss(0, 1), alea.gauss(0, 0.8), alea.gauss(0, 1)), 0.17 if niveau < 2 else 0.14), HAUT, 0.06 if niveau < 4 else -0.02))
                pts.append(add(pts[-1], c, long / n))
                dirs.append(c)
            fin, brin = r * 0.52, brin or {'pts': [p], 'r': [r], 'cotes': (12, 9, 7, 5, 4, 3)[min(niveau, 5)], 'tors': 0.12 if niveau == 0 else 0}
            brin['pts'] += pts[1:]
            brin['r'] += [r + (fin - r) * i / n for i in range(1, n + 1)]
            if niveau >= 3:      # des feuilles par paires le long des jeunes pousses
                for i in range(1, n + 1):
                    for _ in range(3 if niveau == 3 else 5):
                        t = alea.random()
                        q = add(pts[i - 1], sub(pts[i], pts[i - 1]), t)
                        cote = norm(cross(dirs[i], (alea.gauss(0, 1), alea.gauss(0, 1), alea.gauss(0, 1))))
                        for k in (-1, 1):
                            axe = norm(add(add(tuple(k * v for v in cote), dirs[i], 0.75), (alea.gauss(0, 1), alea.gauss(0.1, 1), alea.gauss(0, 1)), 0.22))
                            large = norm(cross(axe, add((alea.gauss(0, 0.5), 1.0, alea.gauss(0, 0.5)), axe, 0)))
                            self.feuilles.append({'salle': s, 'p': q, 'axe': axe, 'cote': large, 'long': alea.uniform(0.055, 0.088), 'large': alea.uniform(0.0085, 0.0125)})
            if niveau >= 5:      # la pointe se referme
                tube(brin['pts'] + [add(pts[-1], dirs[-1], 0.012)], brin['r'] + [0.0003], brin['cotes'], brin['tors'])
                return
            enfants = (3, 3, 3, 3, 2)[niveau]
            base = alea.uniform(0, 6.28)
            for e in range(enfants):
                i = n if e == 0 else alea.randint(max(1, int(n * 0.45)), n)
                ouvre = alea.uniform(0.25, 0.5) if e == 0 else alea.uniform(0.6, 1.05)
                t = base + e * 2.4
                a = norm(cross(dirs[i], (0.2, 0.3, 1)))
                b = cross(dirs[i], a)
                nd = norm(add(add(tuple(math.cos(ouvre) * v for v in dirs[i]), a, math.sin(ouvre) * math.cos(t)), b, math.sin(ouvre) * math.sin(t)))
                rameau(pts[i], nd, fin if e == 0 else r * 0.44, long * alea.uniform(0.62, 0.8), niveau + 1, brin if e == 0 else None)
        # souche évasée puis trois brins
        tube([(x, y - 0.05, z), (x + 0.005, y + 0.03, z), (x + 0.01, y + 0.12, z), (x + 0.03, y + 0.30, z + 0.02), (x + 0.045, y + 0.48, z + 0.01), (x + 0.05, y + 0.60, z), (x + 0.05, y + 0.67, z), (x + 0.05, y + 0.69, z)],
             [0.33, 0.27, 0.215, 0.185, 0.17, 0.15, 0.09, 0.002], 16, 0.15)
        for d, r, l in (((-0.42, 0.95, 0.18), 0.105, 1.35), ((0.40, 1.0, -0.22), 0.115, 1.45), ((0.05, 1.0, 0.42), 0.085, 1.15)):
            rameau((x + 0.045, y + 0.52, z), norm(d), r, l, 0)

    def tige(self, s, pts, r0, r1, cotes=5, noueux=0.0):
        """Une tige ou une branche fine, le long de quelques points."""
        g, uv, n, file = [], [], len(pts) - 1, 0.0
        for i, p in enumerate(pts):
            axe = norm(sub(pts[min(i + 1, n)], pts[max(i - 1, 0)]))
            a = norm(cross(axe, (0.31, 0.12, 0.94)))
            b, r = cross(axe, a), (r0 + (r1 - r0) * i / n) * (1 + noueux * math.sin(i * 1.9 + r0 * 700))
            file += math.dist(p, pts[i - 1]) if i else 0
            R = [r * (1 + noueux * (0.9 * math.sin(6 * math.pi * j / cotes + i * 0.5) + 0.5 * math.sin(10 * math.pi * j / cotes - i * 0.8))) for j in range(cotes + 1)]
            g.append([add(add(p, a, R[j] * math.cos(2 * math.pi * j / cotes)), b, R[j] * math.sin(2 * math.pi * j / cotes)) for j in range(cotes + 1)])
            uv.append([(file, 6.28 * r0 * j / cotes) for j in range(cotes + 1)])
        self.nappe(s, 'ecorce', g, lambda p: sub(p, min(pts, key=lambda q: math.dist(p, q))), uv=uv, objet=True, ferme=True)

    def bougainvillier(self, s):
        """Un bougainvillier en fleur : il monte entre deux arches, au soleil, court sous la corniche et retombe en cascade."""
        alea, mur = random.Random(23), -6.0
        g3 = lambda k=1.0: (alea.gauss(0, k), alea.gauss(0, k), alea.gauss(0, k))
        def feuille(p, sens, genre, long, large):
            axe = norm(add(sens, g3(), 0.55))
            if p[2] + axe[2] * long < mur + 0.012:
                axe = norm((axe[0], axe[1], abs(axe[2]) + 0.15))
            cote = norm(cross(axe, norm((alea.gauss(0, 0.6), alea.gauss(0.2, 0.6), 1.0))))
            self.feuilles.append({'salle': s, 'p': p, 'axe': axe, 'cote': cote, 'long': long, 'large': large, 'genre': genre})
        def rameau(p, d, long, fleuri, bois):
            """Une pousse de l'année : elle part vers le soleil, puis son poids la courbe ; feuilles d'abord, fleurs au bout."""
            pas = 0.07
            n, pts, c = max(4, int(long / pas)), [p], d
            for i in range(n):
                c = norm(add(add(c, g3(), 0.12), HAUT, -0.05 - 0.26 * i / n))
                q = add(pts[-1], c, pas)
                if q[2] < mur + 0.04:
                    q, c = (q[0], q[1], mur + 0.04), norm((c[0], c[1], abs(c[2]) * 0.5 + 0.05))
                if q[1] > 5.50:
                    q, c = (q[0], 5.50, q[2]), norm((c[0], -0.15, c[2] + 0.2))
                pts.append(q)
            if bois:
                self.tige(s, pts[::3] + ([pts[-1]] if (len(pts) - 1) % 3 else []), 0.0055, 0.0025, 3)
            for i in range(1, n + 1):
                t, v = i / n, norm(sub(pts[i], pts[i - 1]))
                for _ in range(1 if t > 0.6 else 2):
                    cote = norm(cross(v, g3()))
                    feuille(add(pts[i], cote, 0.012), add(cote, v, 0.4), 1, alea.uniform(0.055, 0.088), alea.uniform(0.016, 0.024))
                if t > 1 - fleuri:
                    for _ in range(alea.choice((3, 4, 6, 7))):
                        cote = norm(add(g3(), (0, 0.1, 0.6)))
                        feuille(add(pts[i], cote, alea.uniform(0.01, 0.06)), cote, 2, alea.uniform(0.036, 0.054), alea.uniform(0.016, 0.0245))
            return pts
        def maitresse(points, r, serre=0.115):
            """Une vieille branche palissée, et ses pousses."""
            pts = []
            for (p, q) in zip(points, points[1:]):
                n = max(1, round(math.dist(p, q) / 0.1))
                pts += [add(p, sub(q, p), i / n) for i in range(n)]
            pts.append(points[-1])
            pts = [(x + 0.028 * math.sin(3.1 * i + r * 900), y + 0.028 * math.cos(2.3 * i), mur + d + 0.02 * math.sin(1.7 * i)) for i, (x, y, d) in enumerate(pts)]
            for _ in range(3):      # adoucie
                pts = [pts[0]] + [tuple((a[k] + 2 * b[k] + c[k]) / 4 for k in range(3)) for a, b, c in zip(pts, pts[1:], pts[2:])] + [pts[-1]]
            self.tige(s, pts[::2] + ([pts[-1]] if (len(pts) - 1) % 2 else []), r, r * 0.35, 8, 0.06)
            for i in range(4, len(pts)):
                t = i / len(pts)
                for _ in range(2 if t < 0.35 else 3):
                    e = norm((alea.gauss(0, 0.75), alea.gauss(0.25, 0.7), alea.uniform(0.15, 0.95)))
                    q = rameau(pts[i], e, alea.triangular(0.22, 1.15, 0.45), alea.uniform(0.45, 0.85), alea.random() < 0.45)
                    if alea.random() < 0.35:
                        k = alea.randint(2, len(q) - 2)
                        rameau(q[k], norm(add(sub(q[k], q[k - 1]), g3(0.05), 1.0)), alea.uniform(0.18, 0.42), 0.8, False)
        x = -3.6
        tronc = [(x + 0.04, 0.0, mur + 0.10), (x - 0.02, 0.5, mur + 0.07), (x + 0.03, 1.0, mur + 0.06), (x - 0.03, 1.6, mur + 0.06), (x + 0.02, 2.2, mur + 0.06), (x - 0.01, 2.8, mur + 0.06), (x + 0.02, 3.25, mur + 0.07)]
        def serrer(l):      # une courbe souple entre les points donnés
            for _ in range(3):
                l = [l[0]] + [q for a, b in zip(l, l[1:]) for q in (tuple(0.75 * u + 0.25 * v for u, v in zip(a, b)), tuple(0.25 * u + 0.75 * v for u, v in zip(a, b)))] + [l[-1]]
            return l
        self.tige(s, serrer(tronc), 0.050, 0.030, 13, 0.07)
        self.tige(s, serrer([add(p, (0.05 * math.cos(i * 1.7), 0, 0.03 + 0.02 * math.sin(i * 1.7))) for i, p in enumerate(tronc)]), 0.030, 0.018, 10, 0.07)
        for a, b in (((x - 0.36, -0.02, mur + 0.36), (x + 0.36, 0.075, mur + 0.46)), ((x - 0.36, -0.02, mur), (x - 0.26, 0.075, mur + 0.36)), ((x + 0.26, -0.02, mur), (x + 0.36, 0.075, mur + 0.36))):
            self.pave(s, 'margelle_bloc', a, b, sans='y', finesse=1.2)
        self.sol(s, 'humus', x - 0.26, x + 0.26, mur, mur + 0.36, y=0.045)
        maitresse([(x + 0.02, 3.2, 0.07), (-3.85, 3.85, 0.09), (-4.35, 4.55, 0.10), (-5.0, 5.0, 0.12), (-5.65, 5.15, 0.14)], 0.021)
        maitresse([(x + 0.02, 3.2, 0.07), (-3.5, 4.0, 0.08), (-3.25, 4.75, 0.09), (-2.6, 5.15, 0.11), (-1.8, 5.28, 0.12), (-0.95, 5.2, 0.14), (-0.45, 4.95, 0.16)], 0.022)
        maitresse([(x + 0.02, 3.2, 0.07), (-3.2, 3.75, 0.09), (-2.55, 4.2, 0.10), (-1.85, 4.42, 0.12), (-1.3, 4.3, 0.15)], 0.018)
        maitresse([(x, 3.2, 0.07), (-4.1, 3.55, 0.10), (-4.75, 3.95, 0.12), (-5.35, 4.05, 0.14)], 0.016)
        maitresse([(-3.5, 4.0, 0.08), (-3.85, 4.7, 0.10), (-4.0, 5.25, 0.12)], 0.013)

    def citronnier(self, s, x, z, graine):
        """Un citronnier en boule dans son grand pot de terre cuite."""
        alea = random.Random(graine)
        self.tour(s, 'terre_cuite', (x, 0.0, z), [(0.0, 0.0), (0.205, 0.0), (0.222, 0.02), (0.292, 0.42), (0.297, 0.47), (0.332, 0.475), (0.342, 0.50), (0.338, 0.555), (0.318, 0.570), (0.290, 0.560), (0.280, 0.515), (0.0, 0.515)], 34)
        self.tour(s, 'humus', (x, 0.0, z), [(0.0, 0.530), (0.279, 0.528)], 22)
        self.obstacle(x - 0.30, x + 0.30, z - 0.30, z + 0.30, 0.14)
        h, R = 1.52, 0.44
        tronc = [(x, 0.5, z), (x + alea.uniform(-0.015, 0.015), 0.78, z + 0.01), (x + 0.01, 1.05, z - 0.01), (x, 1.24, z)]
        self.tige(s, tronc, 0.027, 0.020, 8)
        bosses = [(norm((alea.gauss(0, 1), alea.gauss(0, 1), alea.gauss(0, 1))), alea.uniform(-0.05, 0.07)) for _ in range(9)]
        rayon = lambda d: R * (1 + sum(a * max(0.0, dot(d, b)) ** 4 for b, a in bosses))
        for k in range(7):
            a = k * 0.9 + graine
            d = norm((math.cos(a), 0.75 + 0.3 * math.sin(3 * a), math.sin(a)))
            self.tige(s, [tronc[-1], add(tronc[-1], d, 0.14), add((x, h, z), d, R * 0.72)], 0.012, 0.005, 5)
        for i in range(780):      # les feuilles, tournées vers la lumière, plus serrées au bord de la boule
            d = norm((alea.gauss(0, 1), alea.gauss(0, 1), alea.gauss(0, 1)))
            p = add((x, h, z), d, rayon(d) * alea.uniform(0.55, 1.0) ** 0.5)
            axe = norm(add(add(d, (alea.gauss(0, 1), alea.gauss(0, 1), alea.gauss(0, 1)), 0.55), HAUT, 0.15))
            cote = norm(cross(axe, norm(add(d, (alea.gauss(0, 1), 1.2, alea.gauss(0, 1)), 0.5))))
            self.feuilles.append({'salle': s, 'p': p, 'axe': axe, 'cote': cote, 'long': alea.uniform(0.070, 0.105), 'large': alea.uniform(0.016, 0.0235), 'genre': 3})
        for k in range(10):
            a, b = k * 2.4 + graine, alea.uniform(-0.55, 0.65)
            d = (math.cos(a) * math.sqrt(1 - b * b), b, math.sin(a) * math.sqrt(1 - b * b))
            c = add((x, h, z), d, rayon(d) * 0.97)
            self.tour(s, 'citron', (c[0], c[1] - 0.04, c[2]), [(0.0, 0.0), (0.007, 0.004), (0.022, 0.016), (0.031, 0.036), (0.028, 0.056), (0.014, 0.071), (0.0, 0.075)], 11)

    # ---------- Le porche : bas et sombre, avant la lumière ----------
    def porche(self):
        s, x0, x1, z0, z1, h = 'porche', -2.2, 2.2, 11.2, 16.0, 3.25
        self.rectangle(s, x0, x1, z0, z1)
        self.paver(self.sol(s, 'calcaire', x0, x1, z0, z1))
        self.paver(self.plafond(s, 'volige', x0, x1, z0, z1, h, finesse=0.8))
        nord = self.mur(s, 'chaux', (x0, z0), (x1, z0), h, [cintre(2.2, PORTE[0] + E, PORTE[1])])
        est = self.mur(s, 'chaux', (x1, z0), (x1, z1), h, [cintre(2.7, 0.78 + E, 1.62)])
        self.mur(s, 'chaux', (x1, z1), (x0, z1), h, [(1.05, 3.35, 0, 2.55)])
        ouest = self.mur(s, 'chaux', (x0, z1), (x0, z0), h)
        self.porte(s, nord, 2.2, force=1.0)
        # les vantaux de l'entrée, fermés : on est dedans
        for a, b in ((-1.15, -0.004), (0.004, 1.15)):
            self.pave(s, 'chene_noir', (a, 0.015, z1 + 0.10), (b, 2.55, z1 + 0.16), sans='xXyYZ', fil='y')
            for y in (0.28, 1.12, 2.22):      # traverses
                self.pave(s, 'chene_noir', (a + 0.05, y, z1 + 0.075), (b - 0.05, y + 0.13, z1 + 0.10), objet=True, pas=0.3)
            x = b - 0.10 if b < 0.5 else a + 0.10
            self.tour(s, 'bronze', (x, 1.06, z1 + 0.10), [(0.034, 0.0), (0.034, 0.008), (0.012, 0.012), (0.012, 0.035), (0.026, 0.05), (0.028, 0.062), (0.018, 0.074), (0.0, 0.077)], 18, axe=(0, 0, -1))
        self.pave(s, 'chene_noir', (-1.15, 0.0, z1 - 0.005), (1.15, 0.016, z1 + 0.13), sans='xXyZ', objet=True, pas=0.3)      # le seuil
        self.plan(s, 'noir', (1.3, -0.05, z1 + 0.17), (-1, 0, 0), HAUT, [[(0, 0), (2.6, 0), (2.6, 2.7), (0, 2.7)]], finesse=0.4)
        for o, ex, l, k in (((1.15, 0, z1), (0, 0, 1), 0.1, 2.55), ((-1.15, 0, z1 + 0.1), (0, 0, -1), 0.1, 2.55)):
            self.plan(s, 'chaux', o, ex, HAUT, [[(0, 0), (l, 0), (l, k), (0, k)]], finesse=0.8)
        self.plan(s, 'chaux', (-1.15, 2.55, z1), (1, 0, 0), (0, 0, 1), [[(0, 0), (2.3, 0), (2.3, 0.1), (0, 0.1)]], finesse=0.6)
        self.aire(s, 'plafonnier', (0, h - 0.05, 13.9), (0, -1, 0), (0, 0, 1), 2.6, 0.25, 9, (1.0, 0.84, 0.64))
        self.titre(s, 'Thomas Soleil', ouest, 2.55, 1.98, 0.34)
        self.titre(s, 'Voici ma galerie photo\u00a0!\nCette partie du site est plus un amusement\u00a0:\nvous pouvez regarder mes photos, chercher\ntous les easter eggs qui s’y cachent, et même\nacheter un tirage si vous le voulez.', ouest, 2.55, 1.32, 0.088, style='texte')
        self.spot(s, 'nom', (-0.35, h - 0.12, 13.45), (x0, 1.62, 13.45), 0.72, 46, (1.0, 0.89, 0.74), 1.0, 0.10)
        self.titre(s, 'Tirages', est, 1.35, 1.74, 0.13, 'salon')

    # ---------- Toulouse : la brique et le soleil du soir ----------
    def toulouse(self):
        s, x0, x1, z0, z1, h, m = 'toulouse', -20.0, -11.2, 4.4, 12.8, 4.0, 'badigeon'
        self.rectangle(s, x0, x1, z0, z1)
        self.paver(self.sol(s, 'briquette', x0, x1, z0, z1, finesse=1.5))
        self.plafond(s, 'platre', x0, x1, z0, z1, h)
        for i in range(15):
            x = x0 + 0.45 + i * (x1 - x0 - 0.9) / 14
            self.pave(s, 'chene', (x - 0.045, h - 0.20, z0), (x + 0.045, h, z1), sans='YzZ', finesse=0.6, fil='z')
        est = self.mur(s, m, (x1, z0), (x1, z1), h, [cintre(4.2, PORTE[0] + E, PORTE[1])])
        nord = self.mur(s, m, (x0, z0), (x1, z0), h)
        sud = self.mur(s, m, (x1, z1), (x0, z1), h)
        self.cimaise(s, 'nord', nord, 1.0, 8.4)
        self.cimaise(s, 'sud', sud, 0.4, 7.8)
        self.porte(s, est, 4.2)
        # deux claustras : des briques posées en damier, le soleil passe entre elles
        bas, haut = 0.36, 3.312
        panneaux = [(0.45, 2.05), (6.35, 7.95)]
        ouest = self.mur(s, 'brique', (x0, z1), (x0, z0), h, [(a0, a1, bas, haut) for a0, a1 in panneaux])
        self.cimaise(s, 'ouest', ouest, 2.2, 6.2)
        prof, hb, pas, lb, vide = 0.45, 0.060, 0.072, 0.22, 0.125
        for a0, a1 in panneaux:
            za, zb = z1 - a0, z1 - a1
            H = haut - bas
            self.plan(s, 'brique', (x0, bas, za), (-1, 0, 0), HAUT, [[(0, 0), (prof, 0), (prof, H), (0, H)]], uv0=(0, bas))      # les rangs du mur continuent
            self.plan(s, 'brique', (x0 - prof, bas, zb), (1, 0, 0), HAUT, [[(0, 0), (prof, 0), (prof, H), (0, H)]], uv0=(0, bas))
            self.plan(s, 'brique', (x0 - prof, haut, zb), (1, 0, 0), (0, 0, 1), [[(0, 0), (prof, 0), (prof, za - zb), (0, za - zb)]])
            self.plan(s, 'brique', (x0 - prof, bas, za), (1, 0, 0), (0, 0, -1), [[(0, 0), (prof, 0), (prof, za - zb), (0, za - zb)]])
            for i in range(round(H / pas)):
                y, z = bas + i * pas + (pas - hb) / 2, zb - (lb + vide) * (0.5 if i % 2 else 0) - 0.05
                while z < za:
                    c0, c1 = max(z, zb), min(z + lb, za)
                    if c1 - c0 > 0.02:
                        self.pave(s, 'brique_seule', (x0 - 0.17, y, c0), (x0 - 0.06, y + hb, c1), objet=True)
                    z += lb + vide
            g = x0 - prof - 0.05
            self.lueur(s, [(g, bas - 0.3, za + 0.4), (g, bas - 0.3, zb - 0.4), (g, haut + 0.3, zb - 0.4), (g, haut + 0.3, za + 0.4)], [6.5, 4.3, 2.4], [5.0, 4.0, 2.9])
            self.aire(s, 'claustra', (x0 - 0.40, (bas + haut) / 2, (za + zb) / 2), (1, -0.12, 0), HAUT, za - zb - 0.05, H - 0.05, 75, (1.0, 0.82, 0.60))
        el = math.radians(21)
        self.soleil(s, (-math.cos(el), math.sin(el), 0.035), 24, (1.0, 0.72, 0.43), 0.32)
        self.aire(s, 'plafonnier', ((x0 + x1) / 2, h - 0.22, (z0 + z1) / 2), (0, -1, 0), (0, 0, 1), 7.4, 6.6, 20, (1.0, 0.88, 0.74))
        self.banc(s, -15.9, 8.6, 2.0, 'z', 'noyer')

    # ---------- Couvent : un berceau blanc et trois lancettes ----------
    def couvent(self):
        s, x0, x1, z0, z1, m = 'couvent', -24.6, -11.2, -11.7, -5.5, 'chaux_couvent'
        self.rectangle(s, x0, x1, z0, z1)
        naiss, fleche = 3.0, 2.15
        demi, zc = (z1 - z0) / 2, (z0 + z1) / 2
        r = (demi ** 2 + fleche ** 2) / (2 * fleche)
        yc = naiss + fleche - r
        nv, t1 = 48, math.asin(demi / r)
        arc_v = [(zc + r * math.sin(t), yc + r * math.cos(t)) for t in (-t1 + 2 * t1 * i / nv for i in range(nv + 1))]
        voute = brisee(arc_v)
        self.paver(self.sol(s, 'dalles_couvent', x0, x1, z0, z1, finesse=1.3), v=(0.365, z1 - z0 - 0.73, 9))      # d'une banquette à l'autre
        nord = self.mur(s, m, (x0, z0), (x1, z0), naiss)
        sud = self.mur(s, m, (x1, z1), (x0, z1), naiss)
        self.cimaise(s, 'nord', nord, 0.5, 12.7)
        self.cimaise(s, 'sud', sud, 0.7, 12.9)
        for z, d in ((z0, 1), (z1, -1)):      # bandeau à la naissance de la voûte, banquette au pied des murs
            self.pave(s, 'calcaire_arc', (x0, naiss - 0.05, z), (x1, naiss + 0.035, z + d * 0.055), sans='xX' + ('z' if d > 0 else 'Z'), finesse=1.0)
            self.pave(s, 'calcaire_arc', (x0, 0.40, z), (x1 - 1.5, 0.46, z + d * 0.40), sans='x' + ('z' if d > 0 else 'Z'), finesse=1.1)
            self.pave(s, m, (x0, 0.0, z), (x1 - 1.52, 0.40, z + d * 0.365), sans='xyY' + ('z' if d > 0 else 'Z'), finesse=1.0)
            self.obstacle(x0, x1 - 1.5, min(z, z + d * 0.40), max(z, z + d * 0.40), 0.22)
        coupes = [z - z0 for z, _ in arc_v]
        est = self.mur(s, m, (x1, z0), (x1, z1), 0, [cintre(demi, PORTE[0] + E, PORTE[1])], profil=lambda a: voute(z0 + a), coupes=coupes)
        self.cimaise(s, 'est_gauche', est, 0.1, 1.9)
        self.cimaise(s, 'est_droite', est, 4.3, 6.1)
        self.porte(s, est, demi)
        # lancettes : larges dans la salle, étroites dehors ; la lumière glisse sur l'ébrasement
        prof, baies = 1.0, [(demi - 1.42, 0.45, 3.60, 2.86), (demi, 0.54, 4.12, 2.86), (demi + 1.42, 0.45, 3.60, 2.86)]
        fond = self.mur(s, m, (x0, z1), (x0, z0), 0, [cintre(c, w + 0.012, n, bas=b) for c, w, n, b in baies], profil=lambda a: voute(z1 - a), coupes=[z1 - z for z, _ in arc_v])
        self.cimaise(s, 'fond', fond, 0, 6.2)
        o, ex, n = fond
        P = lambda a, y, d: add(add(add(o, ex, a), HAUT, y), n, -d)
        for c, w, na, bas in baies:
            w2, bas2, na2 = w * 0.70, bas + 0.26, na + 0.04
            contour = [(c - w, bas)] + arc(c, w, na) + [(c + w, bas)]
            dehors = [(c - w2, bas2)] + arc(c, w2, na2) + [(c + w2, bas2)]
            self.ebrasement(s, m, fond, contour, dehors, prof, chanfrein=0.012, finesse=1.2)
            self.nappe(s, 'calcaire_arc', [[P(c - w - 0.012, bas, 0), P(c + w + 0.012, bas, 0)], [P(c - w2, bas2, prof), P(c + w2, bas2, prof)]], lambda p: HAUT, finesse=1.2)
            vitre = [P(a, y, prof) for a, y in dehors]
            self.lueur(s, vitre, [3.4, 3.35, 3.2], [4.6, 4.7, 4.8])
            for y in (bas2 + 0.36, bas2 + 0.72):      # fers de la vitre
                self.pave(s, 'noir', P(c - w2, y - 0.008, prof - 0.03), P(c + w2, y + 0.008, prof - 0.05), objet=True)
            self.pave(s, 'noir', P(c - 0.008, bas2, prof - 0.03), P(c + 0.008, na2 + w2, prof - 0.05), objet=True)
            h2 = na2 + w2 * 0.7 - bas2
            self.aire(s, 'lancette', P(c, bas2 + h2 / 2, prof - 0.06), add(n, HAUT, -0.35), HAUT, 2 * w2, h2, 95 * w2 * h2 / 0.25, (0.95, 0.975, 1.0), 150)
            self.faisceaux.append({'salle': s, 'centre': P(c, (bas2 + na2 + w2) / 2, prof), 'u': [0, 0, w2], 'v': [0, (na2 + w2 - bas2) / 2, 0], 'forme': 'arche', 'force': 0.10, 'soleil': s, 'teinte': [1.0, 0.95, 0.86]})
        el = math.radians(27)
        self.soleil(s, (-math.cos(el), math.sin(el), 0.085), 22, (1.0, 0.91, 0.77), 0.8)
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
        self.pan(s, 'chaux_berceau', sommets, faces, lm, normales=normales, finesse=0.7)
        self.aire(s, 'plafonnier', ((x0 + x1) / 2 + 1, 4.5, zc), (0, -1, 0), (0, 0, 1), 9.5, 1.6, 9, (1.0, 0.93, 0.84))
        for z, d in ((z0, -1), (z1, 1)):      # cachée sur le bandeau : elle monte sur la voûte
            self.aire(s, 'corniche', ((x0 + x1) / 2, naiss + 0.07, z - d * 0.10), (0, 1, -d * 0.55), (1, 0, 0), 0.05, 12.6, 9, (1.0, 0.86, 0.68), 150)

    # ---------- Montagne : un belvédère de chêne ----------
    def montagne(self):
        s, x0, x1, z0, z1, h, m = 'montagne', -11.0, 11.0, -18.6, -11.2, 4.1, 'chaux_froide'
        self.rectangle(s, x0, x1, z0, z1)
        self.paver(self.sol(s, 'chene_sol', x0, x1, z0, z1, finesse=1.2))
        X, bas, haut, prof = 3.75, 0.30, 3.40, 0.62
        nord = self.mur(s, m, (x0, z0), (x1, z0), h, [(-x0 - X, -x0 + X, bas, haut)])
        sud = self.mur(s, m, (x1, z1), (x0, z1), h, [cintre(11.0, PORTE[0] + E, PORTE[1])])
        self.mur(s, m, (x1, z0), (x1, z1), h, nom='est')
        self.mur(s, m, (x0, z1), (x0, z0), h, nom='ouest')
        self.cimaise(s, 'nord_gauche', nord, 0.35, 6.9)
        self.cimaise(s, 'nord_droite', nord, 15.1, 21.65)
        self.cimaise(s, 'sud_gauche', sud, 0.4, 9.4)
        self.cimaise(s, 'sud_droite', sud, 12.6, 21.6)
        self.porte(s, sud, 11.0)
        # la baie : un cadre de chêne, large appui où s'asseoir
        g = z0 - prof
        for o, ex in (((-X, bas, z0), (0, 0, -1)), ((X, bas, g), (0, 0, 1))):
            p = self.plan(s, 'chene', o, ex, HAUT, [[(0, 0), (prof, 0), (prof, haut - bas), (0, haut - bas)]])
            p['uv'] = [(v, u) for u, v in p['uv']]
        self.plan(s, 'chene', (-X, haut, g), (1, 0, 0), (0, 0, 1), [[(0, 0), (2 * X, 0), (2 * X, prof), (0, prof)]])
        self.plan(s, 'chene', (-X, bas, z0), (1, 0, 0), (0, 0, -1), [[(0, 0), (2 * X, 0), (2 * X, prof), (0, prof)]])
        for x in (-X + 0.02, -1.25, 1.25, X - 0.02):
            self.pave(s, 'noir', (x - 0.02, bas, g), (x + 0.02, haut, g + 0.07), objet=True, pas=0.6)
        for y in (bas + 0.02, haut - 0.02):
            self.pave(s, 'noir', (-X, y - 0.02, g), (X, y + 0.02, g + 0.07), objet=True, pas=0.6)
        self.aire(s, 'baie', (0, (bas + haut) / 2, g + 0.09), (0, -0.12, 1), HAUT, 2 * X, haut - bas, 620, (0.86, 0.93, 1.0))
        self.vue = {'x': [-X, X], 'fenetre': [bas, haut], 'z': g - 0.03, 'centre': [0, -14.9], 'rayon': 60, 'arc': 2.7, 'y': [-52, 36]}
        el = math.radians(31)
        self.soleil(s, (-0.42 * math.cos(el), math.sin(el), -0.907 * math.cos(el)), 9, (1.0, 0.90, 0.76), 0.6)
        # plafond de mélèze et ses solives, qui filent vers la baie
        self.paver(self.plafond(s, 'meleze', x0, x1, z0, z1, h, finesse=0.7))
        for i in range(19):
            x = x0 + 0.55 + i * (x1 - x0 - 1.1) / 18
            self.pave(s, 'chene', (x - 0.04, h - 0.24, z0), (x + 0.04, h, z1), sans='YzZ', finesse=0.6, fil='z')
        self.aire(s, 'plafonnier', (0, h - 0.26, (z0 + z1) / 2), (0, -1, 0), (0, 0, 1), 20, 5.6, 34, (1.0, 0.91, 0.79))
        self.banc(s, 0, -15.1, 2.6, 'x', 'noyer')

    # ---------- La Garde : un seul rai de soleil ----------
    def garde(self):
        s, x0, x1, z0, z1, h, faite, m = 'garde', 11.2, 24.6, -11.7, -5.5, 3.7, 6.15, 'ocre'
        self.rectangle(s, x0, x1, z0, z1)
        demi, zc = (z1 - z0) / 2, (z0 + z1) / 2
        self.paver(self.sol(s, 'dalles_garde', x0, x1, z0, z1, finesse=1.3))
        pignon = lambda a: h + (faite - h) * (1 - abs(a - demi) / demi)
        ouest = self.mur(s, m, (x0, z1), (x0, z0), 0, [cintre(demi, PORTE[0] + E, PORTE[1])], profil=pignon, coupes=[demi])
        self.mur(s, m, (x1, z0), (x1, z1), 0, profil=pignon, coupes=[demi], nom='est')
        nord = self.mur(s, m, (x0, z0), (x1, z0), h)
        sud = self.mur(s, m, (x1, z1), (x0, z1), h)
        self.cimaise(s, 'nord', nord, 0.7, 12.5)
        self.cimaise(s, 'sud', sud, 0.9, 12.7)
        self.cimaise(s, 'ouest_gauche', ouest, 0.1, 1.9)
        self.cimaise(s, 'ouest_droite', ouest, 4.3, 6.1)
        self.porte(s, ouest, demi, force=0.20)
        # la charpente : fermes, pannes et voliges, comme celle de sa chapelle
        long, pente = x1 - x0, math.hypot(demi, faite - h)
        u = ((faite - h) / pente, demi / pente)
        fx0, fx1, f0, f1 = 20.75, 21.95, 1.05, 2.25      # la lucarne, dans le versant sud : le long de x, puis le long de la pente
        morceaux = [[(0, 0), (long, 0), (long, f0), (0, f0)], [(0, f1), (long, f1), (long, pente), (0, pente)], [(0, f0), (x1 - fx1, f0), (x1 - fx1, f1), (0, f1)], [(x1 - fx0, f0), (long, f0), (long, f1), (x1 - fx0, f1)]]
        monte = (0, u[0], -u[1])
        self.paver(self.plan(s, 'volige', (x1, h, z1), (-1, 0, 0), monte, morceaux, finesse=0.8))
        self.paver(self.plan(s, 'volige', (x0, h, z0), (1, 0, 0), (0, u[0], u[1]), [[(0, 0), (long, 0), (long, pente), (0, pente)]], finesse=0.8))
        S = lambda x, t, d=0.0: add(add((x, h, z1), monte, t), (0, u[1], u[0]), d)      # un point du versant sud, d au-dehors
        ep = 0.42
        for a, b in (((fx0, f0), (fx0, f1)), ((fx1, f1), (fx1, f0)), ((fx0, f1), (fx1, f1)), ((fx1, f0), (fx0, f0))):
            milieu = S((fx0 + fx1) / 2, (f0 + f1) / 2, ep / 2)
            self.nappe(s, 'chaux_couvent', [[S(*a), S(*b)], [S(*a, ep), S(*b, ep)]], lambda p: sub(milieu, p), finesse=1.0)
        self.lueur(s, [S(fx0, f0, ep), S(fx1, f0, ep), S(fx1, f1, ep), S(fx0, f1, ep)], [6.0, 5.7, 5.2], [7.5, 7.2, 6.6])
        self.pave(s, 'noir', add(S((fx0 + fx1) / 2 - 0.012, f0, ep - 0.03), (0, 0, 0)), add(S((fx0 + fx1) / 2 + 0.012, f0, ep - 0.03), (0, 0.001, 0)), objet=True)
        fermes = self.fermes = [13.35, 15.7, 18.05, 20.4, 22.75]
        for x in fermes:
            self.poutre(s, 'chene_noir', (x, h + 0.10, z0), (x, h + 0.10, z1), 0.19, 0.24)
            self.poutre(s, 'chene_noir', (x, h + 0.20, zc), (x, faite - 0.10, zc), 0.15, 0.15, dessus=(1, 0, 0))
            for d in (-1, 1):
                self.poutre(s, 'chene_noir', (x, h + 0.10, zc + d * 2.80), (x, faite - 0.18, zc + d * 0.04), 0.15, 0.19)
                self.poutre(s, 'chene_noir', (x, h + 0.42, zc + d * 0.06), (x, h + 1.32, zc + d * 1.22), 0.11, 0.12)
        for t in (0.42, 0.74):
            for d in (-1, 1):
                y, z = h + (faite - h) * t - 0.135, zc + d * demi * (1 - t)
                self.poutre(s, 'chene_noir', (x0, y, z), (x1, y, z), 0.12, 0.14, bouts=False, pas=0.5)
        self.poutre(s, 'chene_noir', (x0, faite - 0.155, zc), (x1, faite - 0.155, zc), 0.13, 0.17, bouts=False, pas=0.5)
        # le soleil descend de droite à gauche, comme dans sa photo, et se pose au sol
        el, az = math.radians(52), math.radians(24)
        self.soleil(s, (math.cos(el) * math.sin(az), math.sin(el), math.cos(el) * math.cos(az)), 26, (1.0, 0.86, 0.66), 0.7)
        self.faisceaux.append({'salle': s, 'centre': S((fx0 + fx1) / 2, (f0 + f1) / 2, ep), 'u': [(fx1 - fx0) / 2, 0, 0], 'v': [v * (f1 - f0) / 2 for v in monte], 'forme': 'rect', 'force': 0.30, 'soleil': s, 'teinte': [1.0, 0.82, 0.60], 'poussiere': 110})
        self.aire(s, 'lucarne', S((fx0 + fx1) / 2, (f0 + f1) / 2, ep - 0.05), (0, -u[1], -u[0]), monte, fx1 - fx0, f1 - f0, 42, (0.90, 0.95, 1.0))
        self.aire(s, 'ambiance', ((x0 + x1) / 2, h + 0.35, zc), (0, -1, 0), (0, 0, 1), 11, 3.0, 26, (1.0, 0.82, 0.60))
        self.banc(s, 17.4, zc, 1.8, 'z', 'noyer')

    # ---------- Messe : une rotonde à caissons, la clarté du ciel sous l'oculus ----------
    def messe(self):
        s, ap, h, m = 'messe', 4.4, 3.72, 'stuc'
        cx, cz = 11.2 + ap, 8.6
        R = ap / math.cos(math.pi / 8)
        coin = lambda k, rayon=R: (cx + rayon * math.cos(math.pi / 8 + k * math.pi / 4), cz + rayon * math.sin(math.pi / 8 + k * math.pi / 4))
        pts = [coin(k) for k in range(8)]
        self.zone(s, pts)
        cote = math.dist(pts[0], pts[1])
        self.paver(self.plan(s, 'marbre', (cx, 0, cz), (1, 0, 0), (0, 0, -1), [[(x - cx, -(z - cz)) for x, z in pts][::-1]], finesse=1.3))      # onze carreaux d'un mur à l'autre, un au milieu
        noms = {0: 'sud_est', 1: 'sud', 2: 'sud_ouest', 3: 'ouest', 4: 'nord_ouest', 5: 'nord', 6: 'nord_est', 7: 'est'}
        murs = {}
        for k, nom in noms.items():
            trou = [cintre(cote / 2, PORTE[0] + E, PORTE[1])] if nom == 'ouest' else []
            murs[nom] = self.mur(s, m, pts[k], pts[(k + 1) % 8], h, trou, nom=None if trou else nom)
        self.porte(s, murs['ouest'], cote / 2, force=0.22)
        # l'entablement passe de l'octogone au cercle
        rc, y0, pas = 3.92, 4.0, 10
        bord = [(pts[k][0] + (pts[(k + 1) % 8][0] - pts[k][0]) * i / pas, pts[k][1] + (pts[(k + 1) % 8][1] - pts[k][1]) * i / pas) for k in (3, 4, 5, 6, 7, 0, 1, 2) for i in range(pas)]
        angles = [math.atan2(z - cz, x - cx) for x, z in bord]
        rond = lambda a, r: (cx + r * math.cos(a), cz + r * math.sin(a))
        n = len(bord)
        for k in range(8):      # corniche de pierre en haut des murs
            for (d0, ya), (d1, yb) in zip(((0.0, h - 0.16), (0.05, h - 0.16), (0.05, h - 0.10), (0.12, h - 0.04)), ((0.05, h - 0.16), (0.05, h - 0.10), (0.12, h - 0.04), (0.12, h))):
                a, b, c, d = coin(k, R - d0), coin(k + 1, R - d0), coin(k + 1, R - d1), coin(k, R - d1)
                self.nappe(s, 'coupole', [[(a[0], ya, a[1]), (b[0], ya, b[1])], [(d[0], yb, d[1]), (c[0], yb, c[1])]], lambda p: (cx - p[0], -3.0 if d1 != d0 else 0, cz - p[2]), finesse=1.2)
        morceaux = []
        for i in range(n):
            k = (i + 1) % n
            morceaux.append([(x - cx, z - cz) for x, z in (bord[i], bord[k], rond(angles[k], rc - 0.008), rond(angles[i], rc - 0.008))])      # il passe sous le tambour : leurs cercles n'ont pas les mêmes côtés
        self.plan(s, 'coupole', (cx, h, cz), (1, 0, 0), (0, 0, 1), morceaux, finesse=0.8)
        tours = [2 * math.pi * i / 60 for i in range(61)]
        self.nappe(s, 'coupole', [[(rond(a, rc)[0], yy, rond(a, rc)[1]) for a in tours] for yy in (h, y0)], lambda p: (cx - p[0], 0, cz - p[2]), ferme=True, finesse=0.8)
        # la coupole : 5 rangs de 20 caissons, puis le puits de l'oculus
        for i in range(24):
            a, b = 2 * math.pi * i / 24, 2 * math.pi * (i + 1) / 24
            self.cache(s, [(rond(t, r)[0], y0 + 1.44, rond(t, r)[1]) for t, r in ((a, 3.90), (b, 3.90), (b, 6.6), (a, 6.6))])
        n_, rangs = 20, [math.radians(v) for v in (4, 19.5, 34, 47, 58, 67)]
        ro = 0.86
        fin = math.acos(ro / rc)
        Q = lambda t, f, e=0.0: (cx + (rc + e) * math.cos(f) * math.cos(t), y0 + (rc + e) * math.sin(f), cz + (rc + e) * math.cos(f) * math.sin(t))
        vers = lambda p: (cx - p[0], y0 - p[1], cz - p[2])
        S, F, N, L = [], [], [], []
        def quad(pts3, lms, plat):
            k = norm(cross(sub(pts3[2], pts3[0]), sub(pts3[3], pts3[1])))
            c = tuple(sum(p[i] for p in pts3) / 4 for i in range(3))
            if dot(k, vers(c)) < 0 and plat is None:
                k = tuple(-v for v in k)
            nn = [k] * 4 if plat is None else [norm(vers(p)) for p in pts3]
            b = len(S)
            S.extend(pts3); N.extend(nn); L.extend(lms)
            for t in ((b, b + 1, b + 2), (b, b + 2, b + 3)):
                g = cross(sub(S[t[1]], S[t[0]]), sub(S[t[2]], S[t[0]]))
                if dot(g, g) > 1e-16:
                    F.append(t if dot(g, nn[0]) >= 0 else (t[0], t[2], t[1]))
        # niveaux d'un caisson : (part de la case, profondeur, part de la case dans la carte de lumière, facette plate ?)
        niveaux = [(1.0, 0.0, 1.0), (0.80, 0.0, 0.84), (0.79, 0.09, 0.70), (0.60, 0.09, 0.52), (0.59, 0.17, 0.40), (0.0, 0.17, 0.0)]
        seg = 3
        for a, b in zip(rangs, rangs[1:]):
            for j in range(n_):
                t0, t1 = 2 * math.pi * j / n_, 2 * math.pi * (j + 1) / n_
                tm, fm, dt, df = (t0 + t1) / 2, (a + b) / 2, (t1 - t0) / 2, (b - a) / 2
                P = lambda u, v, e: Q(tm + dt * u, fm + df * v, e)
                Lm = lambda u, v: ((tm + dt * u) * rc * 0.86, (fm + df * v) * rc)
                for (k0, e0, l0), (k1, e1, l1) in zip(niveaux, niveaux[1:]):
                    for ax in range(4):
                        for i in range(seg):
                            q0, q1 = -1 + 2 * i / seg, -1 + 2 * (i + 1) / seg
                            f = [lambda q, k: (q * k, -k), lambda q, k: (k, q * k), lambda q, k: (-q * k, k), lambda q, k: (-k, -q * k)][ax]
                            quad([P(*f(q0, k0), e0), P(*f(q1, k0), e0), P(*f(q1, k1), e1), P(*f(q0, k1), e1)], [Lm(*f(q0, l0)), Lm(*f(q1, l0)), Lm(*f(q1, l1)), Lm(*f(q0, l1))], None if e0 != e1 else True)
        self.pan(s, 'coupole', S, F, L, normales=N, finesse=1.0)
        for f0, f1, k in ((0.0, rangs[0], 1), (rangs[-1], fin, 3)):      # les bandeaux lisses, en bas et autour de l'oculus
            self.nappe(s, 'coupole', [[Q(t, f0 + (f1 - f0) * i / k) for t in tours] for i in range(k + 1)], vers, ferme=True, finesse=0.9)
        yo = y0 + rc * math.sin(fin)
        self.nappe(s, 'platre', [[(rond(a, ro)[0], yy, rond(a, ro)[1]) for a in tours] for yy in (yo, yo + 0.45)], lambda p: (cx - p[0], 0, cz - p[2]), ferme=True, finesse=0.8)
        self.lueur(s, [(rond(a, ro)[0], yo + 0.45, rond(a, ro)[1]) for a in tours[:-1:2]], [8.0, 7.9, 7.6])
        self.aire(s, 'oculus', (cx, yo + 0.42, cz), (0, -1, 0), (0, 0, 1), 1.45, 1.45, 210, (0.97, 0.98, 1.0))
        self.aire(s, 'corniche', (cx, h + 0.06, cz), (0, 1, 0), (0, 0, 1), 5.4, 5.4, 62, (1.0, 0.80, 0.56))
        # pas de soleil ici : Thomas ne veut ni rayon ni tache de lumière au sol, seulement la clarté douce du ciel

    # ---------- « Chez vous » : un tirage à sa vraie taille ----------
    def salon(self):
        s, x0, x1, z0, z1, h, m, porte = 'salon', 2.9, 9.4, 11.3, 16.5, 2.85, 'mur_salon', 16.5 - 13.9
        self.rectangle(s, x0, x1, z0, z1)
        self.paver(self.sol(s, 'parquet', x0, x1, z0, z1, finesse=1.2))
        # la corniche, peinte, fait tout le tour, comme la plinthe : on se promène dans cette pièce ; murs et plafond s'arrêtent à son bord
        corniche = [(0, h - 0.105), (0.030, h - 0.105), (0.030, h - 0.070), (0.062, h - 0.070), (0.062, h - 0.035), (0.100, h - 0.035), (0.100, h)]
        (_, haut_mur), (d, _) = corniche[0], corniche[-1]
        self.moulure(s, 'platre', x0, x1, z0, z1, corniche)
        self.moulure(s, 'platre', x0, x1, z0, z1, [(0.016, 0.004), (0.016, 0.115), (0, 0.115)], {'ouest': (porte - 0.78 - E, porte + 0.78 + E)})
        self.plafond(s, 'platre', x0 + d, x1 - d, z0 + d, z1 - d, h)
        ouest = self.mur(s, m, (x0, z1), (x0, z0), haut_mur, [cintre(porte, 0.78 + E, 1.62)])
        self.mur(s, m, (x1, z0), (x1, z1), haut_mur, finesse=1.3)      # le mur du tirage
        self.mur(s, m, (x0, z0), (x1, z0), haut_mur)
        f0, f1, bas, haut, prof = 5.3, 7.7, 0.12, 2.45, 0.34      # la porte-fenêtre
        self.mur(s, m, (x1, z1), (x0, z1), haut_mur, [(x1 - f1, x1 - f0, bas, haut)])
        self.porte(s, ouest, porte, 0.78, 1.62, prof=0.7, vers='porche', force=0.18, sol='parquet')
        for o, ex in (((f1, bas, z1), (0, 0, 1)), ((f0, bas, z1 + prof), (0, 0, -1))):
            self.plan(s, m, o, ex, HAUT, [[(0, 0), (prof, 0), (prof, haut - bas), (0, haut - bas)]])
        self.plan(s, m, (f0, haut, z1), (1, 0, 0), (0, 0, 1), [[(0, 0), (f1 - f0, 0), (f1 - f0, prof), (0, prof)]])
        self.plan(s, 'chene', (f0, bas, z1 + prof), (1, 0, 0), (0, 0, -1), [[(0, 0), (f1 - f0, 0), (f1 - f0, prof), (0, prof)]])
        g = z1 + prof
        self.lueur(s, [(f1, bas, g), (f0, bas, g), (f0, haut, g), (f1, haut, g)], [2.6, 2.75, 2.5], [4.2, 4.5, 4.8])
        for x in (f0 + 0.025, (f0 + f1) / 2, f1 - 0.025):
            self.pave(s, 'platre', (x - 0.025, bas, g - 0.06), (x + 0.025, haut, g - 0.01), objet=True, pas=0.5)
        for y in (bas + 0.03, 1.0, 1.72, haut - 0.03):      # entre deux montants, sans entrer dedans : leur lumière se lit à leurs bouts
            for a, b in ((f0 + 0.052, (f0 + f1) / 2 - 0.027), ((f0 + f1) / 2 + 0.027, f1 - 0.052)):
                self.pave(s, 'platre', (a, y - 0.018, g - 0.06), (b, y + 0.018, g - 0.01), objet=True, pas=0.5)
        self.aire(s, 'fenetre', ((f0 + f1) / 2, (bas + haut) / 2, g - 0.08), (0, -0.15, -1), HAUT, f1 - f0, haut - bas, 105, (0.93, 0.965, 1.0))
        self.soleil(s, (-0.80, 0.30, 0.52), 4.2, (1.0, 0.86, 0.66), 1.3)      # rasant : il entre par la droite et s'étale sur le mur, à côté du tirage
        self.aire(s, 'plafonnier', ((x0 + x1) / 2, h - 0.03, (z0 + z1) / 2), (0, -1, 0), (0, 0, 1), 5.0, 3.6, 34, (1.0, 0.94, 0.86))
        # le canapé, sous le tirage : 2,30 m de large (la page le dit, comme repère de taille)
        zc, fond, L = 13.9, x1 - 0.05, CANAPE
        self.tirage = {'mur': 'est', 'centre': [x1, 1.62, zc], 'normale': [-1, 0, 0], 'bas': 1.04, 'canape': L}
        self.coussin(s, 'lin', (fond - 0.10, 0.48, zc), (0.20, 0.62, L - 0.24), carre=0.13, maille=0.11)
        self.coussin(s, 'lin', (fond - 0.46, 0.235, zc), (0.90, 0.17, L - 0.04), carre=0.09, maille=0.08)
        for d in (-1, 1):
            self.coussin(s, 'lin', (fond - 0.46, 0.385, zc + d * (L / 2 - 0.09)), (0.92, 0.44, 0.18), carre=0.15)
            self.coussin(s, 'lin', (fond - 0.545, 0.405, zc + d * 0.485), (0.75, 0.19, 0.962), carre=0.17)
            self.coussin(s, 'lin', (fond - 0.285, 0.685, zc + d * 0.485), (0.95, 0.43, 0.21), tourne=R90, penche=0.16, carre=0.30, maille=0.04)
            for x in (fond - 0.08, fond - 0.85):
                self.tour(s, 'chene', (x, 0.0, zc + d * (L / 2 - 0.10)), [(0.012, 0.018), (0.013, 0.04), (0.016, 0.08), (0.019, 0.12), (0.021, 0.155)], 14)
        for matiere, dz, dx, y, cote, tourne, penche in (('lin_rouille', -0.66, 0.44, 0.70, 0.45, 0.22, 0.30), ('lin_clair', 0.74, 0.43, 0.705, 0.47, -0.16, 0.26), ('lin_sauge', 0.42, 0.52, 0.665, 0.38, -0.34, 0.38)):
            self.coussin(s, matiere, (fond - dx, y, zc + dz), (cote, cote * 0.94, 0.15), tourne=R90 + tourne, penche=penche, carre=0.42, maille=0.035)
        # tapis, table basse, livres et bol
        self.pave(s, 'tapis', (6.2, 0.0, zc - 1.86), (8.78, 0.016, zc + 1.86), sans='y', finesse=1.3)
        t = (7.12, 0.0, zc - 0.12)
        plateau = [[(t[0] + r * math.cos(math.pi * j / 24), 0.34, t[2] + r * math.sin(math.pi * j / 24)) for j in range(49)] for r in (0.002, 0.06, 0.12, 0.18, 0.24, 0.30, 0.36, 0.42, 0.455)]
        self.nappe(s, 'chene', plateau, lambda p: HAUT, uv=[[(p[2], p[0]) for p in l] for l in plateau], objet=True)      # le fil du bois, tout droit
        self.tour(s, 'chene', t, [(0.455, 0.34), (0.468, 0.33), (0.468, 0.305), (0.455, 0.295), (0.0, 0.295)], 48)
        for k in (0.4, 2.5, 4.6):
            self.tour(s, 'chene', (t[0] + 0.30 * math.cos(k), 0.016, t[2] + 0.30 * math.sin(k)), [(0.020, 0.0), (0.030, 0.28)], 12)
        self.pave(s, 'livre', (t[0] + 0.00, 0.34, t[2] - 0.30), (t[0] + 0.25, 0.366, t[2] + 0.04), objet=True, pas=0.08)
        self.pave(s, 'papier', (t[0] + 0.02, 0.366, t[2] - 0.27), (t[0] + 0.23, 0.386, t[2] + 0.01), objet=True, pas=0.08)
        self.tour(s, 'gres', (t[0] + 0.14, 0.34, t[2] + 0.23), [(0.0, 0.004), (0.055, 0.0), (0.105, 0.040), (0.120, 0.088), (0.111, 0.088), (0.094, 0.044), (0.0, 0.018)], 32)
        # à gauche : un guéridon, un vase et ses branches d'olivier
        v = (x1 - 0.46, 0.0, 12.33)
        self.tour(s, 'chene_noir', v, [(0.0, 0.50), (0.07, 0.50), (0.14, 0.50), (0.215, 0.50), (0.22, 0.49), (0.215, 0.475), (0.0, 0.475)], 36)
        self.tour(s, 'chene_noir', v, [(0.03, 0.475), (0.024, 0.30), (0.022, 0.10), (0.13, 0.012), (0.13, 0.0)], 20)
        self.tour(s, 'gres', (v[0], 0.50, v[2]), [(0.0, 0.0), (0.062, 0.0), (0.098, 0.07), (0.103, 0.13), (0.075, 0.21), (0.036, 0.25), (0.032, 0.29), (0.040, 0.305), (0.030, 0.30), (0.0, 0.26)], 32)
        self.rameaux(s, (v[0], 0.78, v[2]), brins=7, pas=0.074, segments=10)
        # à droite, dans le soleil : une lampe
        l = (x1 - 0.46, 0.0, 15.50)
        self.tour(s, 'noir', l, [(0.0, 0.022), (0.14, 0.022), (0.145, 0.0)], 30)
        self.tour(s, 'noir', l, [(0.008, 0.02), (0.008, 1.36)], 8)
        abat_jour = [(0.215 - 0.0075 * i, 1.24 + 0.0375 * i) for i in range(9)]
        for toile in (self.tour(s, 'lin_clair', l, abat_jour, 48), self.tour(s, 'lin_clair', l, [(r - 0.004, y) for r, y in abat_jour[::-1]], 48, dedans=True)):
            toile['tamise'] = ((1.0, 0.80, 0.56), 1.39)      # la lampe allumée se voit à travers : sa couleur, la hauteur de l'ampoule
        self.aire(s, 'lampe', (l[0], 1.38, l[2]), (0, -1, 0), (0, 0, 1), 0.2, 0.2, 7, (1.0, 0.74, 0.45))
        self.aire(s, 'lampe', (l[0], 1.40, l[2]), (0, 1, 0), (0, 0, 1), 0.2, 0.2, 5, (1.0, 0.74, 0.45))
        self.obstacle(x1 - 1.0, x1, zc - 1.2, zc + 1.2)
        self.obstacle(t[0] - 0.47, t[0] + 0.47, t[2] - 0.47, t[2] + 0.47, 0.24)
        self.obstacle(x1 - 0.75, x1, z0, z0 + 1.35)
        self.obstacle(x1 - 0.7, x1, z1 - 1.25, z1)

    def rameaux(self, s, p, brins=5, pas=0.062, segments=9):
        alea = random.Random(4)
        for k in range(brins):
            t = k * 1.26 + 0.3
            d, q = norm((0.42 * math.cos(t), 1.0, 0.42 * math.sin(t))), p
            for i in range(segments):
                d = norm(add(add(d, (alea.gauss(0, 1), alea.gauss(0, 1), alea.gauss(0, 1)), 0.10), HAUT, -0.05))
                q2 = add(q, d, pas)
                self.nappe(s, 'ecorce', [[add(q, a) for a in ((-0.002, 0, 0), (0.002, 0, 0.002), (0, 0, -0.002), (-0.002, 0, 0))], [add(q2, a) for a in ((-0.0015, 0, 0), (0.0015, 0, 0.0015), (0, 0, -0.0015), (-0.0015, 0, 0))]], lambda v, c=q: sub(v, (c[0], v[1], c[2])), objet=True)
                q = q2
                cote = norm(cross(d, (alea.gauss(0, 1), alea.gauss(0, 1), alea.gauss(0, 1))))
                for e in (-1, 1):
                    axe = norm(add(tuple(e * v for v in cote), d, 0.8))
                    self.feuilles.append({'salle': s, 'p': q, 'axe': axe, 'cote': norm(cross(axe, (alea.gauss(0, 0.3), 1, alea.gauss(0, 0.3)))), 'long': alea.uniform(0.05, 0.075), 'large': alea.uniform(0.008, 0.012)})

    def banc(self, salle, cx, cz, long, axe='x', matiere='chene_noir', large=0.42, haut=0.44):
        """Banc : une assise épaisse et deux pieds en retrait."""
        hx, hz = (long / 2, large / 2) if axe == 'x' else (large / 2, long / 2)
        self.pave(salle, matiere, (cx - hx, haut - 0.065, cz - hz), (cx + hx, haut, cz + hz), finesse=1.6, fil=axe)
        for d in (-1, 1):
            c = d * (long / 2 - 0.30)
            px, pz, dx, dz = (cx + c, cz, 0.03, large / 2 - 0.045) if axe == 'x' else (cx, cz + c, large / 2 - 0.045, 0.03)
            self.pave(salle, matiere, (px - dx, 0, pz - dz), (px + dx, haut - 0.065, pz + dz), sans='yY', finesse=1.6)
        self.obstacle(cx - hx, cx + hx, cz - hz, cz + hz)

    # ---------- Accrochage ----------
    def accrocher(self):
        """Place les photos choisies (data/galerie-accrochage.json) : à surface égale, axe à 1,6 m, écarts réguliers."""
        # projecteurs cadrés au rectangle de chaque tirage : force, hauteur, recul, couleur
        projecteurs = {'hall': (17, 4.75, 1.95, (1, 0.90, 0.76)), 'toulouse': (26, 3.72, 1.9, (1, 0.91, 0.78)), 'couvent': (24, 4.1, 2.0, (1, 0.92, 0.80)), 'montagne': (30, 3.78, 2.0, (1, 0.92, 0.80)),
                       'garde': (34, 3.72, 1.95, (1, 0.88, 0.71)), 'messe': (44, 3.62, 1.95, (1, 0.89, 0.73))}
        # le grand tirage de La Garde est éclairé entre la dernière ferme et le mur
        p_source = {'projet_perso_la_garde_2026_02_LaGarde-29': (23.05, 5.0, -8.6)}
        for salle, choix in self.choix['salles'].items():
            style, numero = CADRES[salle], 0
            for nom, photos in choix['murs'].items():
                if (salle, nom) not in self.cimaises:
                    raise ValueError(f'Mur inconnu : {salle} / {nom} (possibles : {[c[1] for c in self.cimaises if c[0] == salle]})')
                o, ex, n, a0, a1 = self.cimaises[(salle, nom)]
                cadres, bas = [], {}
                for p in photos:
                    p = {'photo': p} if isinstance(p, str) else p
                    cle = 'projet_perso_' + p['photo']
                    tailles, ratio = exports(cle)
                    t = p.get('taille', choix['taille'])
                    w, h = t * math.sqrt(ratio), t / math.sqrt(ratio)
                    marge = p.get('marge', style['marge']) * min(w, h)
                    bas[cle] = p.get('bas', choix.get('bas', 0.48))
                    cadres.append((cle, tailles, w, h, marge, w + 2 * (marge + style['baguette']), h + 2 * (marge + style['baguette'])))
                libre = (a1 - a0) - sum(c[5] for c in cadres)
                if libre < 0.18 * (len(cadres) + 1):
                    raise ValueError(f'Mur trop chargé : {salle} / {nom}, {libre:.2f} m libres pour {len(cadres)} photos')
                ecart = min(libre / (len(cadres) + 1), 1.25)
                a = (a0 + a1) / 2 - (sum(c[5] for c in cadres) + ecart * (len(cadres) - 1)) / 2
                for cle, tailles, w, h, marge, W, H in cadres:
                    numero += 1
                    y = max(1.6, bas[cle] + H / 2)
                    c = add(add(o, ex, a + W / 2), HAUT, y)
                    self.oeuvres.append({'id': f'{salle}_{numero}', 'salle': salle, 'mur': nom, 'photo': cle, 'tailles': tailles, 'centre': c, 'normale': n,
                                         'droite': ex, 'w': w, 'h': h, 'marge': marge, 'cadre': [W, H]})
                    a += W + ecart
                    force, haut, recul, teinte = projecteurs[salle]
                    source = p_source.get(cle) or add(c, n, recul)
                    source = (source[0], haut, source[2]) if cle not in p_source else source
                    if salle == 'garde' and cle not in p_source and min(abs(source[0] - x) for x in self.fermes) < 0.13:      # une poutre juste devant la lampe lui ferait de l'ombre
                        source = (source[0] + 0.45, haut, source[2])
                    at = lambda i, j: add(add(add(c, ex, i * W / 2), HAUT, j * H / 2), n, 0.02)
                    self.cadreur(salle, self.oeuvres[-1]['id'], source, [at(-1, -1), at(1, -1), at(1, 1), at(-1, 1)], force, teinte)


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


def cartes(musee, reduction=1.0, bord=3, plafond=110):
    """Coordonnées de chaque pan dans la carte de lumière de sa salle (« uv1 », 0 à 1) ; les photos y ont aussi leur
    place. Chaque pan couvre des pixels entiers : aucun n'est calculé à cheval sur un angle."""
    for salle, infos in musee.salles.items():
        cote = infos['cote'] = int(infos['carte'] * reduction)
        pieces = [p for p in musee.pans if p['salle'] == salle] + [o for o in musee.oeuvres if o['salle'] == salle]
        boites = []
        for p in pieces:
            if 'lm' in p:
                xs, ys = [a for a, _ in p['lm']], [b for _, b in p['lm']]
                boites.append((min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys), p['finesse']))
            else:
                boites.append((0, 0, p['w'] + 2 * p['marge'], p['h'] + 2 * p['marge'], 0.8))

        def essai(densite):
            tailles = [(math.ceil(max(w, 0.01) * densite * f) + 1, math.ceil(max(h, 0.01) * densite * f) + 1) for _, _, w, h, f in boites]
            couche = [t[1] > t[0] for t in tailles]      # les pièces hautes sont couchées
            rects = [((t[1], t[0]) if c else t) for t, c in zip(tailles, couche)]
            if sum((w + 2 * bord) * (h + 2 * bord) for w, h in rects) > cote * cote or max(w for w, _ in rects) + 2 * bord > cote:
                return None
            places = ranger([(w + 2 * bord, h + 2 * bord) for w, h in rects], cote)
            return places and (tailles, couche, places)
        bas, haut, garde = 1.0, float(plafond * reduction), None
        if (r := essai(haut)):
            garde, bas = r, haut
        else:
            for _ in range(12):
                m = (bas + haut) / 2
                if (r := essai(m)):
                    garde, bas = r, m
                else:
                    haut = m
        infos['densite'] = round(bas, 1)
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
    print(len(m.pans), 'pans ;', len(m.pieces), 'objets ;', len(m.feuilles), 'feuilles ;', len(m.oeuvres), 'photos ;', len(m.lumieres), 'lumières')
    for k, v in m.salles.items():
        print(f"  {k:9s} {sum(p['salle'] == k for p in m.pans):4d} pans, {sum(len(p['faces']) for p in m.pans if p['salle'] == k):6d} + {sum(len(p['faces']) for p in m.pieces if p['salle'] == k):6d} triangles, "
              f"{sum(o['salle'] == k for o in m.oeuvres):2d} photos, carte {v['cote']} à {v['densite']} pixels par mètre")
