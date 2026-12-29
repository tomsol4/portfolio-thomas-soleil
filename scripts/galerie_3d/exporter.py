"""Écrit les fichiers de la visite en 3D (regards/galerie/) à partir de la maison et de sa lumière. Sans Blender : lancé
par scripts/galerie.py avec le Python livré dans Blender (numpy) et Pillow (.tools/python).

    exporter.py <dossier de la cuisson> <réduction des cartes>

    geometrie/*.bin    géométrie de chaque salle, rangée pour le voyage (emballage.py) ; une partie des feuilles du cloître à part
    plan.json          salles, passages, photos, matières, lumières, textes ; ce que contient chaque .bin, dans l'ordre
    lumiere/*.webp     par salle, en gris, la clarté du jour (en deux tailles) et celle des lampes ; en tout petit, leur teinte
                       (elle change lentement) ; l'eau du bassin sur les voûtes
    ciel.webp          le ciel au-dessus du cloître
    apercus.webp       toutes les photos en tout petit : aucun cadre n'est vide pendant que les vraies photos arrivent
    accrochage.json    photos accrochées (lu par build.py, qui garde leurs exports web)
"""
import gzip
import hashlib
import json
import math
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ICI = Path(__file__).resolve().parent
ROOT = ICI.parents[1]
sys.path[:0] = [str(ICI), str(ROOT / '.tools' / 'python')]
import numpy as np
from PIL import Image, ImageDraw

import architecture as A
import emballage as E
from batir import PLINTHE, norm
sys.path.insert(0, str(ROOT / 'scripts'))
from contact_form import FORM_ACTION

SITE = ROOT / 'regards' / 'galerie'
LUMA = np.array([0.2126, 0.7152, 0.0722])
# surfaces lisses, sans ombre nette à garder : le grain qui reste du calcul s'efface par un flou (en points de la carte)
PLAFONDS = {'chaux_berceau': 3.0}
QUALITE = 93
TEINTE = 8            # la teinte de la lumière : une carte huit fois plus petite que la clarté
JARDIN = 0.5          # la nuit, ce que reçoivent l'arbre et les fleurs, en part de leur lumière du jour
AVANT = 0.6           # la part des feuilles qui arrive avec le cloître ; les autres suivent, une fois la visite ouverte
# les positions sont des entiers sur une même grille pour toutes les salles : un point commun à deux salles tombe exactement au
# même endroit (un demi-millimètre, une puissance de deux : le calcul de la carte graphique est exact)
GRAIN = 2.0 ** -11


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
    somme, total = valeurs * poids[..., None], poids.astype(np.float64)
    for axe in (0, 1):
        flous = []
        for v in (somme, total):
            v = v if axe == 0 else v.swapaxes(0, 1)
            b = v.copy()
            for d in range(1, min(r, len(v) - 1) + 1):      # les deux voisins à la même distance ont le même poids
                k = math.exp(-0.5 * (d / sigma) ** 2)
                b[d:] += k * v[:-d]
                b[:-d] += k * v[d:]
            flous.append(b if axe == 0 else b.swapaxes(0, 1))
        somme, total = flous
    return somme / np.maximum(total, 1e-12)[..., None], total > 1e-6


def parts(pans, cote):
    """À quel pan revient chaque point de la carte : son dessin, puis trois points tout autour, sans jamais empiéter sur le
    voisin (dans la petite carte des lampes, trois points à peine séparent deux murs). Donne (dessins, avec le tour)."""
    dessins = np.full((cote, cote), -1, np.int32)
    for k, p in enumerate(pans):
        uv = np.array(p['uv1']) * cote
        (x0, y0), (x1, y1) = np.maximum(np.floor(uv.min(0)).astype(int) - 1, 0), np.minimum(np.ceil(uv.max(0)).astype(int) + 1, cote)
        dessin = Image.new('1', (int(x1 - x0) * 4, int(y1 - y0) * 4))
        trait = ImageDraw.Draw(dessin)
        for f in p['faces']:
            trait.polygon([((uv[i][0] - x0) * 4, (uv[i][1] - y0) * 4) for i in f], fill=1)
        masque = np.asarray(dessin, np.float32).reshape(y1 - y0, 4, x1 - x0, 4).mean((1, 3)) > 0.5
        dessins[y0:y1, x0:x1][masque] = k
    tout = dessins.copy()
    for _ in range(3):
        avant = np.pad(tout, 1, constant_values=-1)
        for dy, dx in ((0, 1), (2, 1), (1, 0), (1, 2)):
            voisin = avant[dy:dy + cote, dx:dx + cote]
            libre = (tout < 0) & (voisin >= 0)
            tout[libre] = voisin[libre]
    return dessins, tout


def reduire(carte, dessins, tout):
    """La carte en deux fois plus petit : chaque point ne mélange que la lumière d'un seul pan."""
    n = len(carte) // 2
    par4 = lambda a: a.reshape(n, 2, n, 2, *a.shape[2:]).swapaxes(1, 2).reshape(n, n, 4, *a.shape[2:])
    c, qui, poids = par4(carte), par4(tout), np.where(par4(dessins) >= 0, 1.0, 0.01)
    voix = np.stack([(poids * (qui == qui[..., k:k + 1])).sum(-1) for k in range(4)], -1)
    elu = np.take_along_axis(qui, voix.argmax(-1)[..., None], -1)
    garde = (qui == elu).astype(np.float32)
    return (c * (garde if c.ndim == 3 else garde[..., None])).sum(2) / (garde.sum(-1) if c.ndim == 3 else garde.sum(-1)[..., None])


def nettoyer(carte, plein, pans, cote, tout, adapte=False):
    """Le tour de chaque pan reprend la lumière de l'intérieur : au bord exact, le calcul déborde sur le mur voisin et
    laisse de petites taches dans les angles. Les plafonds perdent leur grain."""
    propre = carte.astype(np.float64)
    for k, p in enumerate(pans):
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
        # le grain de couleur du calcul s'efface ; la clarté, elle, ne bouge pas
        clarte = valeurs @ LUMA
        teinte, su = moyenne(valeurs, dedans, 2.0)
        su &= dedans & (clarte > 1e-6)
        valeurs[su] = teinte[su] * (clarte[su] / np.maximum(teinte[su] @ LUMA, 1e-9))[:, None]
        a, b = np.nonzero(su)
        propre[ys[a], xs[b]] = valeurs[su]
        sigma = PLAFONDS.get(p['matiere']) or (4.0 if p.get('doubleau') else None)
        if not sigma:      # le grain de clarté qui reste, à peine visible, s'efface aussi ; une ombre, même douce, dépasse ce seuil
            doux, connu = moyenne(valeurs, dedans, 3.0)
            ecart = np.abs(doux @ LUMA - valeurs @ LUMA) / np.maximum(doux @ LUMA, 1e-9)
            part_grain = (np.clip((0.07 - ecart) / 0.04, 0, 1) * (connu & dedans))[..., None]
            valeurs = valeurs + (doux - valeurs) * part_grain
            propre[np.ix_(ys, xs)] = np.where(part_grain > 0, valeurs, propre[np.ix_(ys, xs)])
        if p['matiere'] == 'chaux_voute':      # entre deux arcs, au coin des galeries, le calcul ne trouve plus du tout de lumière
            fond = np.median((valeurs @ LUMA)[dedans]) * 0.42
            lum = valeurs @ LUMA
            relevee = (lum ** 3 + fond ** 3) ** (1 / 3)
            noir = np.clip(1 - lum / fond, 0, 1)[..., None]
            moyen = np.median(valeurs[dedans], 0) / np.median(lum[dedans])
            valeurs = np.where(dedans[..., None], (valeurs / np.maximum(lum, 1e-9)[..., None] * (1 - noir) + moyen * noir) * relevee[..., None], valeurs)
            propre[np.ix_(ys, xs)] = np.where(dedans[..., None], valeurs, propre[np.ix_(ys, xs)])
        doux, connu = moyenne(valeurs, dedans, sigma or 2.5)
        autour = tout[ici] == k      # et trois points au-delà : la page lit la carte en débordant un peu
        autour[dehors] = False
        autour[:, (np.arange(x0, x1) < 0) | (np.arange(x0, x1) >= cote)] = False
        change = connu & autour & (np.ones_like(dedans) if sigma else ~dedans)
        a, b = np.nonzero(change)
        propre[ys[a], xs[b]] = doux[a, b]
        if adapte and (part := couvert(p)):
            a, b = np.nonzero(autour)
            propre[ys[a], xs[b]] = oeil(propre[ys[a], xs[b]], part)
    return propre.astype(np.float32)


def coudre(carte, pans, cote, d=4):
    """Une surface qui fait le tour de la salle (la coupole) se rejoint elle-même : sa lumière aussi, sans couture."""
    for p in pans:
        S, uv = np.array(p['sommets']), np.array(p['uv1']) * cote
        axe = int(np.argmax(uv.max(0) - uv.min(0)))
        a0, a1 = uv[:, axe].min(), uv[:, axe].max()
        debut, fin = S[uv[:, axe] < a0 + 0.01], S[uv[:, axe] > a1 - 0.01]
        if a1 - a0 < 8 * d or any(np.abs(debut - q).max(1).min() > 1e-3 for q in fin):
            continue
        c = carte if axe == 0 else carte.transpose(1, 0, 2)
        rangs = slice(max(int(uv[:, 1 - axe].min()) - 3, 0), int(uv[:, 1 - axe].max()) + 4)
        i0, i1 = int(round(a0)), int(round(a1)) - 1
        g, r = c[rangs, i0 + d].copy(), c[rangs, i1 - d].copy()
        for colonne, place in [(i0 + j, d + 1 + j) for j in range(-3, d)] + [(i1 + j, d + j) for j in range(1 - d, 4)]:
            if 0 <= colonne < cote:
                c[rangs, colonne] = r + (g - r) * place / (2 * d + 1)
        yield p


def adoucir_teinte(carte, plein, pans, cote, r=14):
    """La couleur de la lumière des lampes change lentement : on efface les taches verdâtres ou rougeâtres laissées par le
    calcul, surface par surface, sans toucher à la clarté."""
    def flou(a):
        for axe in (0, 1):
            for _ in range(3):
                b = np.cumsum(np.pad(a, [(r + 1, r) if i == axe else (0, 0) for i in range(a.ndim)]), axe, dtype=np.float64)
                n = a.shape[axe]
                a = (np.take(b, np.arange(2 * r + 1, 2 * r + 1 + n), axe) - np.take(b, np.arange(n), axe)) / (2 * r + 1)
        return a
    for p in pans:
        u = np.array(p['uv1']) * cote
        (x0, y0), (x1, y1) = np.maximum(np.floor(u.min(0)).astype(int) - 2, 0), np.minimum(np.ceil(u.max(0)).astype(int) + 2, cote)
        if min(x1 - x0, y1 - y0) < 8:
            continue
        c, m = carte[y0:y1, x0:x1], plein[y0:y1, x0:x1].astype(np.float64)
        lum = c @ LUMA
        haut, bas = flou(c * m[..., None]), flou(lum * m)
        ici = bas > 1e-9
        c[ici] = (haut[ici] / bas[ici][:, None] * lum[ici][:, None]).astype(c.dtype)


def pied_de_mur(musee, j, lire):
    """La lumière qui tombe au pied d'un mur, dans chaque couche : le joint d'ombre s'y accorde."""
    p, q = (np.array(v) for v in j['pied'][:2])
    d = q - p
    pres = []
    for pan in musee.pans:
        if pan['salle'] == j['salle'] and pan['matiere'] == j['fond'] and np.dot(pan['normales'][0], j['pied'][3]) > 0.99:
            for s, uv in zip(pan['sommets'], pan['uv1']):
                t = np.dot(np.array(s) - p, d) / np.dot(d, d)
                if -0.01 < t < 1.01 and abs(s[1] - PLINTHE) < 1e-3 and math.dist((s[0], s[2]), (p[0] + t * d[0], p[2] + t * d[2])) < 5e-3:
                    pres.append((t, uv))
    if len(pres) < 2:
        return None
    (t0, a), (t1, b) = min(pres), max(pres)
    return [np.mean([lire(j['salle'], couche, [a[i] + (b[i] - a[i]) * k / 10 for i in (0, 1)]) for k in range(1, 10)], 0) for couche in ('jour', 'lampes')]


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


def lire_ciel():
    """Le ciel photographié (.hdr de Poly Haven, CC0), du zénith à un peu sous l'horizon."""
    raw = (ROOT / '.tools/hdri/kloofendal_48d_partly_cloudy_puresky_2k.hdr').read_bytes()
    i = raw.index(b'\n\n') + 2
    j = raw.index(b'\n', i)
    _, h, _, w = raw[i:j].split()
    h, w, p = int(h), int(w), j + 1
    lignes = int(h * 0.53)
    out = np.zeros((lignes, w, 4), np.uint8)
    for y in range(lignes):
        p += 4
        for c in range(4):
            x = 0
            while x < w:
                n = raw[p]
                p += 1
                if n > 128:
                    out[y, x:x + n - 128, c] = raw[p]
                    p, x = p + 1, x + n - 128
                else:
                    out[y, x:x + n, c] = np.frombuffer(raw, np.uint8, n, p)
                    p, x = p + n, x + n
    return out[..., :3].astype(np.float32) * np.exp2(out[..., 3:4].astype(np.float32) - 136), lignes / h


def couvert(piece):
    """1 sous les arcades et dans le porche, 0 dans la cour et dans les autres salles."""
    if piece['salle'] not in ('hall', 'porche'):
        return 0.0
    x, _, z = np.mean(piece['sommets'], axis=0)
    if np.mean([v[1] for v in piece['sommets']]) > 5.6:      # le clocher et les toits sont dehors
        return 0.0
    return float(np.clip((max(abs(x), abs(z), *[0.0]) - 5.95) / 0.7, 0, 1))


def grand_jour(recu, infos):
    """L'arbre, les pots et le bougainvillier de la cour sont peints pour deux fois le soleil des murs : le jour, ils gardent cet
    éclat. La nuit, les lanternes seules n'en laisseraient que des ombres noires : des projecteurs de jardin, que l'on ne voit
    pas, les éclairent doucement. recu : (points, jour et lampes, rouge vert bleu)."""
    lampes = infos.get('lampes', (1, 1.1))[0]
    recu = recu.copy()
    recu[:, 1] += recu[:, 0] * JARDIN
    recu[:, 0] = np.maximum(recu[:, 0] * (1 + lampes) - recu[:, 1] * lampes, recu[:, 0])
    return recu


def oeil(E, part=1.0):
    """Sous les arcades, l'œil s'habitue à l'ombre : on la relève, et on calme l'orangé des rebonds. Le soleil ne change pas."""
    if not part:
        return E
    L = (E @ LUMA)[..., None]
    ombre = np.exp(-L / 0.24)
    neutre = L * np.array([1.045, 1.0, 0.925])
    return E + ((E + (neutre - E) * 0.55 * np.exp(-L / 0.6)) * (1 + 1.5 * ombre) - E) * part


def image_web(rgb, K, fichier, qualite=QUALITE):
    octets = np.rint(srgb(np.clip(rgb / K, 0, 1)) * 255).astype(np.uint8)
    Image.fromarray(octets, 'RGB').save(fichier, quality=qualite, method=5, use_sharp_yuv=True)
    return fichier.stat().st_size


def image_grise(L, K, fichier, qualite=QUALITE):
    """La clarté seule, sous une racine : autant de nuances dans l'ombre qu'au soleil."""
    Image.fromarray(np.rint(np.sqrt(np.clip(L / K, 0, 1)) * 255).astype(np.uint8), 'L').save(fichier, quality=qualite, method=5)
    return fichier.stat().st_size


def teinter(nette, L, dessins, tout, f):
    """La teinte de la lumière (rouge et bleu, rapportés à la clarté), f fois plus petite. Le WebP des photos mêle les couleurs
    des points voisins : les murs en gardaient des taches roses et vertes. Ici chaque point est ajusté pour que la carte,
    agrandie par la carte graphique, retombe au plus près de l'original."""
    cote, n = len(L), len(L) // f
    bloc = lambda v: v.reshape(n, f, n, f).sum((1, 3))
    w = np.where(dessins >= 0, 1.0, np.where(tout >= 0, 0.15, 0.0)) * np.sqrt(np.maximum(L, 0))
    poids = bloc(w)
    la = poids > 1e-3
    couches = []

    def bornes(r):      # la plus petite et la plus grande teinte que l'on trouve vraiment autour de chaque point
        bas, haut = (np.where(w > 0, r, x).reshape(n, f, n, f) for x in (np.inf, -np.inf))
        bas, haut = np.pad(bas.min((1, 3)), 1, mode='edge'), np.pad(haut.max((1, 3)), 1, mode='edge')
        autour = lambda v, quoi: quoi([v[1 + y:n + 1 + y, 1 + x:n + 1 + x] for y in (-1, 0, 1) for x in (-1, 0, 1)], axis=0)
        return autour(bas, np.min), autour(haut, np.max)
    for k, neutre in ((0, 1.0), (2, 1.0)):
        r = nette[..., k] / np.maximum(L, 1e-6)
        t = np.where(la, bloc(r * w) / np.maximum(poids, 1e-6), 0.0)
        connu = la.astype(np.float64)
        for _ in range(3):      # autour des surfaces, la même teinte continue
            v, c = (sum(np.roll(a, d, x) for d, x in ((1, 0), (-1, 0), (1, 1), (-1, 1))) for a in (t * connu, connu))
            t = np.where(connu > 0, t, v / np.maximum(c, 1e-9))
            connu = np.where(connu > 0, 1.0, (c > 0) * 1.0)
        t = np.where(connu > 0, t, neutre)
        mini, maxi = bornes(r)
        for _ in range(4):
            grand = np.asarray(Image.fromarray(t.astype(np.float32)).resize((cote, cote), Image.BILINEAR))
            t = np.where(la, np.clip(t + bloc((r - grand) * w) / np.maximum(poids, 1e-6), mini, maxi), t)      # sans dépasser : à côté d'un mur rouge, un bord blanc virait au vert
        couches.append(t)
    dedans = np.stack(couches)[:, la]
    bas, haut = (float(np.percentile(dedans, p)) for p in (0.02, 99.98))
    return [np.clip((t - bas) / (haut - bas), 0, 1) for t in couches], [round(bas, 4), round(haut - bas, 4)]


def souder(pans):
    """Deux surfaces qui se touchent reçoivent les mêmes points le long de leur bord commun. Sinon la carte graphique laisse
    entre elles, par endroits, une fente d'un pixel par où l'on voit le ciel."""
    cle = lambda p: tuple(int(round(c / GRAIN)) for c in p)
    points = {}
    for p in pans:
        for s in p['sommets']:
            points.setdefault(cle(s), s)
    cles, P = list(points), np.array(list(points.values()), float)
    cases, connus = {}, {}
    for i, c in enumerate(np.floor(P * 2).astype(int).tolist()):
        cases.setdefault(tuple(c), []).append(i)

    def entre(a, b):
        """Les points posés sur le segment de a à b, dans l'ordre : (place entre 0 et 1, numéro)."""
        ka, kb = cle(a), cle(b)
        if (ka, kb) in connus:
            return connus[ka, kb]
        a, b = np.array(a, float), np.array(b, float)
        d, trouves = b - a, []
        long = math.sqrt(float(d @ d))
        bas, haut = np.floor((np.minimum(a, b) - 2e-4) * 2).astype(int), np.floor((np.maximum(a, b) + 2e-4) * 2).astype(int)
        ids = [i for x in range(bas[0], haut[0] + 1) for y in range(bas[1], haut[1] + 1) for z in range(bas[2], haut[2] + 1) for i in cases.get((x, y, z), ())]
        if long > 1e-3 and ids:
            w = P[ids] - a
            t = w @ d / long ** 2
            sur = (np.abs(w - t[:, None] * d).max(1) < 1.5e-4) & (t * long > 3e-4) & ((1 - t) * long > 3e-4)
            trouves = sorted((float(t[k]), ids[k]) for k in np.nonzero(sur)[0] if cles[ids[k]] not in (ka, kb))
        connus[ka, kb], connus[kb, ka] = trouves, [(1 - t, i) for t, i in reversed(trouves)]
        return trouves

    mele = lambda u, v, t: tuple(a + (b - a) * t for a, b in zip(u, v))
    sortie = []
    for p in pans:
        S, N, U, L = (list(p[k]) for k in ('sommets', 'normales', 'uv', 'uv1'))
        faces, neufs = [], {}

        def ajouter(i, j, t, k):
            if (i, j, k) not in neufs:
                neufs[i, j, k] = neufs[j, i, k] = len(S)
                S.append(tuple(P[k]))
                N.append(norm(mele(N[i], N[j], t)))
                U.append(mele(U[i], U[j], t))
                L.append(mele(L[i], L[j], t))
            return neufs[i, j, k]
        for f in p['faces']:
            f = tuple(f)
            bords = [[ajouter(f[c], f[(c + 1) % 3], t, k) for t, k in entre(S[f[c]], S[f[(c + 1) % 3]])] for c in range(3)]
            coupes = [c for c in range(3) if bords[c]]
            if not coupes:
                faces.append(f)
            elif len(coupes) == 1:      # en éventail depuis le coin d'en face
                c = coupes[0]
                suite = [f[c], *bords[c], f[(c + 1) % 3]]
                faces += [(f[(c + 2) % 3], i, j) for i, j in zip(suite, suite[1:])]
            else:      # en étoile autour du milieu
                centre = len(S)
                for liste in (S, N, U, L):
                    liste.append(tuple(sum(v) / 3 for v in zip(*(liste[i] for i in f))))
                suite = [i for c in range(3) for i in (f[c], *bords[c])]
                faces += [(centre, i, j) for i, j in zip(suite, suite[1:] + suite[:1])]
        sortie.append({**p, 'sommets': S, 'normales': N, 'uv': U, 'uv1': L, 'faces': faces})
    print(f"  arêtes soudées : {sum(len(p['faces']) for p in pans)} → {sum(len(p['faces']) for p in sortie)} triangles")
    return sortie


def formats_de(o, tirages, maximum):
    """Les formats standard qui ont les proportions de la photo, ou s'en approchent le plus."""
    r = max(o['w'], o['h']) / min(o['w'], o['h'])
    ecart = lambda f: abs(math.log(f['taille'][1] / f['taille'][0] / r))
    proche = min(map(ecart, tirages['formats']))
    return [i for i, f in enumerate(tirages['formats']) if ecart(f) < proche + 0.02 and f['taille'][1] <= maximum]


def main():
    cuisson, reduction = Path(sys.argv[1]), float(sys.argv[2])
    musee = A.cartes(A.Musee(), reduction)
    descriptions = {cle_export(k): v for k, v in json.loads((ROOT / 'data/photo-descriptions.json').read_text(encoding='utf-8')).items()}
    cartels = json.loads((ROOT / 'data/galerie-cartels.json').read_text(encoding='utf-8'))
    tirages = json.loads((ROOT / 'data/tirages.json').read_text(encoding='utf-8'))
    connues = {o['photo'].removeprefix('projet_perso_') for o in musee.oeuvres}
    if inconnues := ({*tirages['pas_en_vente']} | {*tirages['grand_maximum']}) - connues:
        print('  Attention, data/tirages.json parle de photos qui ne sont pas accrochées :', ', '.join(sorted(inconnues)))
    dossier = SITE / 'lumiere'
    dossier.mkdir(parents=True, exist_ok=True)
    for vieux in dossier.glob('*.webp'):
        vieux.unlink()

    # ---------- Lumière ----------
    cartes, lumieres, poids = {}, {}, 0

    def une_carte(salle, couche):
        carte, plein = np.load(cuisson / f'{salle}_{couche}.npy'), np.load(cuisson / f'{salle}_{couche}_plein.npy')
        cote = len(carte)
        pans = [p for p in musee.pans if p['salle'] == salle]
        # les tirages ont aussi leur place sur la carte : sans eux, la teinte de leurs bords blancs serait devinée d'après les voisins
        tirages = [{'uv1': o['uv1'], 'faces': [(0, 1, 2, 3)]} for o in musee.oeuvres if o['salle'] == salle]
        dessins, tout = parts(pans + tirages, cote)
        carte = nettoyer(carte, plein, pans, cote, tout, couche == 'jour')
        cousus = len(list(coudre(carte, pans, cote)))
        if couche == 'lampes':
            adoucir_teinte(carte, plein, pans, cote)
        lum = carte[plein] @ LUMA
        # la plus forte lumière gardée : au-delà, tout est blanc à l'écran, et les ombres y gagnent en finesse
        K = float(min(max(np.percentile(lum, 99.95) * 1.05, 0.02), 6.5 / musee.salles[salle]['expo'][0]))
        nette = (carte * np.minimum(1, K / np.maximum(carte.max(-1, keepdims=True), 1e-6))).astype(np.float32)      # écrêter sans changer la teinte
        clarte = nette @ LUMA
        a, b = image_grise(clarte, K, dossier / f'{salle}-{couche}.webp'), 0
        teinte, gamme = teinter(nette, clarte, dessins, tout, TEINTE * cote // musee.salles[salle]['cote'])
        infos = {'fichier': f'lumiere/{salle}-{couche}.webp', 'legere': f'lumiere/{salle}-{couche}.webp', 'K': round(K, 4), 'mediane': round(float(np.median(lum)), 4), 'teinte': gamme}
        if couche == 'jour':      # celle des lampes est déjà petite
            infos['legere'] = f'lumiere/{salle}-jour-legere.webp'
            b = image_grise(reduire(clarte, dessins, tout), K, dossier / f'{salle}-jour-legere.webp')
        return carte, infos, a + b, teinte, f'  {salle:9s} {couche:6s} {cote:4d} px  K = {K:6.2f}  médiane {np.median(lum):.3f}  {a / 1024:6.0f} + {b / 1024:4.0f} Ko' + (f'  {cousus} tours refermés' if cousus else '')

    paires = [(salle, couche) for salle in musee.salles for couche in ('jour', 'lampes')]
    teintes = {}
    with ThreadPoolExecutor(4) as equipe:      # quatre cartes à la fois
        for (salle, couche), (carte, infos, octets, teinte, ligne) in zip(paires, equipe.map(lambda p: une_carte(*p), paires)):
            cartes[salle, couche] = carte
            lumieres.setdefault(salle, {})[couche] = infos
            teintes.setdefault(salle, []).append(teinte)
            poids += octets
            print(ligne)
    for salle, quatre in teintes.items():      # quatre cartes de teinte dans une image : rouge et bleu du jour, puis des lampes
        fichier = dossier / f'{salle}-teinte.webp'
        Image.fromarray(np.rint(np.block(quatre) * 255).astype(np.uint8), 'L').save(fichier, quality=95, method=6)
        poids += fichier.stat().st_size
        musee.salles[salle]['teinte'] = f'lumiere/{salle}-teinte.webp'
        del musee.salles[salle]['cote']
    masque = np.clip(np.load(cuisson / 'hall_eau.npy'), 0, 1)
    masque = masque / max(np.percentile(masque, 99.9), 1e-3)
    Image.fromarray(np.rint(np.clip(masque, 0, 1) * 255).astype(np.uint8), 'L').save(dossier / 'hall-eau.webp', quality=80, method=5)
    ciel, hauteur = lire_ciel()
    K_ciel = 4.0
    ciel *= np.minimum(1, K_ciel / np.maximum(ciel.max(-1, keepdims=True), 1e-6))
    poids += image_web(ciel, K_ciel, SITE / 'ciel.webp', 88)
    print(f'  cartes et ciel : {poids / 1024 / 1024:.1f} Mo')

    def lire(salle, couche, uv):
        c = cartes[salle, couche]
        x, y = min(int(uv[0] * len(c)), len(c) - 1), min(int(uv[1] * len(c)), len(c) - 1)
        return c[y, x]

    # ---------- Géométrie : tout est ramené à des entiers, à partir du coin de sa salle ----------
    soudes = souder(musee.pans)
    maillages, objets, ramures, total = [], [], [], 0
    geometrie = SITE / 'geometrie'
    geometrie.mkdir(exist_ok=True)
    for vieux in geometrie.glob('*.bin'):
        vieux.unlink()
    empreinte = hashlib.sha256()

    def boite(salle):
        pts = np.array([v for p in musee.pans + musee.pieces if p['salle'] == salle for v in p['sommets']] + [q['p'] for q in musee.feuilles if q['salle'] == salle])
        bas = np.floor((pts.min(0) - 0.2) / GRAIN) * GRAIN
        assert np.max(pts.max(0) + 0.2 - bas) < 65535 * GRAIN, f'{salle} : trop grande pour la grille des positions'
        return bas

    def positions(liste, bas):
        return (np.rint(np.array(liste) / GRAIN) - np.rint(bas / GRAIN)).astype(np.int64)

    entiers = lambda liste: np.rint(np.array(liste) * 127).astype(np.int64)
    empreinte_de = lambda tampon: (empreinte.update(tampon), len(tampon))[1]

    racine = lambda e, K: np.rint(np.sqrt(np.clip(np.asarray(e) / K, 0, 1)) * 255).astype(np.uint8)
    for salle, infos in musee.salles.items():
        tampon = bytearray()
        bas = boite(salle)
        infos['boite'] = [*map(float, bas), GRAIN]
        for nom in A.MATIERES:
            pans = [p for p in soudes if p['salle'] == salle and p['matiere'] == nom]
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
            grand = len(pos) >= 65536
            tampon += E.positions(positions(pos, bas)) + E.normales(entiers(nor)) + E.matiere(np.array(uv)) + b''.join(E.colonne(np.rint(np.array(uv1)[:, k] * 65535), 2) for k in (0, 1)) + E.colonne(idx, 4 if grand else 2)
            maillages.append({'salle': salle, 'matiere': nom, 'sommets': len(pos), 'indices': len(idx), 'grand': grand})
        # objets : la lumière est à leurs sommets
        pieces = [p for p in musee.pieces if p['salle'] == salle]
        recu = np.load(cuisson / f'{salle}_objets.npy') if pieces else np.zeros((1, 2, 3))
        k = 0
        for p in pieces:
            n = len(p['sommets'])
            if salle == 'hall' and not couvert(p):
                recu[k:k + n] = grand_jour(recu[k:k + n], infos)
            if 'tamise' in p:
                couleur, ampoule = p['tamise']
                haut = np.array(p['sommets'])[:, 1]
                recu[k:k + n, 1] += np.array(couleur) * (0.45 + 0.65 * np.exp(-((haut - ampoule) / 0.12) ** 2))[:, None]
            recu[k:k + n, 0] = oeil(recu[k:k + n, 0], couvert(p))
            k += n
        Kj, Kl = (float(np.percentile(recu[:, i] @ LUMA, 99.5)) * 1.1 + 0.02 for i in (0, 1))
        groupes, k = {}, 0
        for p in pieces:
            n = len(p['sommets'])
            groupes.setdefault(p['matiere'], []).append((p, recu[k:k + n]))
            k += n
        assert not pieces or k == len(recu), f'{salle} : la cuisson ne correspond plus aux objets'
        for nom, liste in groupes.items():
            pos, nor, uv, lj, ll, idx = [], [], [], [], [], []
            for p, r in liste:
                base = len(pos)
                pos += p['sommets']
                nor += p['normales']
                uv += p['uv']
                lj.append(r[:, 0])
                ll.append(r[:, 1])
                idx += [base + i for f in p['faces'] for i in f]
            grand = len(pos) >= 65536
            tampon += E.positions(positions(pos, bas)) + E.normales(entiers(nor)) + E.matiere(np.array(uv))
            tampon += b''.join(E.couleurs(racine(np.concatenate(l), K), E.CLARTE_OBJET, E.TEINTE_OBJET) for l, K in ((lj, Kj), (ll, Kl))) + E.colonne(idx, 4 if grand else 2)
            objets.append({'salle': salle, 'matiere': nom, 'sommets': len(pos), 'indices': len(idx), 'K': [round(Kj, 4), round(Kl, 4)], 'grand': grand})
        feuilles = [q for q in musee.feuilles if q['salle'] == salle]
        if feuilles:
            recu = np.load(cuisson / f'{salle}_feuilles.npy')
            if salle == 'hall':
                recu = grand_jour(recu, infos)
            Kj, Kl = (float(np.percentile(recu[:, i] @ LUMA, 99.5)) * 1.1 + 0.02 for i in (0, 1))
            ordre = np.random.default_rng(3).permutation(len(feuilles))      # les premières suffisent à l'arbre ; les autres l'épaississent
            avant = round(len(ordre) * AVANT)
            for rangs, part in (([0, AVANT], ordre[:avant]), ([AVANT, 1], ordre[avant:])) if len(ordre) > 5000 else (([0, 1], ordre),):
                P = np.rint(positions([feuilles[i]['p'] for i in part], bas) / 4).astype(np.int64)      # à deux millimètres près
                file = E.le_long(P)
                part, P = part[file], P[file]
                q = [feuilles[i] for i in part]
                axe = E.octaedre(np.array([v['axe'] for v in q]))
                u, v = E.repere(E.deplier(axe))
                cote_ = np.array([f['cote'] for f in q])
                tour = np.rint(np.arctan2((cote_ * v).sum(1), (cote_ * u).sum(1)) / (2 * math.pi) * 256).astype(np.int64) % 256
                paquet = E.positions(P) + E.colonne(axe[:, 0], 1) + E.colonne(axe[:, 1], 1) + E.colonne(tour, 1)
                paquet += E.colonne(np.rint(np.array([f['long'] for f in q]) * 1000), 1) + E.colonne(np.rint(np.array([f['large'] for f in q]) * 5000), 1)
                paquet += b''.join(E.couleurs(racine(recu[part, i], K), E.CLARTE_FEUILLE, E.TEINTE_FEUILLE) for i, K in enumerate((Kj, Kl)))
                paquet += E.colonne([f.get('genre', 0) for f in q], 1)      # l'espèce : olivier, bougainvillier, sa fleur, citronnier
                infos_ = {'salle': salle, 'nombre': len(q), 'rangs': rangs, 'K': [round(Kj, 4), round(Kl, 4)]}
                if rangs[0]:
                    infos_['fichier'] = f'geometrie/{salle}-feuilles.bin'
                    (SITE / infos_['fichier']).write_bytes(paquet)
                    total += empreinte_de(paquet)
                else:
                    tampon += paquet
                ramures.append(infos_)
        fichier = geometrie / f'{salle}.bin'
        fichier.write_bytes(tampon)
        total += empreinte_de(bytes(tampon))
        infos['geometrie'] = f'geometrie/{salle}.bin'
        print(f'  {salle:9s} géométrie {len(gzip.compress(tampon)) / 1024:.0f} Ko à télécharger')

    # ---------- Photos ----------
    oeuvres, sans_texte = [], []
    for o in musee.oeuvres:
        points = [(a, b) for a in (0.2, 0.35, 0.5, 0.65, 0.8) for b in (0.2, 0.35, 0.5, 0.65, 0.8)]
        q = o['uv1']
        moyen = lambda couche: np.mean([lire(o['salle'], couche, [q[0][k] + (q[1][k] - q[0][k]) * a + (q[3][k] - q[0][k]) * b for k in (0, 1)]) for a, b in points], axis=0)
        texte = descriptions.get(o['photo'], '')
        if not texte:
            sans_texte.append(o['photo'])
        court = o['photo'].removeprefix('projet_perso_')
        cartel = {**cartels['salles'].get(o['salle'], {}), **cartels['photos'].get(court, {})}
        if court == musee.choix['salles'][o['salle']].get('maitresse', ''):
            musee.salles[o['salle']]['maitresse'] = o['id']
        maximum = tirages['grand_maximum'].get(court, 1e9)
        vente = formats_de(o, tirages, maximum) if tirages['en_vente'] and court not in tirages['pas_en_vente'] else []
        oeuvres.append({'id': o['id'], 'cartel': {k: v for k, v in cartel.items() if v}, 'salle': o['salle'], 'mur': o['mur'], 'photo': o['photo'], 'tailles': o['tailles'], 'description': texte,
                        'centre': arrondi(o['centre']), 'normale': arrondi(o['normale']), 'w': arrondi(o['w']), 'h': arrondi(o['h']), 'marge': arrondi(o['marge']),
                        'cadre': arrondi(o['cadre']), 'uv1': arrondi(q, 6), 'jour': arrondi(moyen('jour')), 'lampes': arrondi(moyen('lampes')), 'vente': vente})
    if sans_texte:
        print('  Sans description (data/photo-descriptions.json) :', *sans_texte, sep='\n    ')

    # d'où vient la lumière de chaque salle : le relief des murs s'éclaire du bon côté (x, y, z, force le jour, force la nuit)
    sources = {s: [] for s in musee.salles}
    for l in musee.lumieres:
        if l['type'] == 'spot':
            continue
        force = l['puissance'] * (4 if l['type'] == 'aire' else 1) / (4 * math.pi)
        sources[l['salle']].append([*arrondi(l['centre'], 3), round(force if l['jour'] else 0, 2), round(0 if l['jour'] else force, 2)])
    sources['hall'].append([0, 7, 0, 400, 0])
    for s in sources:
        sources[s] = sorted(sources[s], key=lambda v: -max(v[3:]))[:8]
        if not any(v[4] for v in sources[s]):
            zones = [p for z in musee.zones if z['salle'] == s for p in z['contour']]
            sources[s].append([round(sum(p[0] for p in zones) / len(zones), 2), 3.6, round(sum(p[1] for p in zones) / len(zones), 2), 0, 10])

    for salle, infos in musee.salles.items():
        infos.pop('densite', None)
        infos['zones'] = [z['contour'] for z in musee.zones if z['salle'] == salle]
    # le mur où l'on essaie un tirage : comment lire sa lumière en tout point (à partir du centre, vers la droite, vers le haut)
    t = musee.tirage
    x0, y0, z0 = t['centre']
    droite = -t['normale'][0]                                                  # vu de face, la droite est vers +z ou -z
    for p in musee.pans:
        if p['salle'] != 'salon' or any(abs(s[0] - x0) > 1e-3 for s in p['sommets']):
            continue
        A3 = np.array([[1, (s[2] - z0) * droite, s[1] - y0] for s in p['sommets']])
        if A3[:, 1].min() < 0 < A3[:, 1].max() and A3[:, 2].min() < 0 < A3[:, 2].max():
            sol = np.linalg.lstsq(A3, np.array(p['uv1']), rcond=None)[0]
            t['carte'] = [round(float(v), 7) for v in sol.ravel()]
    assert 'carte' in t, 'mur du tirage introuvable'
    m = np.array(t['carte']).reshape(3, 2)
    for couche in ('jour', 'lampes'):
        t[couche] = arrondi(np.mean([lire('salon', couche, m[0] + m[1] * a + m[2] * b) for a in (-0.4, 0, 0.4) for b in (-0.3, 0, 0.3)], axis=0))
    vue = 'projet_perso_' + musee.choix['vue']
    *places, place_vue = planche([o['photo'] for o in oeuvres] + [vue])
    for o, place in zip(oeuvres, places):
        o['apercu'] = place
    for f in [SITE / 'apercus.webp', SITE / 'ciel.webp', *sorted(dossier.glob('*.webp')), *sorted((SITE / 'matieres').glob('*.webp'))]:
        empreinte.update(f.read_bytes())
    soleils = {s['salle']: {'vers': arrondi(s['vers'], 5), 'couleur': s['couleur']} for s in musee.soleils}
    joints = []
    for j in musee.joints:
        clarte = pied_de_mur(musee, j, lire) or [np.full(3, lumieres[j['salle']][c]['mediane']) for c in ('jour', 'lampes')]
        joints.append({'salle': j['salle'], 'fond': j['fond'], 'quad': arrondi(j['quad']), 'jour': arrondi(clarte[0].tolist(), 4), 'lampes': arrondi(clarte[1].tolist(), 4)})
    plan = {'version': empreinte.hexdigest()[:10], 'visite': A.VISITE, 'oeil': A.OEIL, 'salles': musee.salles, 'passages': musee.passages, 'obstacles': musee.obstacles, 'lumieres': lumieres,
            'eau': {**musee.eau, 'masque': 'lumiere/hall-eau.webp', 'arbre': musee.arbre}, 'ciel': {'fichier': 'ciel.webp', 'K': K_ciel * A.CIEL, 'hauteur': round(hauteur, 5), 'colonne': 0.5947},
            'apercus': 'apercus.webp', 'sources': sources, 'soleils': soleils, 'cadres': A.CADRES, 'passe': A.PASSE,
            'matieres': {**A.MATIERES, 'vue': {'photo': vue, 'tailles': A.exports(vue)[0], 'apercu': place_vue, **musee.vue}},
            'maillages': maillages, 'objets': objets, 'ramures': ramures, 'joints': joints, 'lueurs': arrondi_liste(musee.lueurs), 'lanternes': arrondi_liste(musee.lanternes), 'faisceaux': arrondi_liste(musee.faisceaux),
            'textes': arrondi_liste(musee.textes), 'tirage': arrondi_dict(musee.tirage), 'tirages': {**{k: tirages[k] for k in ('formats', 'finitions')}, 'envoi': FORM_ACTION}, 'oeuvres': oeuvres}
    (SITE / 'plan.json').write_text(json.dumps(plan, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
    (SITE / 'accrochage.json').write_text(json.dumps([{'emplacement': o['id'], 'photo': o['photo'], 'tailles': o['tailles']} for o in oeuvres],
                                                     ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print(f"  géométrie {total / 1024:.0f} Ko, plan.json {(SITE / 'plan.json').stat().st_size / 1024:.0f} Ko, {len(oeuvres)} photos dont {sum(bool(o['vente']) for o in oeuvres)} en vente, version {plan['version']}")


def arrondi_dict(d):
    return {k: arrondi_dict(v) if isinstance(v, dict) else arrondi(v) for k, v in d.items()}


def arrondi_liste(l):
    return [arrondi_dict(d) for d in l]


if __name__ == '__main__':
    main()