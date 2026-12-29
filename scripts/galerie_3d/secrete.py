"""La salle secrète : du modèle 3D de Thomas aux fichiers du site. Lancé par scripts/salle_secrete.py, dans Blender :

    blender -b --factory-startup -P scripts/galerie_3d/secrete.py -- triangles <dossier>
    blender -b --factory-startup -P scripts/galerie_3d/secrete.py -- lumiere <dossier> <rayons>
    blender -b --factory-startup -P scripts/galerie_3d/secrete.py -- fichiers <dossier> <sortie>

triangles : la liste des triangles, pour savoir lesquels se voient (secrete_vue.py).
lumiere   : ce que reçoit chaque point visible (Cycles, rebonds compris), en deux couches : celle de la pièce, et celle de la
            colonne du milieu, que la page fait respirer. Les grandes faces sont recoupées, pour que les ombres soient douces.
fichiers  : un seul fichier compressé, prêt pour la carte graphique (regards/galerie/secrete.js le lit).

Le modèle est gardé tel quel dans <dossier>/modele.glb ; secrete_detail.py lui ajoute ce que l'on voit de près.
"""
import gzip
import json
import math
import os
import struct
import sys
import time

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import secrete_detail
import secrete_large
import secrete_neuf

# Le modèle regarde vers ses portes (+z) ; dans la galerie, elles touchent celles de l'entrée : un demi-tour, et on le pose là
CENTRE, SOL = 23.32 + secrete_large.TOTAL, 0.0105
SEUIL, POINTS = 0.007, (60000, 50000, 40000, 30000)      # quand ajouter un point de lumière, et combien au plus à chaque tour : au-delà, le fichier serait lourd
FINESSE = 0.0042      # quand la lumière est connue : l'écart en dessous duquel un point ne se remarque pas
LUMA = np.array([0.2126, 0.7152, 0.0722])
METAL, PEINT, BOIS, CUIR, PAPIER, LUEUR, VERRE, ROTOR, ECRAN, VOUTE, VOYANT, ETOILE = range(12)
# matière : genre, métal, rugosité, force de la lumière ; le reste vient du modèle
MATIERES = {
    'Gravure gallifréenne': (METAL, 0.85, 0.42, 0), 'Bronze': (METAL, 1, 0.36, 0), 'Cuivre martelé': (METAL, 1, 0.33, 0), 'Laiton antique': (METAL, 1, 0.34, 0),
    'Gunmetal': (METAL, 0.9, 0.38, 0), 'Nickel poli': (METAL, 1, 0.16, 0), 'Émail bleu nuit': (PEINT, 0, 0.28, 0), 'Acier satiné': (METAL, 1, 0.30, 0),
    'Plaque murale · brun': (PEINT, 0.25, 0.46, 0), 'Plaque murale · ocre': (PEINT, 0.25, 0.46, 0), 'Plaque murale · terre de Sienne': (PEINT, 0.25, 0.46, 0),
    'Étain brossé': (METAL, 1, 0.40, 0), 'Acier · bleu de Prusse': (PEINT, 0.45, 0.32, 0), 'Tranche des volumes': (PAPIER, 0, 0.9, 0), 'Laiton doré': (METAL, 1, 0.24, 0),
    'Noyer ciré': (BOIS, 0, 0.42, 0), 'Bois noirci': (BOIS, 0, 0.5, 0), 'Aluminium ivoire': (PEINT, 0.1, 0.4, 0), 'Marches': (METAL, 0.8, 0.45, 0),
    'Plancher · médaille': (METAL, 0.85, 0.34, 0), 'Plancher · titane patiné': (METAL, 0.85, 0.36, 0), 'Voûte · graphite': (VOUTE, 0.3, 0.6, 0), 'Fer noir': (METAL, 0.7, 0.45, 0),
    'Bakélite': (PEINT, 0, 0.22, 0), 'Laque des portes': (PEINT, 0, 0.32, 0), 'Commande · turquoise': (PEINT, 0, 0.2, 0), 'Commande · laque rouge': (PEINT, 0, 0.16, 0),
    'Table de commande · champagne': (METAL, 0.8, 0.34, 0), 'Verre fumé': (VERRE, 0, 0.06, 0), 'Moniteur nocturne': (ECRAN, 0, 0.12, 0.3), 'Télémétrie': (LUEUR, 0, 0.3, 3),
    'Alvéoles · lumière': (LUEUR, 0, 0.4, 5.5), 'Faisceau au sol': (LUEUR, 0, 0.4, 4.0), 'Points de lumière': (LUEUR, 0, 0.4, 16), 'Néons bleus': (LUEUR, 0, 0.3, 5),
    'Diodes au cobalt': (VOYANT, 0, 0.3, 5), 'Voyant ambre': (VOYANT, 0, 0.3, 4), 'Voyant émeraude': (VOYANT, 0, 0.3, 3), 'Voyant rubis': (VOYANT, 0, 0.3, 4),
    'Étoiles': (ETOILE, 0, 0.3, 9), 'Constellations': (LUEUR, 0, 0.4, 0.7), 'Cristal': (VERRE, 0, 0.03, 0), 'Cadran': (LUEUR, 0, 0.3, 1.1), 'Abat-jour': (PEINT, 0, 0.10, 0), 'Ampoule': (LUEUR, 0, 0.3, 45), 'Ruban': (LUEUR, 0, 0.3, 10),
    'Tapis bleu': (CUIR, 0, 0.95, 0), 'Tapis or': (CUIR, 0, 0.85, 0), 'Cuir rouge': (CUIR, 0, 0.42, 0), 'Câble': (PEINT, 0, 0.5, 0),
    'Cuir brun': (CUIR, 0, 0.45, 0), 'Feuille': (CUIR, 0, 0.48, 0), 'Craie': (PAPIER, 0, 0.9, 0), 'Ardoise': (PEINT, 0, 0.7, 0), **{f'Laine {c}': (CUIR, 0, 0.95, 0) for c in ('rouge', 'or', 'brune', 'verte', 'bleue')},
    'Rotor · plasma or': (ROTOR, 0, 0.3, 15), 'Rotor · filament': (ROTOR, 0, 0.3, 22), 'Rotor · halo cuivre': (ROTOR, 0, 0.3, 11),
}
# le dessin de chaque matière (matieres_secrete.py) : lequel, sur combien de mètres, et la force de son relief
BROSSE, PATINE, MARTELE, LAQUE, NOYER, CUIR_VIEUX, LAINE, LARMES = range(8)
DESSINS = {
    'Gravure gallifréenne': (PATINE, 0.80, 0.30), 'Bronze': (PATINE, 0.55, 0.40), 'Cuivre martelé': (MARTELE, 0.34, 0.12), 'Laiton antique': (PATINE, 0.45, 0.40), 'Laiton doré': (PATINE, 0.70, 0.22),
    'Gunmetal': (BROSSE, 0.60, 0.10), 'Nickel poli': (BROSSE, 0.70, 0.04), 'Acier satiné': (BROSSE, 0.55, 0.09), 'Étain brossé': (BROSSE, 0.45, 0.11), 'Table de commande · champagne': (BROSSE, 0.40, 0.09),
    'Fer noir': (PATINE, 0.60, 0.40), 'Marches': (LARMES, 0.36, 0.80), 'Plancher · médaille': (PATINE, 1.1, 0.25), 'Plancher · titane patiné': (PATINE, 1.1, 0.25),
    'Câble': (LAINE, 0.10, 0.25), 'Ardoise': (LAQUE, 0.90, 0.10), 'Feuille': (LAQUE, 0.12, 0.35), 'Tapis bleu': (LAINE, 0.26, 0.45), 'Tapis or': (LAINE, 0.26, 0.45), **{f'Laine {c}': (LAINE, 0.22, 0.60) for c in ('rouge', 'or', 'brune', 'verte', 'bleue')},
}
PAR_GENRE = {METAL: (PATINE, 0.6, 0.3), PEINT: (LAQUE, 0.62, 0.20), BOIS: (NOYER, 0.75, 0.45), CUIR: (CUIR_VIEUX, 0.24, 0.50)}
PORTES = 'Portes jumelles'
DESCENTES = {f'{quoi} {n}': n for n in (2, 7, 12, 16) for quoi in ('Descente en fosse ', 'Mains courantes •')}      # secteurs de 18°
# ce qui bouge dans la page : la colonne qui bat, sa spirale, les anneaux du plafond
MOBILES = {'Colonne • piston haut': 'haut', 'Colonne • piston bas': 'bas', 'Colonne • spirale': 'spirale', **{f'Anneau gallifréen {n}': f'anneau{n}' for n in (1, 2, 3)}, **{f'Planétaire {n}': f'orbite{n}' for n in range(1, 6)},
           **{f'Rouage {n}': f'rouage{n}' for n in range(1, 7)}, 'Balancier': 'balancier', 'Disque': 'disque', 'Horloge murale • heures': 'heures1', 'Horloge murale • minutes': 'minutes1', 'Horloge • heures': 'heures2', 'Horloge • minutes': 'minutes2'}
BAIE = (-0.605, 0.605, 0.012, 2.205, 5.9)      # gauche, droite, bas, haut ; à partir de cette profondeur


def raccourcir(P, Q, noms):
    """Les escaliers qui descendent touchaient presque le mur : un peu plus raides, on a la place d'en sortir."""
    P = P.copy()
    for k, nom in enumerate(noms):
        if nom in DESCENTES:
            a, ici = math.radians(18 * DESCENTES[nom]), Q == k
            u = P[ici][..., 0] * math.sin(a) + P[ici][..., 2] * math.cos(a)
            d = np.where(u > 2.95, (u - 2.95) * (0.70 - 1), 0)
            P[ici] += np.stack([d * math.sin(a), 0 * d, d * math.cos(a)], -1)
    return P


def animer(P, M, Q, matieres, noms):
    """La colonne : ses tubes de lumière s'allongent, cachés dans leurs embouts ; les embouts, eux, pourront monter et descendre."""
    P, Q, k = P.copy(), Q.copy(), noms.index('Colonne du temps')
    haut, r = P[:, :, 1], np.hypot(P[:, :, 0], P[:, :, 2]).max(1)
    genre = np.array([m['genre'] for m in matieres])[M]
    tubes = (Q == k) & (genre == ROTOR)
    P[tubes, :, 1] = np.where(haut[tubes] < 2.18, 1.30, 3.22)
    embout = (Q == k) & (genre != ROTOR) & (r < 0.31)
    dessus = embout & (haut.min(1) > 2.18)
    dessous = embout & (haut.max(1) < 2.18)
    noms += ['Colonne • piston haut', 'Colonne • piston bas']
    Q[dessus], Q[dessous] = len(noms) - 2, len(noms) - 1
    P[dessus, :, 1] = np.where(haut[dessus] > 2.95, haut[dessus] + 0.35, haut[dessus])
    P[dessous, :, 1] = np.where(haut[dessous] < 1.40, haut[dessous] - 0.35, haut[dessous])
    return P, Q


def percer(P, N, M, Q, porte, acier):
    """Derrière ses portes, la cabine du modèle est fermée par un panneau : on y ouvre le passage, et on en habille l'épaisseur."""
    g, d, b, h, z = BAIE
    bas, haut = P.min(1), P.max(1)
    touche = ~porte[Q] & (haut[:, 0] > g) & (bas[:, 0] < d) & (haut[:, 1] > b) & (bas[:, 1] < h) & (bas[:, 2] > z)
    nP, nN, nM, nQ = [], [], [], []
    for i in np.nonzero(touche)[0]:
        reste = [np.concatenate([p, n]) for p, n in zip(P[i], N[i])]
        for axe, limite, sens in ((0, g, -1), (0, d, 1), (1, b, -1), (1, h, 1)):      # ce qui dépasse de la baie est gardé, côté après côté
            dehors, dedans = [], []
            for k, p in enumerate(reste):
                q = reste[(k + 1) % len(reste)]
                a, c = (p[axe] - limite) * sens, (q[axe] - limite) * sens
                (dehors if a >= 0 else dedans).append(p)
                if a * c < 0:
                    m = p + (q - p) * a / (a - c)
                    dehors.append(m), dedans.append(m)
            for k in range(1, len(dehors) - 1):
                x = np.stack([dehors[0], dehors[k], dehors[k + 1]])
                nP.append(x[:, :3]), nN.append(x[:, 3:]), nM.append(M[i]), nQ.append(Q[i])
            reste = dedans
            if len(reste) < 3:
                break
    caisson = Q[touche][M[touche] == acier][0]
    for coins, n in (([(g, b), (g, h)], (1, 0, 0)), ([(d, b), (d, h)], (-1, 0, 0)), ([(g, h), (d, h)], (0, -1, 0)), ([(g, b), (d, b)], (0, 1, 0))):
        (x0, y0), (x1, y1) = coins
        a, c, e, k = (x0, y0, 6.90), (x1, y1, 6.90), (x1, y1, 7.09), (x0, y0, 7.09)
        for tri in ((a, c, e), (a, e, k)):
            nP.append(np.array(tri)), nN.append(np.array([n] * 3)), nM.append(acier), nQ.append(caisson)
    return [np.concatenate([x[~touche], np.array(y)]) for x, y in ((P, nP), (N, nN), (M, nM), (Q, nQ))]


def modele(dossier):
    """Tous les triangles : points, normales, matière, morceau."""
    d = open(os.path.join(dossier, 'modele.glb'), 'rb').read()
    n = struct.unpack('<I', d[12:16])[0]
    j, base = json.loads(d[20:20 + n]), 28 + n

    def lire(i):
        a = j['accessors'][i]
        v = j['bufferViews'][a['bufferView']]
        o = base + v.get('byteOffset', 0) + a.get('byteOffset', 0)
        if a['type'] == 'VEC3':
            return np.frombuffer(d, '<f4', a['count'] * 3, o).reshape(-1, 3)
        return np.frombuffer(d, {5125: '<u4', 5123: '<u2'}[a['componentType']], a['count'], o).astype(np.int64)
    P, N, M, Q = [], [], [], []
    for k, m in enumerate(j['meshes']):
        for f in m['primitives']:
            i = lire(f['indices']).reshape(-1, 3)
            P.append(lire(f['attributes']['POSITION'])[i])
            N.append(lire(f['attributes']['NORMAL'])[i])
            M.append(np.full(len(i), f['material']))
            Q.append(np.full(len(i), k))
    matieres = []
    for m in j['materials']:
        p = m.get('pbrMetallicRoughness', {})
        genre, metal, rugueux, force = MATIERES.get(m['name'], (CUIR, 0, 0.55, 0))      # les reliures : du cuir
        matieres.append({'nom': m['name'], 'couleur': p.get('baseColorFactor', [1, 1, 1, 1])[:3], 'lueur': m.get('emissiveFactor', [0, 0, 0]), 'genre': genre, 'metal': metal, 'rugueux': rugueux, 'force': force})
    noms = [m['name'] for m in j['meshes']]
    porte, bleu = np.array([PORTES in n for n in noms]), [m['nom'] for m in matieres].index('Acier · bleu de Prusse')
    P, N, M, Q = percer(np.concatenate(P).astype(np.float64), np.concatenate(N).astype(np.float64), np.concatenate(M), np.concatenate(Q), porte, bleu)
    P = raccourcir(P, Q, noms)
    P, Q = animer(P, M, Q, matieres, noms)
    P = secrete_large.elargir(P, Q, noms, cles)
    for nom, (couleur, lueur) in secrete_detail.MATIERES.items():
        genre, metal, rugueux, force = MATIERES[nom]
        matieres.append({'nom': nom, 'couleur': list(couleur), 'lueur': list(lueur), 'genre': genre, 'metal': metal, 'rugueux': rugueux, 'force': force})
    listes, rang = [[P], [N], [M], [Q]], {m['nom']: i for i, m in enumerate(matieres)}
    for nom, quoi, p, n in secrete_detail.ajouter(P, N, M, Q, [m['nom'] for m in matieres], noms):
        if nom not in noms:
            noms.append(nom)
        for liste, x in zip(listes, (p, n, np.full(len(p), rang[quoi]), np.full(len(p), noms.index(nom)))):
            liste.append(x)
    P, N, M, Q = map(np.concatenate, listes)
    M = boiser(P, M, Q, matieres)
    porte = np.array([PORTES in n for n in noms])
    M = np.where(porte[Q] & (P[:, :, 2].min(1) > 6.86 + secrete_large.TOTAL) & (N[:, 0, 2] > 0.5), bleu, M)      # le dehors des portes, comme la façade
    return P, arrondir(P, N, M, Q, np.where(M == [m['nom'] for m in matieres].index('Table de commande · champagne'), 12, 32)), M, Q, matieres, noms


def boiser(P, M, Q, matieres):
    """Dans une vraie bibliothèque, le fil du bois suit chaque planche, debout ou couchée, et deux planches n'ont jamais tout à fait la
    même teinte. Chaque planche prend donc une des six variantes de son bois."""
    M, sorts = M.copy(), np.random.default_rng(31)
    for i, m in [(i, m) for i, m in enumerate(matieres) if m['genre'] == BOIS]:
        ici = np.nonzero(M == i)[0]
        if not len(ici):
            continue
        C = secrete_large.morceaux(P[ici], Q[ici], cles)
        n = C.max() + 1
        bas, haut = np.full((n, 3), np.inf), np.full((n, 3), -np.inf)
        np.minimum.at(bas, C, P[ici].min(1)), np.maximum.at(haut, C, P[ici].max(1))
        e = haut - bas
        debout = (e[:, 1] > np.hypot(e[:, 0], e[:, 2]))[C]
        teinte = sorts.integers(0, 3, n)[C]
        depart = len(matieres)
        for couche in (0, 1):
            for r, v, b in ((0.74, 0.72, 0.72), (1.0, 1.0, 1.0), (1.26, 1.20, 1.10)):
                matieres.append({**m, 'nom': f"{m['nom']} {couche}{r}", 'bois': m['nom'], 'couleur': [c * k for c, k in zip(m['couleur'], (r, v, b))], 'debout': not couche})
        M[ici] = depart + np.where(debout, 0, 3) + teinte
    return M


def dessin(m):
    """Pour la page : le numéro du dessin, sa taille (négative : le fil est debout), son relief."""
    d, taille, relief = DESSINS.get(m['nom'], PAR_GENRE.get(m['genre'], (LAQUE, 0.6, 0.3)))
    return [d, -taille if m.get('debout') else taille, relief]


def arrondir(P, N, M, Q, angles):
    """Les courbes du modèle sont faites de facettes ; la lumière doit y glisser. Deux facettes qui se touchent en douceur prennent
    la même orientation à leur bord commun ; les vraies arêtes restent vives (angles : en degrés, par facette)."""
    seuil = np.cos(np.radians(angles))
    face = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    aire = np.linalg.norm(face, axis=1)
    face = unitaires(face) * np.where((face * N.sum(1)).sum(1) < 0, -1, 1)[:, None]
    qui = np.repeat(np.arange(len(P)), 3)
    k = cles(np.rint(P.reshape(-1, 3) * 5000), np.repeat(M, 3), np.repeat(Q, 3))
    ordre = np.argsort(k, kind='stable')
    k, qui = k[ordre], qui[ordre]
    somme = face[qui] * aire[qui][:, None]
    for pas in range(1, 40):
        i = np.nonzero(k[pas:] == k[:-pas])[0]
        if not len(i):
            break
        a, b = qui[i], qui[i + pas]
        ok = (face[a] * face[b]).sum(1) > seuil[a]
        i, a, b = i[ok], a[ok], b[ok]
        np.add.at(somme, i, face[b] * aire[b][:, None])
        np.add.at(somme, i + pas, face[a] * aire[a][:, None])
    sortie = N.reshape(-1, 3).copy()
    bon = np.linalg.norm(somme, axis=1) > 1e-12
    sortie[ordre[bon]] = unitaires(somme[bon])
    return sortie.reshape(-1, 3, 3)


def recouper(T, coupe):
    """Coupe des arêtes en leur milieu. T : des tableaux (triangle, coin, …) recoupés ensemble ; coupe : (triangle, arête), l'arête
    k allant du coin k au suivant. Deux faces voisines sont coupées au même endroit : elles restent jointes."""
    n = coupe.sum(1)
    sorties = [[x[n == 0]] for x in T]
    parents = [np.nonzero(n == 0)[0]]
    for cas in range(1, 8):
        b = [bool(cas >> k & 1) for k in range(3)]
        ici = np.nonzero((coupe == b).all(1))[0]
        if not len(ici):
            continue
        nb = sum(b)
        tour = b.index(True) if nb == 1 else (b.index(False) + 1) % 3 if nb == 2 else 0
        faces = {1: [(0, 3, 2), (3, 1, 2)], 2: [(0, 3, 2), (3, 4, 2), (3, 1, 4)], 3: [(0, 3, 5), (3, 1, 4), (5, 4, 2), (3, 4, 5)]}[nb]      # 3, 4, 5 : les milieux
        for x, s in zip(T, sorties):
            y = np.roll(x[ici], -tour, 1)
            y = np.concatenate([y, (y + np.roll(y, -1, 1)) / 2], 1)
            s += [y[:, list(q)] for q in faces]
        parents += [ici] * len(faces)
    return [np.concatenate(s) for s in sorties], np.concatenate(parents)


def unitaires(N):
    return N / np.maximum(np.linalg.norm(N, axis=-1, keepdims=True), 1e-9)


def cles(*colonnes):
    """Un nombre par ligne de petits entiers : bien plus vite rangé que la ligne entière."""
    h = np.zeros(len(colonnes[0]), np.uint64)
    for c in colonnes:
        for x in (c.T if c.ndim > 1 else [c]):
            h = (h ^ x.astype(np.int64).astype(np.uint64)) * np.uint64(0x9E3779B97F4A7C15)
            h ^= h >> np.uint64(29)
    return h


def souder(P, N, M):
    """Un seul point pour les coins identiques (même place, même normale, même matière)."""
    brut = cles(np.rint(P.reshape(-1, 3) * 8192), np.rint(N.reshape(-1, 3) * 100), np.repeat(M, 3))
    _, premier, inverse = np.unique(brut, return_index=True, return_inverse=True)
    ordre = np.argsort(premier)      # dans l'ordre du modèle : des voisins se suivent, le fichier se compresse mieux
    rang = np.empty_like(ordre)
    rang[ordre] = np.arange(len(ordre))
    return premier[ordre], rang[inverse.ravel()].reshape(-1, 3)


def choisir(dossier):
    """Ce qui se voit, en morceaux de 70 cm au plus."""
    P, N, M, Q, matieres, noms = modele(dossier)
    verre = np.array([m['genre'] == VERRE for m in matieres])[M]
    vus = np.frombuffer(open(os.path.join(dossier, 'vus.u8'), 'rb').read(), np.uint8).astype(bool)
    garde = (vus | verre) & (np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1) > 1e-10)
    P, N, M, Q = P[garde], N[garde], M[garde], Q[garde]
    for _ in range(8):
        c = P.mean(1)      # la console se regarde de près
        coupe = np.linalg.norm(P - np.roll(P, -1, 1), axis=2) > np.where((np.hypot(c[:, 0], c[:, 2]) < 1.4) & (c[:, 1] > 0.6) & (c[:, 1] < 1.4), 0.22, 0.7)[:, None]
        for m, face, r in secrete_neuf.CADRANS:      # autour des cadrans, dont certains brillent, la lumière tombe vite
            coupe |= ((np.linalg.norm(P - np.roll(P, -1, 1), axis=2) > 0.10) & ((np.abs((c - m) @ face) < 0.08) & (np.linalg.norm(c - m, axis=1) < r + 0.40))[:, None])
        if not coupe.any():
            break
        (P, N), parents = recouper([P, N], coupe)
        N, M, Q = unitaires(N), M[parents], Q[parents]
    return P, N, M, Q, matieres, noms


# ---------- Lumière ----------
def matiere(m, eteint):
    mat = bpy.data.materials.new(m['nom'])
    mat.use_nodes = True
    nodes, liens = mat.node_tree.nodes, mat.node_tree.links
    nodes.clear()
    out = nodes.new('ShaderNodeOutputMaterial')
    if m['force'] and not eteint:
        e = nodes.new('ShaderNodeEmission')
        e.inputs['Color'].default_value, e.inputs['Strength'].default_value = (*m['lueur'], 1), m['force']
        liens.new(e.outputs[0], out.inputs['Surface'])
    elif m['genre'] == VERRE:
        liens.new(nodes.new('ShaderNodeBsdfTransparent').outputs[0], out.inputs['Surface'])
    else:
        d = nodes.new('ShaderNodeBsdfDiffuse')
        d.inputs['Color'].default_value = (*[min(c, 0.8) for c in m['couleur']], 1)
        liens.new(d.outputs[0], out.inputs['Surface'])
    return mat


class Atelier:
    """La pièce entière, morceaux cachés compris : elle fait les ombres et les rebonds. Puis on y mesure la lumière où l'on veut."""
    def __init__(self, dossier):
        P, N, M, _, matieres, _ = modele(dossier)
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = self.scene = bpy.context.scene
        scene.render.engine = 'CYCLES'
        c = scene.cycles
        c.device, c.use_adaptive_sampling = 'CPU', False
        c.max_bounces = c.diffuse_bounces = 6
        c.transparent_max_bounces = 8
        c.sample_clamp_indirect = 4
        c.caustics_reflective = c.caustics_refractive = False
        scene.render.use_persistent_data = True
        scene.world = bpy.data.worlds.new('noir')
        scene.world.use_nodes = True
        scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0
        X = P.reshape(-1, 3)
        me = self.triangles('salle', X)
        self.eteintes, self.allumees = [matiere(m, True) for m in matieres], [matiere(m, False) for m in matieres]
        self.colonne = [m['genre'] == ROTOR for m in matieres]
        for m in self.allumees:
            me.materials.append(m)
        me.polygons.foreach_set('material_index', M.astype(np.int32))
        self.salle = me
        scene.collection.objects.link(bpy.data.objects.new('salle', me))
        self.blanc = bpy.data.materials.new('blanc')
        self.blanc.use_nodes = True
        nodes = self.blanc.node_tree.nodes
        nodes.clear()
        bsdf, out, self.tex = nodes.new('ShaderNodeBsdfDiffuse'), nodes.new('ShaderNodeOutputMaterial'), nodes.new('ShaderNodeTexImage')
        self.blanc.node_tree.links.new(bsdf.outputs[0], out.inputs['Surface'])
        nodes.active = self.tex

    def triangles(self, nom, X):
        me = bpy.data.meshes.new(nom)
        me.vertices.add(len(X))
        me.vertices.foreach_set('co', np.stack([X[:, 0], -X[:, 2], X[:, 1]], 1).astype(np.float32).ravel())
        me.loops.add(len(X))
        me.loops.foreach_set('vertex_index', np.arange(len(X), dtype=np.int32))
        me.polygons.add(len(X) // 3)
        me.polygons.foreach_set('loop_start', np.arange(0, len(X), 3, dtype=np.int32))
        me.update()
        return me

    def mesurer(self, G, N, rayons, couche, graine=0):
        """Ce que reçoit chaque point G, tourné vers N. Chacun devient un minuscule triangle, posé juste au-dessus de sa surface et
        invisible pour les autres : un point de l'image calculée."""
        n = len(G)
        for c, face, r in secrete_neuf.CADRANS:      # sur un cadran, on mesure au-dessus de ses traits
            haut = (G - c) @ face
            G = G + np.where((np.abs(haut - 0.012) < 0.002) & (np.linalg.norm(G - c, axis=1) < r + 0.01) & (N @ face > 0.99), 0.034, 0)[:, None] * face
        for k, (oui, non) in enumerate(zip(self.allumees, self.eteintes)):
            self.salle.materials[k] = oui if couche == 'tout' or self.colonne[k] == (couche == 'colonne') else non
        cote = math.ceil(math.sqrt(n))
        aide = np.where(np.abs(N[:, 1:2]) < 0.9, [[0.0, 1.0, 0.0]], [[1.0, 0.0, 0.0]])
        A = unitaires(np.cross(aide, N))
        B = np.cross(N, A)
        T = np.stack([G + N * 0.0015 + 4e-4 * (math.cos(a) * A + math.sin(a) * B) for a in (0, 2 * math.pi / 3, 4 * math.pi / 3)], 1).reshape(-1, 3)
        px, py = (np.arange(n) % cote + 0.5) / cote, (np.arange(n) // cote + 0.5) / cote
        me = self.triangles('grains', T)
        me.uv_layers.new(name='lumiere').data.foreach_set('uv', np.stack([np.stack([px + dx / cote, py + dy / cote], 1) for dx, dy in ((-0.45, -0.45), (0.45, -0.45), (0.0, 0.45))], 1).astype(np.float32).ravel())
        me.materials.append(self.blanc)
        obj = bpy.data.objects.new('grains', me)
        self.scene.collection.objects.link(obj)
        for quoi in ('diffuse', 'glossy', 'transmission', 'shadow', 'volume_scatter'):
            setattr(obj, f'visible_{quoi}', False)
        image = self.tex.image = bpy.data.images.new('carte', cote, cote, float_buffer=True, alpha=True)
        bpy.ops.object.select_all(action='DESELECT')
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        self.scene.cycles.samples, self.scene.cycles.seed = rayons, graine
        bpy.ops.object.bake(type='DIFFUSE', pass_filter={'DIRECT', 'INDIRECT'}, margin=0, use_clear=True, uv_layer='lumiere')
        px4 = np.empty(cote * cote * 4, np.float32)
        image.pixels.foreach_get(px4)
        bpy.data.objects.remove(obj)
        bpy.data.meshes.remove(me)
        bpy.data.images.remove(image)
        return np.maximum(px4.reshape(-1, 4)[:n, :3].astype(np.float64), 0)


def ecarter(P, vers):
    """À l'écart des angles : au bord exact d'une face, un point serait à moitié dans le mur voisin."""
    v = vers - P
    d = np.linalg.norm(v, axis=1, keepdims=True)
    return P + v / np.maximum(d, 1e-9) * np.minimum(d * 0.35, 0.012)


def eclairer(P, N, F, mesure):
    vers, poids, centres = np.zeros_like(P), np.zeros(len(P)), P[F].mean(1)
    for k in range(3):
        np.add.at(vers, F[:, k], centres)
        np.add.at(poids, F[:, k], 1)
    return mesure(ecarter(P, vers / np.maximum(poids, 1)[:, None]), N)


def lumiere(dossier, rayons):
    P, N, M, Q, matieres, noms = choisir(dossier)
    atelier, debut = Atelier(dossier), time.time()
    lueur = np.array([m['force'] > 0 or m['genre'] == VERRE for m in matieres])
    print(f'  {len(P)} triangles au départ', flush=True)
    # Une face éclairée à ses coins ne montre que des dégradés simples. On mesure donc aussi le milieu de chaque arête : si la
    # lumière y est autre que prévu (le bord d'une ombre, un reflet), on y ajoute un point. Ailleurs, rien.
    # Le calcul a du grain, qui ressemble à des ombres : chaque point est mesuré trois fois, et les trois doivent être d'accord.
    grains = 48 if rayons > 100 else 16
    jumelles = lambda g, n: np.sqrt(np.stack([atelier.mesurer(g, n, grains, 'tout', graine) @ LUMA for graine in (1, 2, 3)], 1))
    premier, F = souder(P, N, M)
    # les petites faces (les livres, les boutons) ne seront pas recoupées, les lampes non plus : inutile d'y regarder
    actif = (np.linalg.norm(P - np.roll(P, -1, 1), axis=2).max(1) > 0.075) & ~lueur[M]
    pts = np.unique(F[actif])
    net = np.zeros((len(premier), 3))
    net[pts] = eclairer(P.reshape(-1, 3)[premier], N.reshape(-1, 3)[premier], F, lambda g, n: jumelles(g[pts], n[pts]))
    S = net[F]
    for tour in range(len(POINTS)):
        long = np.linalg.norm(P - np.roll(P, -1, 1), axis=2)
        t, k = np.nonzero((long > 0.075) & actif[:, None] & ~lueur[M][:, None])
        A, B = P[t, k], P[t, (k + 1) % 3]
        g, n = ecarter((A + B) / 2, P[t].mean(1)), unitaires(N[t, k] + N[t, (k + 1) % 3])
        # la même arête, vue de ses deux faces quand elles sont dans le même plan, ne se mesure qu'une fois
        _, un, retour = np.unique(cles(np.rint((A + B) * 4096), np.rint(n * 50)), return_index=True, return_inverse=True)
        L = jumelles(g[un], n[un])
        prevu = (S[t, k][un] + S[t, (k + 1) % 3][un]) / 2
        ecart = L - prevu
        sur = np.where(np.abs(np.sign(ecart).sum(1)) == 3, np.abs(ecart).min(1), 0)
        gene = sur * np.minimum(long[t, k][un], 0.4)      # une erreur sur une longue arête se voit plus que sur une courte
        faux = (gene > SEUIL) & (sur > 0.06 * L.mean(1))
        faux = np.nonzero(faux)[0]
        faux = faux[np.argsort(-gene[faux])][:POINTS[tour]]
        ou = np.unique(cles(np.rint((A + B)[un][faux] * 4096)))      # une arête coupée l'est pour toutes ses faces
        # une grande face peut avoir ses trois coins cachés sous autre chose, et le milieu en pleine lumière : on y regarde aussi
        grands = np.nonzero(actif & (long.max(1) > 0.14) & ~lueur[M])[0]
        ecart = jumelles(P[grands].mean(1), unitaires(N[grands].sum(1))) - S[grands].mean(1)
        sur = np.where(np.abs(np.sign(ecart).sum(1)) == 3, np.abs(ecart).min(1), 0)
        gene = sur * np.minimum(long[grands].max(1), 0.4)
        trous = grands[gene > SEUIL * 1.5]
        trous = trous[np.argsort(-gene[gene > SEUIL * 1.5])][:POINTS[tour] // 3]
        ou = np.unique(np.concatenate([ou, cles(np.rint((P + np.roll(P, -1, 1))[trous].reshape(-1, 3) * 4096))]))
        coupe = np.isin(cles(np.rint((P + np.roll(P, -1, 1)).reshape(-1, 3) * 4096)), ou).reshape(-1, 3)
        (P, N, S), parents = recouper([P, N, S], coupe)
        N, M, Q, actif = unitaires(N), M[parents], Q[parents], coupe.any(1)[parents]
        print(f'  tour {tour + 1} : {len(un)} milieux mesurés, {len(ou)} arêtes coupées, {len(P)} triangles, {time.time() - debut:.0f} s', flush=True)
        premier, F = souder(P, N, M)
        if tour < len(POINTS) - 1:
            pts = np.unique(F[actif])
            net = np.zeros((len(premier), 3))
            np.put_along_axis(net, F.reshape(-1, 1), S.reshape(-1, 3), 0)
            net[pts] = jumelles(P.reshape(-1, 3)[premier][pts], N.reshape(-1, 3)[premier][pts])
            S = net[F]
    X, Y = P.reshape(-1, 3)[premier], N.reshape(-1, 3)[premier]
    # sur une grande face unie, le grain se verrait : beaucoup de rayons. Sur les petites, moitié moins ; sur les lampes, aucun
    grande, eteint = np.zeros(len(X)), lueur[np.repeat(M, 3)[premier]]
    np.maximum.at(grande, F.ravel(), np.repeat(np.linalg.norm(P - np.roll(P, -1, 1), axis=2).max(1), 3))
    lots = [(np.nonzero(~eteint & (grande > 0.10))[0], rayons), (np.nonzero(~eteint & (grande <= 0.10))[0], rayons // 2)]
    print(f'  {len(lots[0][0])} points sur de grandes faces, {len(lots[1][0])} sur de petites', flush=True)

    def finement(g, n, couche):
        E = np.zeros_like(g)
        for qui, nb in lots:
            E[qui] = atelier.mesurer(g[qui], n[qui], nb, couche)
        return E
    recu = []
    for couche in ('piece', 'colonne'):
        recu.append(eclairer(X, Y, F, lambda g, n: finement(g, n, couche)))
        lum = recu[-1] @ LUMA
        print(f'  LUMIERE {couche} : {len(X)} points, {time.time() - debut:.0f} s, médiane {np.median(lum):.4f}, 5 % {np.percentile(lum, 5):.4f}, 95 % {np.percentile(lum, 95):.3f}', flush=True)
    np.savez(os.path.join(dossier, 'lumiere.npz'), recu=np.stack(recu, 1), P=X, N=Y, M=np.repeat(M, 3)[premier], F=F, QF=Q, MF=M)


def lisser(v):
    """Le grain du calcul s'efface : chaque point écoute ses voisins de la même surface, sauf de l'autre côté d'une ombre."""
    F, N, E = v['F'], v['N'], np.maximum(v['recu'].astype(np.float64), 0)
    aretes = np.unique(np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1), axis=0)
    a, b = aretes.T
    memes = (N[a] * N[b]).sum(1) > 0.92
    a, b = a[memes], b[memes]
    loin = np.linalg.norm(v['P'][a] - v['P'][b], axis=1)
    # au ras d'une lampe, un seul coin brûlant ferait une pointe de lumière sur toute sa face : il ne dépasse pas trop ses voisins
    for _ in range(3):
        for k in range(2):
            L = E[:, k] @ LUMA
            somme, total = np.zeros(len(E)), np.zeros(len(E))
            for i, j in ((a, b), (b, a)):
                np.add.at(somme, i, L[j] * loin)
                np.add.at(total, i, loin)
            borne = np.where(total > 0, 1.7 * somme / np.maximum(total, 1e-9) + 0.02, np.inf)
            E[:, k] *= np.minimum(1, borne / np.maximum(L, 1e-9))[:, None]
    for _ in range(4):
        for k in range(2):
            L = E[:, k] @ LUMA
            ecart = np.abs(np.log((L[a] + 1e-4) / (L[b] + 1e-4)))
            p = np.exp(-(ecart / 0.22) ** 2) * np.exp(-loin / 0.12) * 0.7
            somme, total = E[:, k].copy(), np.ones(len(E))
            for i, j in ((a, b), (b, a)):
                np.add.at(somme, i, E[j, k] * p[:, None])
                np.add.at(total, i, p)
            E[:, k] = somme / total[:, None]
    return E


def retirer(dossier, v, E):
    """Maintenant que la lumière est connue, on refait le découpage en n'y gardant que les points utiles : un point que les deux bouts
    de son arête suffisent à deviner s'en va, sauf si un point plus fin, dans la même face, a besoin de lui."""
    cle = lambda P, N, M: cles(np.rint(P * 8192), np.rint(N * 100), M)
    connus = cle(v['P'], v['N'], v['M'])
    rang = np.argsort(connus)
    connus, clair = connus[rang], np.sqrt(np.concatenate([E[rang, 0], E[rang, 1]], 1))
    places = np.unique(cles(np.rint(v['P'] * 8192)))

    def lire(P, N, M, sinon):
        k = cle(P, N, M)
        i = np.minimum(np.searchsorted(connus, k), len(connus) - 1)
        return np.where((connus[i] == k)[:, None], clair[i], sinon)
    P, N, M, Q, _, _ = choisir(dossier)
    S = lire(P.reshape(-1, 3), N.reshape(-1, 3), np.repeat(M, 3), 0).reshape(-1, 3, 6)
    depart, etages = (P, N, S, M, Q), []
    for _ in POINTS:
        A, B = P + np.roll(P, -1, 1), S + np.roll(S, -1, 1)
        long = np.linalg.norm(P - np.roll(P, -1, 1), axis=2)
        coupe = np.isin(cles(np.rint(A.reshape(-1, 3) * 4096)), places).reshape(-1, 3) & (long > 1e-3)
        milieu = lire((A / 2).reshape(-1, 3), unitaires(N + np.roll(N, -1, 1)).reshape(-1, 3), np.repeat(M, 3), B.reshape(-1, 6) / 2).reshape(-1, 3, 6)
        gene = np.where(coupe, np.abs(milieu - B / 2).max(2) * np.minimum(long, 0.4) ** 2, 0)      # un défaut se voit d'autant plus que la face est grande
        arete = cles(np.rint(A.reshape(-1, 3) * 4096)).reshape(-1, 3)
        (P, N, S), parents = recouper([P, N, S], coupe)
        N, M, Q = unitaires(N), M[parents], Q[parents]
        S = lire(P.reshape(-1, 3), N.reshape(-1, 3), np.repeat(M, 3), S.reshape(-1, 6)).reshape(-1, 3, 6)
        etages.append((arete, coupe, gene, parents))
    utile, garder = np.zeros(len(P), bool), []
    for arete, coupe, gene, parents in reversed(etages):      # du plus fin au plus large
        dessous = np.zeros(len(arete), bool)
        np.logical_or.at(dessous, parents, utile)
        faces = coupe & ((gene > FINESSE) | dessous[:, None])
        aretes = np.unique(arete[faces])
        garder.insert(0, aretes)
        utile = (coupe & np.isin(arete, aretes)).any(1)
    P, N, S, M, Q = depart
    for aretes in garder:
        coupe = np.isin(cles(np.rint((P + np.roll(P, -1, 1)).reshape(-1, 3) * 4096)), aretes).reshape(-1, 3)
        (P, N, S), parents = recouper([P, N, S], coupe)
        N, M, Q = unitaires(N), M[parents], Q[parents]
        S = lire(P.reshape(-1, 3), N.reshape(-1, 3), np.repeat(M, 3), S.reshape(-1, 6)).reshape(-1, 3, 6)
    premier, F = souder(P, N, M)
    print(f"  {len(v['F'])} triangles : {len(F)} suffisent", flush=True)
    clair = S.reshape(-1, 6)[premier] ** 2
    return {'P': P.reshape(-1, 3)[premier], 'N': N.reshape(-1, 3)[premier], 'M': np.repeat(M, 3)[premier], 'F': F, 'QF': Q, 'MF': M}, clair.reshape(-1, 2, 3)


# ---------- Fichier du site ----------
def etaler(x):
    for d, m in ((16, 0x030000FF), (8, 0x0300F00F), (4, 0x030C30C3), (2, 0x09249249)):
        x = (x | x << d) & m
    return x


def ranger(P, F, M):
    """L'ordre des triangles : d'un voisin à l'autre. Chacun ressemble alors au précédent, et le fichier se compresse deux fois mieux."""
    c = np.rint((P[F].mean(1) - P.min(0)) / (P.max(0) - P.min(0)).max() * 1023).astype(np.int64)
    base = np.lexsort((etaler(c[:, 0]) | etaler(c[:, 1]) << 1 | etaler(c[:, 2]) << 2, M))
    a = np.sort(np.stack([F, np.roll(F, -1, 1)], 2), 2).reshape(-1, 2).astype(np.int64)
    k = a[:, 0] * len(P) + a[:, 1]
    o = np.argsort(k, kind='stable')
    s = np.nonzero(k[o][1:] == k[o][:-1])[0]
    voisins = np.full(len(F) * 3, -1)
    voisins[o[s]], voisins[o[s + 1]] = o[s + 1] // 3, o[s] // 3
    voisins, fait, ordre = voisins.reshape(-1, 3).tolist(), bytearray(len(F)), []
    for depart in base.tolist():
        pile = [depart]
        while pile:
            t = pile.pop()
            while t >= 0 and not fait[t]:
                fait[t] = 1
                ordre.append(t)
                libres = [w for w in voisins[t] if w >= 0 and not fait[w]]
                pile += libres[1:]
                t = libres[0] if libres else -1
    return F[np.array(ordre, np.int64)]


def octets(x, n):      # les octets de même poids ensemble
    return b''.join((x >> 8 * i & 255).astype(np.uint8).tobytes() for i in range(n))


def numeroter(v, matieres, E, K):
    """Une lampe n'a pas besoin de lumière : à la place, chacune porte un numéro au hasard. La page les fait clignoter et scintiller
    chacune à son rythme."""
    lampe = np.array([m['genre'] in (LUEUR, VOYANT, ETOILE) for m in matieres])[v['MF']]
    F = v['F'][lampe]
    _, lieu = np.unique(cles(np.rint(v['P'] * 8192)), return_inverse=True)      # les points au même endroit se tiennent
    G, rang = lieu[F], np.arange(lieu.max() + 1)
    for _ in range(400):
        bas = rang[G].min(1)
        neuf = rang.copy()
        np.minimum.at(neuf, G.ravel(), np.repeat(bas, 3))
        if (neuf == rang).all():
            break
        rang = neuf
    n = np.random.default_rng(3).random(len(rang))[rang[lieu]]
    qui = np.unique(F)
    E[qui] = 0
    E[qui, 0] = (n[qui, None] ** 2) * K


def fichiers(dossier, sortie):
    v = dict(np.load(os.path.join(dossier, 'lumiere.npz')))
    _, _, _, _, matieres, noms = modele(dossier)
    v, E = retirer(dossier, v, lisser(v))
    demi = np.array([-1.0, 1.0, -1.0])
    P, N = v['P'] * demi + [0, -SOL, CENTRE], v['N'] * demi
    # en morceaux : ce qui bouge (la colonne, les anneaux du plafond), le verre, et le reste par secteurs et par étages, pour que la
    # page ne dessine que ce que l'on a devant soi
    g, genre = (P[v['F']].mean(1) - [0, 0, CENTRE]), np.array([m['genre'] for m in matieres])[v['MF']]
    r, secteur = np.hypot(g[:, 0], g[:, 2]), np.floor(np.arctan2(g[:, 0], g[:, 2]) / (2 * np.pi) * 10 + 0.5).astype(int) % 10
    etage = np.where(g[:, 1] < -0.25, 0, np.where(g[:, 1] < 3.4, 1, 2))
    sorte = np.where(r < 3.02 + secrete_large.LARGE, 100 + etage, secteur * 3 + etage)
    for k, nom in enumerate(noms):
        if nom in MOBILES:
            sorte = np.where(v['QF'] == k, 110 + list(MOBILES).index(nom), sorte)
    sorte = np.where(genre == VERRE, 200, sorte)
    nommer = lambda k: 'verre' if k == 200 else list(MOBILES.values())[k - 110] if k >= 110 else f'fixe{k}'
    parts = [(nommer(int(k)), sorte == k) for k in np.unique(sorte)]
    bas = np.floor(P.min(0) - 0.01)
    grain = float((P.max(0) - bas).max() / 65000)
    K = [float(np.percentile(E[:, k].max(1), 99.7)) * 1.1 for k in range(2)]
    numeroter(v, matieres, E, K[0])
    tampon, infos, tourne = b'', [], {MOBILES[nom]: axe for nom, axe in secrete_neuf.AXES.items()}
    for nom, ici in parts:
        qui, f = np.unique(v['F'][ici], return_inverse=True)
        f = ranger(P[qui], f.reshape(-1, 3), v['MF'][ici])
        n, m = len(qui), f.size
        premier = np.full(n, m)
        np.minimum.at(premier, f.ravel(), np.arange(m))
        ordre = np.argsort(premier)
        place = np.empty(n, np.int64)
        place[ordre] = np.arange(n)
        qui, rang = qui[ordre], place[f].ravel()
        # 0 : un point neuf ; sinon, à combien de points en arrière. Un point neuf s'écrit par son écart à un point déjà connu,
        # celui d'avant dans le même triangle, ou le premier du triangle précédent (secrete.js fait le chemin inverse)
        recul = np.maximum.accumulate(np.concatenate([[-1], rang[:-1]])) + 1 - rang
        neufs = np.nonzero(recul == 0)[0]
        appui = np.where(neufs % 3 > 0, rang[neufs - 1], rang[np.maximum(neufs - 3, 0)])
        ecart = lambda y: y - np.where((np.arange(n) > 0).reshape(-1, *[1] * (y.ndim - 1)), y[appui], 0)
        pos = ecart(np.rint((P[qui] - bas) / grain).astype(np.int64))
        lum = np.rint(np.sqrt(np.clip(E[qui] / np.array(K)[None, :, None], 0, 1)) * 255).astype(np.int64)
        pair = lambda x: np.fix(x / 2).astype(np.int64) * 2
        lum = np.stack([lum[..., 1], pair(lum[..., 0] - lum[..., 1]), pair(lum[..., 2] - lum[..., 1])], 2).reshape(n, 6)      # vert, et ce qui en diffère
        infos.append({'nom': nom, 'debut': len(tampon), 'sommets': n, 'indices': m})
        if nom in tourne:      # il ne tourne pas autour de la colonne : son milieu, et son axe
            milieu, axe = tourne[nom]
            infos[-1] |= {'pivot': [round(float(c), 4) for c in milieu * demi + [0, -SOL, CENTRE]], 'axe': [round(float(c), 5) for c in axe * demi]}
        tampon += octets(recul, 3) + octets(np.where(pos < 0, -2 * pos - 1, 2 * pos).T.ravel(), 3)
        tampon += b''.join(octets(ecart(y.astype(np.int64)).T.ravel(), 1) for y in (v['M'][qui], np.rint(N[qui] * 127), lum))
    marche = np.load(os.path.join(dossier, 'marche.npz'))      # où l'on marche (secrete_marche.py)
    ou = {'debut': len(tampon), 'large': int(marche['page'].shape[2]), 'long': int(marche['page'].shape[1]), 'coin': [round(float(c), 4) for c in marche['coin']], 'pas': float(marche['pas'])}
    tampon += marche['page'].tobytes()
    entete = json.dumps({'marche': ou, 'boite': [*map(float, bas), grain], 'K': [round(k, 5) for k in K], 'centre': [0, 0, CENTRE], 'parts': infos,
                         'matieres': [{'c': [round(c, 4) for c in m['couleur']], 'e': [round(c * m['force'], 4) for c in m['lueur']], 'g': m['genre'], 'm': m['metal'], 'r': m['rugueux'], 'd': dessin(m)} for m in matieres]}, separators=(',', ':')).encode()
    entete += b' ' * (-len(entete) % 4)
    os.makedirs(sortie, exist_ok=True)
    fichier = os.path.join(sortie, 'salle.bin.gz')
    with open(fichier, 'wb') as s:
        s.write(gzip.compress(struct.pack('<I', len(entete)) + entete + tampon, 9, mtime=0))
    print(f"  {sum(i['indices'] for i in infos) // 3} triangles, {sum(i['sommets'] for i in infos)} points, {len(tampon) / 1e6:.1f} Mo, compressé {os.path.getsize(fichier) / 1e6:.2f} Mo, K = {K}")


def triangles(dossier):
    P, _, M, _, matieres, _ = modele(dossier)
    verre = np.array([m['genre'] == VERRE for m in matieres])[M]
    P = P.copy()
    P[verre] = 0      # il ne cache rien : on voit derrière
    P.astype('<f4').tofile(os.path.join(dossier, 'triangles.f32'))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    etape, dossier, *suite = sys.argv[sys.argv.index('--') + 1:]
    if etape == 'triangles':
        triangles(dossier)
    elif etape == 'lumiere':
        lumiere(dossier, int(suite[0]))
    else:
        fichiers(dossier, suite[0])
