"""Les matières de la salle secrète (regards/galerie/secrete/matieres.webp) : huit dessins l'un sous l'autre, calculés ici, sans photo.

    python scripts/galerie_3d/matieres_secrete.py

Comme dans matieres.py : vert, le ton ; rouge et bleu, la pente du relief. Le fil (du métal, du bois) suit la largeur de l'image.
secrete.py (DESSINS) dit quelle matière prend lequel, et à quelle taille ; secrete.js les pose.
"""
import sys
from concurrent.futures import ThreadPoolExecutor

from matieres import N, ROOT, nuage, pentes_du_relief
import numpy as np
from PIL import Image

SORTIE = ROOT / 'regards' / 'galerie' / 'secrete' / 'matieres.webp'
y, x = np.mgrid[0:N, 0:N].astype(np.float64)
doux = lambda a, b, v: (lambda t: t * t * (3 - 2 * t))(np.clip((v - a) / (b - a), 0, 1))


def cellules(cases, sort, force=0.0, hasard=0.8):
    """Des cellules au hasard, comme le grain d'un cuir : la distance à la plus proche graine, et au bord de la cellule."""
    dx, dy = (nuage(1.6, 2, 60, sort=sort) * force for _ in range(2))
    u, v = (x + dx) / N * cases, (y + dy) / N * cases
    i, j, semis = np.floor(u).astype(int), np.floor(v).astype(int), sort.random((cases, cases, 2))
    un, deux = np.full((N, N), 9.0), np.full((N, N), 9.0)
    for q in (-1, 0, 1):
        for p in (-1, 0, 1):
            g = semis[(j + q) % cases, (i + p) % cases]
            d = np.hypot(i + p + 0.5 + hasard * (g[..., 0] - 0.5) - u, j + q + 0.5 + hasard * (g[..., 1] - 0.5) - v)
            un, deux = np.minimum(un, d), np.where(d < un, un, np.minimum(deux, d))
    return un, deux - un


def rayures(combien, sort, long=(40, 420), penche=np.pi, large=0.8):
    """De fines rayures, un peu courbes, qui passent d'un bord à l'autre de l'image."""
    z = np.zeros((N, N))
    for _ in range(combien):
        l, a = sort.uniform(*long), sort.uniform(-penche, penche)
        t = np.linspace(0, 1, int(l * 2))
        c = a + sort.normal(0, 0.10) * (t - 0.5)
        px, py = sort.uniform(0, N) + np.cumsum(np.cos(c)) * 0.5, sort.uniform(0, N) + np.cumsum(np.sin(c)) * 0.5
        f = sort.uniform(0.25, 1) * np.sin(np.pi * t) ** 0.5
        for ox in (-1, 0, 1):
            for oy in (-1, 0, 1):
                qx, qy = np.rint(px).astype(int) + ox, np.rint(py).astype(int) + oy
                w = np.exp(-((qx - px) ** 2 + (qy - py) ** 2) / large ** 2)
                np.maximum.at(z, (qy % N, qx % N), w * f)
    return z


def brosse():      # un métal brossé : des fils très longs, quelques rayures plus franches
    s = np.random.default_rng(21)
    fil, large, franches = nuage(0.35, 5, 512, (0.5, 46), s), nuage(1.1, 3, 220, (1.0, 16), s), rayures(46, s, (120, 700), 0.05)
    return 0.5 + 0.075 * fil + 0.05 * large + 0.16 * franches, fil * 0.30 + large * 0.10 - franches * 0.5


def patine():      # un vieux laiton : des nuages d'oxyde, des piqûres, et des années de petites rayures
    s = np.random.default_rng(22)
    nuages, taches, trous, r = nuage(1.7, 2, 90, sort=s), np.clip(nuage(1.15, 7, 240, sort=s) - 0.9, 0, 2), np.clip(nuage(0.5, 40, 420, sort=s) - 2.2, 0, 1), rayures(420, s, (24, 260))
    return 0.53 + 0.065 * nuages - 0.13 * taches - 0.25 * trous + 0.17 * r, nuages * 0.4 - taches * 0.30 - trous * 1.6 - r * 0.55


def martele():      # le cuivre martelé : l'empreinte ronde de chaque coup
    s = np.random.default_rng(23)
    d, bord = cellules(15, s, 5, 0.75)
    nuages, r = nuage(1.5, 3, 120, sort=s), rayures(120, s, (20, 160))
    return 0.47 + 0.30 * np.clip(d, 0, 0.8) ** 2 + 0.05 * nuages + 0.07 * r, d ** 2 * 17 + nuages * 0.18 - r * 0.25


def laque():      # une peinture posée au pinceau, sa peau d'orange, ses petits éclats
    s = np.random.default_rng(24)
    peau, poils, nuages = nuage(0.7, 40, 240, sort=s), nuage(0.7, 5, 380, (0.6, 20), s), nuage(1.7, 2, 40, sort=s)
    eclats, r = doux(2.55, 2.75, nuage(1.05, 14, 300, sort=s)), rayures(90, s, (20, 220))
    return 0.51 + 0.05 * nuages + 0.035 * poils + 0.022 * peau - 0.24 * eclats + 0.11 * r, peau * 0.30 + poils * 0.22 - eclats * 2.2 - r * 0.45


def noyer():      # les cernes en ogive, les fibres, et les pores : de courts traits sombres
    s = np.random.default_rng(25)
    onde = nuage(2.2, 1, 9, (0.8, 2.6), s) * 0.075 + nuage(1.6, 6, 60, (0.7, 6), s) * 0.006
    c = (y / N + onde) * 13
    cerne = (c - np.floor(c)) ** 2.2
    cerne *= 1 - doux(0.93, 1.0, c - np.floor(c))
    fibre, pores, nuages = nuage(0.4, 20, 512, (0.5, 18), s), np.clip(nuage(0.25, 40, 512, (0.55, 11), s) - 1.15, 0, 1.5), nuage(1.7, 1, 12, (0.8, 2.0), s)
    return 0.60 - 0.27 * cerne + 0.045 * fibre - 0.15 * pores + 0.06 * nuages, fibre * 0.20 - pores * 0.75 - cerne * 0.5


def cuir():      # le grain d'un vieux cuir : deux tailles d'écailles, et des plis
    s = np.random.default_rng(26)
    (_, gros), (_, fin) = cellules(34, s, 7), cellules(83, s, 4)
    plis = np.exp(-(nuage(1.5, 2, 40, sort=s) / 0.045) ** 2) * doux(-0.3, 0.9, nuage(1.7, 1, 6, sort=s))
    creux, petits, nuages = np.exp(-(gros / 0.13) ** 2), np.exp(-(fin / 0.20) ** 2), nuage(1.6, 2, 50, sort=s)
    return 0.55 - 0.15 * creux - 0.05 * petits - 0.13 * plis + 0.05 * nuages, -2.4 * creux - 0.8 * petits - 2.2 * plis


def laine():      # des mailles de laine : l'écharpe, le tapis
    s = np.random.default_rng(27)
    nu, nv = 24, 30
    u, v = x / N * nu + 0.05 * nuage(1.2, 3, 60, sort=s), y / N * nv + 0.05 * nuage(1.2, 3, 60, sort=s)
    maille = np.zeros((N, N))
    for cote in (-1, 1):
        for q in (-1, 0, 1):
            a, b = (u % 1 - 0.5) * cote - 0.24, v % 1 - 0.5 - q
            a, b = a * math_cos + b * math_sin, -a * math_sin + b * math_cos
            maille = np.maximum(maille, np.sqrt(np.clip(1 - (a / 0.245) ** 2 - (b / 0.74) ** 2, 0, 1)))
    fibre = nuage(0.3, 60, 512, sort=s)
    return 0.34 + 0.24 * maille + 0.04 * fibre + 0.03 * nuage(1.4, 2, 40, sort=s), maille * 6.5 + fibre * 0.45


math_cos, math_sin = np.cos(0.42), np.sin(0.42)


def larmes():      # la tôle des salles des machines : des larmes en relief, tournées une fois sur deux
    s = np.random.default_rng(28)
    n = 10
    u, v, h = x / N * n, y / N * n, np.zeros((N, N))
    for q in (-1, 0, 1):
        for p in (-1, 0, 1):
            i, j = np.floor(u) + p, np.floor(v) + q
            a, b, sens = u - i - 0.5, v - j - 0.5, np.where((i + j) % 2 == 0, 1, -1)
            a, b = (a + b * sens) * 0.7071, (b - a * sens) * 0.7071
            h = np.maximum(h, 1 - np.hypot(a / 0.60, b / 0.135))
    dessus = doux(0.0, 0.42, h)
    nuages, r, fil = nuage(1.5, 2, 90, sort=s), rayures(260, s, (24, 240)), nuage(0.6, 30, 400, sort=s)
    return 0.44 + 0.15 * dessus + 0.05 * nuages + 0.02 * fil + 0.13 * r - 0.10 * np.exp(-((h + 0.06) / 0.06) ** 2), dessus * 9 + nuages * 0.3 + fil * 0.1 - r * 0.35


def main():
    with ThreadPoolExecutor(4) as equipe:
        bandes = []
        for ton, relief in equipe.map(lambda f: f(), (brosse, patine, martele, laque, noyer, cuir, laine, larmes)):
            gx, gy = pentes_du_relief(relief)
            k = 1 / np.sqrt(gx ** 2 + gy ** 2 + 1)
            bandes.append(np.stack([-gx * k * 0.5 + 0.5, ton, -gy * k * 0.5 + 0.5], -1))
    image = Image.fromarray(np.rint(np.clip(np.concatenate(bandes), 0, 1) * 255).astype(np.uint8), 'RGB')
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    image.save(SORTIE, quality=78, method=5)
    print(f'  matieres.webp {image.width} × {image.height}, {SORTIE.stat().st_size / 1024:.0f} Ko')
    return image


if __name__ == '__main__':
    main()
