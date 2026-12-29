"""Textures de la visite en 3D : chaux, pierre, terre cuite, marbre, chêne, lames de parquet, toile (regards/galerie/matieres/).

Dans chacune : vert, le ton (clair ou foncé) ; rouge et bleu, la pente du relief. Le WebP garde le vert bien plus net
que les deux autres : le dessin y est donc. La couleur vient de la page, qui dessine aussi les dalles et les lames une par
une : chacune prend un autre morceau de la texture, rien ne se répète.

Chaque texture existe en deux tailles : « legere » pour ouvrir la visite sans attendre, puis la fine.

Les matières viennent de vrais relevés de Poly Haven (CC0, .tools/textures) : « painted plaster wall », « marble 01 » (une
pierre calcaire veinée), « terracotta floor tiles », « grey oak veneer 01 », « oak wood planks ». Leurs joints à eux ne servent
pas : `tisser` recoud des morceaux pris entre deux joints ; les lames, elles, sont rangées une par ligne, pour que chaque
planche de la visite soit une vraie planche. Le marbre et la toile sont calculés ici.
La salle secrète a les siennes : matieres_secrete.py.
"""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / '.tools' / 'python'))
import numpy as np
from PIL import Image

SORTIE = ROOT / 'regards' / 'galerie' / 'matieres'
N = 1024


def nuage(pente, bas=1, haut=None, etire=(1.0, 1.0), sort=None):
    """Bruit qui se raccorde de tous les côtés : des ondes au hasard, plus faibles quand elles sont plus fines."""
    fy, fx = np.meshgrid(np.fft.fftfreq(N) * N * etire[0], np.fft.fftfreq(N) * N * etire[1], indexing='ij')
    f = np.hypot(fx, fy)
    f[0, 0] = 1
    force = f ** (-pente) * (f >= bas) * (f <= (haut or N))
    z = np.real(np.fft.ifft2(np.fft.fft2(sort.standard_normal((N, N))) * force))
    return (z - z.mean()) / z.std()


def scan(dossier, motif, mode='L', taille=N):
    """Un relevé de Poly Haven, réduit à `taille` points."""
    image = Image.open(next((ROOT / '.tools/textures' / dossier).glob(motif))).convert(mode)
    return np.asarray(image if image.width == taille else image.resize((taille, taille), Image.LANCZOS), np.float64) / 255


def pentes_de(dossier, taille=N):
    """La pente du relief, lue dans la carte de normales du relevé."""
    n = scan(dossier, '*_nor_gl_2k.jpg', 'RGB', taille) * 2 - 1
    z = np.maximum(n[..., 2], 0.3)
    return [-(p - p.mean()) for p in (n[..., 0] / z, -n[..., 1] / z)]


def passe_bas(g, ondes):
    """Ce qui varie lentement (moins de `ondes` fois d'un bord à l'autre)."""
    h, w = g.shape
    fy, fx = np.meshgrid(np.fft.fftfreq(h) * h, np.fft.fftfreq(w) * w, indexing='ij')
    return np.real(np.fft.ifft2(np.fft.fft2(g) * np.exp(-(np.hypot(fx, fy) / ondes) ** 2)))


def sans_grandes_taches(g, ondes):
    """Retire ce qui varie lentement : sur un grand mur, on verrait la même tache revenir."""
    z = g - passe_bas(g, ondes)
    return z / z.std()


def tisser(couches, permis, morceau, pas, graine):
    """couches : le ton, la pente en x, la pente en y. Une matière sans joints ni bords, à partir d'un relevé qui en a : des morceaux pris au hasard là où c'est permis, posés les
    uns sur les autres. Aux coutures, étroites, le contraste reste le même."""
    sort = np.random.default_rng(graine)
    h, w = permis.shape
    interdit = np.pad(~permis, ((0, morceau), (0, morceau)), 'wrap').astype(np.int64).cumsum(0).cumsum(1)
    interdit = np.pad(interdit, ((1, 0), (1, 0)))
    libre = interdit[morceau:morceau + h, morceau:morceau + w] - interdit[:h, morceau:morceau + w] - interdit[morceau:morceau + h, :w] + interdit[:h, :w] == 0
    places = np.argwhere(libre)
    assert len(places) > 50, 'pas de place entre les joints'
    bord = np.minimum(np.arange(morceau) + 0.5, morceau - np.arange(morceau) - 0.5) / (morceau / 2)
    dome = np.minimum(bord[:, None], bord[None]) ** 5
    combien = round(N / pas)
    somme, carres = np.zeros((len(couches), N, N)), np.zeros((N, N))
    for i in range(combien):
        for j in range(combien):
            y, x = places[sort.integers(len(places))]
            ys, xs = (np.arange(y, y + morceau) % h), (np.arange(x, x + morceau) % w)
            Y = (round(i * N / combien) + sort.integers(-pas // 6, pas // 6 + 1) + np.arange(morceau)) % N
            X = (round((j + 0.5 * (i % 2)) * N / combien) + sort.integers(-pas // 6, pas // 6 + 1) + np.arange(morceau)) % N
            ici, la = np.ix_(Y, X), np.ix_(ys, xs)
            retourne = sort.integers(0, 2, 2) * 2 - 1      # à l'endroit ou retourné, dans un sens et dans l'autre : la pente aussi
            for c, bout, signe in zip(couches, somme, (1, *retourne)):
                bout[ici] += c[la][::retourne[1], ::retourne[0]] * dome * signe
            carres[ici] += dome ** 2
    return somme / np.sqrt(carres)


def joints(taille, horizontaux, verticaux, marge):
    """Ce qui est permis entre des joints : `horizontaux`, leurs hauteurs ; `verticaux`, pour chaque rang, leurs places."""
    permis = np.ones((taille, taille), bool)
    for y in horizontaux:
        permis[np.arange(y - marge, y + marge + 1) % taille] = False
    for y0, y1, liste in zip(horizontaux, horizontaux[1:] + [horizontaux[0] + taille], verticaux):
        for x in liste:
            permis[np.ix_(np.arange(y0, y1) % taille, np.arange(x - marge, x + marge + 1) % taille)] = False
    return permis


def enregistrer(nom, ton, pentes, qualite=86, legere=80):
    """ton : 0,5 = la couleur de la matière ; pentes : en x, en y."""
    gx, gy = pentes
    k = 1 / np.sqrt(gx ** 2 + gy ** 2 + 1)
    image = Image.fromarray(np.rint(np.clip(np.stack([-gx * k * 0.5 + 0.5, ton, -gy * k * 0.5 + 0.5], -1), 0, 1) * 255).astype(np.uint8), 'RGB')
    poids = []
    for suite, im, q in (('', image, qualite), ('-legere', image.resize((image.width // 2, image.height // 2), Image.LANCZOS), legere)):
        fichier = SORTIE / f'{nom}{suite}.webp'
        im.save(fichier, quality=q, method=6)
        poids.append(fichier.stat().st_size / 1024)
    return f'  {nom:8s} {image.width} × {image.height}  {poids[0]:.0f} + {poids[1]:.0f} Ko'


def pentes_du_relief(relief):
    return (np.roll(relief, -1, 1) - np.roll(relief, 1, 1)) / 2, (np.roll(relief, -1, 0) - np.roll(relief, 1, 0)) / 2


# ---------- Les matières ----------
def chaux():
    """Le relevé d'un vrai mur enduit à la main, son relief et ses nuances."""
    fin = sans_grandes_taches(scan('painted_plaster_wall', '*_diff_2k.jpg'), 3)
    return enregistrer('chaux', 0.5 + 0.075 * np.clip(fin, -3, 3) + 0.03 * nuage(1.7, 2, 30, sort=np.random.default_rng(1)), pentes_de('painted_plaster_wall'))


def pierre():
    """Un calcaire clair et ses fines veines brunes."""
    g = scan('marble_01', '*_diff_2k.jpg', taille=2048)
    ton = g / passe_bas(g, 7) - 1
    permis = joints(2048, [423, 910, 1396, 2041], [[124, 951, 1422], [629, 1211, 1874], [136, 644, 1161, 1674], [41, 699, 1327]], 14)
    tache = passe_bas(np.minimum(ton, 0), 110)      # un trou trop marqué se reconnaîtrait d'une dalle à l'autre
    permis &= tache > np.percentile(tache, 0.12)
    ton, gx, gy = tisser([np.maximum(ton, -0.24), *pentes_de('marble_01', 2048)], permis, 380, 220, 3)
    nuances, grain = nuage(1.5, 2, 40, (1.6, 1.0), np.random.default_rng(4)), nuage(0.3, 120, 512, sort=np.random.default_rng(5))
    grain_x, grain_y = pentes_du_relief(grain * 0.05)
    return enregistrer('pierre', 0.5 + 1.75 * ton + 0.035 * nuances + 0.018 * grain, (gx * 1.6 + grain_x, gy * 1.6 + grain_y))


def terre():
    """Terre cuite : lisse et mate, piquée de petits trous."""
    g = scan('terracotta_floor_tiles', '*_diff_2k.jpg', taille=2048)
    ton = g / passe_bas(g, 14) - 1
    lignes = [0, 226, 456, 686, 913, 1140, 1368, 1596, 1822]
    ton, gx, gy = tisser([ton, *pentes_de('terracotta_floor_tiles', 2048)], joints(2048, lignes, [lignes] * 9, 16), 188, 100, 6)
    nuances = nuage(1.3, 3, 60, sort=np.random.default_rng(7))
    return enregistrer('terre', 0.5 + 0.62 * np.clip(ton, -0.7, 0.5) + 0.055 * nuances, (gx * 1.5, gy * 1.5))


def marbre():
    """Un marbre presque noir, veiné de blanc : des veines en biais, qui se rejoignent et s'éteignent, sur un fond nuageux."""
    sort = np.random.default_rng(33)
    y, x = np.mgrid[0:N, 0:N].astype(np.float64)

    def lire(champ, u, v):
        i, j = np.floor(u).astype(int), np.floor(v).astype(int)
        a, b = u - i, v - j
        lu = lambda q, p: champ[q % N, p % N]
        return (lu(j, i) * (1 - a) + lu(j, i + 1) * a) * (1 - b) + (lu(j + 1, i) * (1 - a) + lu(j + 1, i + 1) * a) * b

    def cassures(cases, force, grain, sens):
        """La distance, en points, au bord le plus proche entre des cellules penchées : une veine suit ces bords."""
        dx, dy = (nuage(2.0, 2, 90, sort=sort) * force + nuage(1.4, 24, 260, sort=sort) * grain for _ in range(2))
        u, v = (x + dx) / N * cases, (y + dy) / N * cases
        u, v = u + sens * v, v * 2      # en biais, et plus longues que larges : le motif se raccorde encore
        iu, iv = np.floor(u).astype(int), np.floor(v).astype(int)
        semis = sort.random((2 * cases, 2 * cases, 2))
        proches = []
        for q in (-1, 0, 1):
            for p in (-1, 0, 1):
                m, n = iv + q, iu + p
                tours = np.floor_divide(m, 2 * cases)      # un tour en hauteur décale aussi en largeur
                g = semis[m % (2 * cases), (n - sens * cases * tours) % cases]
                proches.append(np.stack([n + 0.1 + 0.8 * g[..., 0] - u, m + 0.1 + 0.8 * g[..., 1] - v], -1))
        P = np.stack(proches)
        d = (P ** 2).sum(-1)
        ordre = np.argsort(d, 0)[:2]
        A, B = (np.take_along_axis(P, ordre[k][None, ..., None], 0)[0] for k in (0, 1))
        return np.abs(((A + B) / 2 * (B - A)).sum(-1)) / np.maximum(np.sqrt(((B - A) ** 2).sum(-1)), 1e-6) * N / cases

    def veines(cases, finesse, force, grain, sens, rare):
        d = cassures(cases, force, grain, sens)
        presence = np.clip(nuage(1.9, 1, 12, sort=sort) * 0.6 + rare, 0, 1) ** 1.3
        large = finesse * (0.45 + 1.1 * np.clip(nuage(1.7, 2, 26, sort=sort) * 0.5 + 0.5, 0, 1.6))
        return (np.exp(-(d / large) ** 1.5) + 0.13 * np.exp(-d / (large * 6))) * presence
    grandes, moyennes, fines = veines(3, 3.4, 22, 1.1, 1, 0.55), veines(6, 1.5, 15, 1.2, 1, 0.45), veines(13, 0.75, 9, 1.0, -1, 0.35)
    fond = nuage(1.5, 2, 60, sort=sort)
    ton = 0.47 + 0.46 * grandes + 0.24 * moyennes + 0.11 * fines + 0.022 * fond
    return enregistrer('marbre', np.clip(ton, 0, 1), pentes_du_relief(nuage(1.4, 20, 200, sort=sort) * 0.02))


def chene():
    """Le fil du bois, sans ses grandes différences de ton : poutres, bancs, écorce."""
    fil = sans_grandes_taches(scan('grey_oak_veneer_01', '*_diff_2k.jpg'), 5)
    ondes = nuage(1.6, 2, 60, (0.7, 5.0), np.random.default_rng(8))
    pores = np.clip(nuage(0.2, 40, 512, (0.55, 7.0), np.random.default_rng(9)) - 1.1, 0, 2)
    return enregistrer('chene', 0.5 + 0.08 * np.clip(fil, -3, 3) + 0.05 * ondes - 0.09 * pores, pentes_du_relief(fil * 0.24 - pores * 0.38))


def lames():
    """Huit vraies lames de chêne, une par ligne (LAMES dans musee.js), avec leurs cernes et leurs nœuds."""
    g = scan('oak_wood_planks', '*_diff_2k.jpg', taille=2048)
    pentes = pentes_de('oak_wood_planks', 2048)
    bords = [(170, 321), (321, 474), (631, 792), (792, 953), (953, 1127), (1291, 1432), (1571, 1727), (1727, 1910)]
    ligne = lambda c, y0, y1: np.asarray(Image.fromarray(c[y0 + 3:y1 - 3].astype(np.float32)).resize((2048, 128), Image.LANCZOS), np.float64)
    tons = []
    for y0, y1 in bords:
        t = ligne(g, y0, y1)
        lent = passe_bas(np.concatenate([t, t[::-1]]), 5)[:128]      # l'aubier et les grandes ombres s'effacent à moitié
        tons.append(t / (lent * 0.7 + t.mean() * 0.3) - 1)
    ton = np.concatenate(tons)
    return enregistrer('lames', 0.5 + np.clip(ton * 1.35, -0.42, 0.42), [np.concatenate([ligne(p, *b) for b in bords]) * 1.3 for p in pentes], 80, 74)


def toile():
    """Du lin : des fils jamais tout à fait droits ni de même grosseur, dessus, dessous."""
    sort = np.random.default_rng(10)
    v, u = np.mgrid[0:N, 0:N] / N * 2 * np.pi
    F = 144
    uu, vv = u * F + 0.55 * nuage(1.3, 2, 60, (0.4, 3.0), sort), v * F + 0.55 * nuage(1.3, 2, 60, (3.0, 0.4), sort)
    gros_u, gros_v = nuage(0.6, 8, 160, (0.15, 6.0), sort), nuage(0.6, 8, 160, (6.0, 0.15), sort)
    a, b = np.cos(uu) * (1 + 0.22 * gros_u), np.cos(vv) * (1 + 0.22 * gros_v)
    croise = np.sign(np.sin(uu / 2) * np.sin(vv / 2))
    relief = np.where(croise > 0, a + 0.35 * b, b + 0.35 * a)
    return enregistrer('toile', 0.47 + 0.10 * relief + 0.035 * gros_u + 0.035 * gros_v, pentes_du_relief(relief * 0.55))


def main():
    SORTIE.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(4) as equipe:
        for ligne in equipe.map(lambda f: f(), (chaux, pierre, terre, marbre, chene, lames, toile)):
            print(ligne)


if __name__ == '__main__':
    main()
