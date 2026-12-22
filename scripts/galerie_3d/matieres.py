"""Textures de la visite en 3D : chaux, pierre, chêne, damas. Quatre images pour tout le musée (regards/galerie/matieres/).

Dans chacune : vert, le ton (clair ou foncé) ; rouge et bleu, la pente du relief. Le WebP garde le vert bien plus net
que les deux autres : le dessin y est donc. La couleur vient de la page, qui
dessine aussi les dalles et les lames une par une : chacune prend un autre morceau de la texture, rien ne se répète.
La chaux et la pierre sont calculées ici ; le chêne vient de Poly Haven (« grey oak veneer 01 », CC0, .tools/textures).
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / '.tools' / 'python'))
import numpy as np
from PIL import Image

SORTIE = ROOT / 'regards' / 'galerie' / 'matieres'
N = 1024
hasard = np.random.default_rng(12)


def nuage(pente, bas=1, haut=None, etire=(1.0, 1.0)):
    """Bruit qui se raccorde de tous les côtés : des ondes au hasard, plus faibles quand elles sont plus fines."""
    fy, fx = np.meshgrid(np.fft.fftfreq(N) * N * etire[0], np.fft.fftfreq(N) * N * etire[1], indexing='ij')
    f = np.hypot(fx, fy)
    f[0, 0] = 1
    force = f ** (-pente) * (f >= bas) * (f <= (haut or N))
    z = np.real(np.fft.ifft2(np.fft.fft2(hasard.standard_normal((N, N))) * force))
    return (z - z.mean()) / z.std()


def gestes(nombre, long, large, force=1.0):
    """Coups de taloche : des traits doux, dans tous les sens, qui se recouvrent."""
    z = np.zeros((N, N))
    y, x = np.mgrid[-long:long + 1, -long:long + 1]
    for _ in range(nombre):
        a, courbe = hasard.uniform(0, np.pi), hasard.uniform(-1, 1) * 0.6 / long
        u, v = x * np.cos(a) + y * np.sin(a), -x * np.sin(a) + y * np.cos(a)
        v = v + courbe * u * u
        l, w = long * hasard.uniform(0.4, 0.95), large * hasard.uniform(0.5, 1.3)
        trait = np.clip(1 - (u / l) ** 2, 0, 1) * np.exp(-(v / w) ** 2) * (v / w * 0.8 + 0.4)
        cy, cx = hasard.integers(0, N, 2)
        z[np.ix_((cy + np.arange(-long, long + 1)) % N, (cx + np.arange(-long, long + 1)) % N)] += trait * hasard.uniform(-1, 1) * force
    return (z - z.mean()) / z.std()


def enregistrer(nom, relief, ton, qualite=76):
    """relief : hauteur en pixels ; ton : 0,5 = la couleur de la matière."""
    gx = (np.roll(relief, -1, 1) - np.roll(relief, 1, 1)) / 2
    gy = (np.roll(relief, -1, 0) - np.roll(relief, 1, 0)) / 2
    k = 1 / np.sqrt(gx ** 2 + gy ** 2 + 1)
    image = np.stack([-gx * k * 0.5 + 0.5, np.clip(ton, 0, 1), -gy * k * 0.5 + 0.5], -1)
    fichier = SORTIE / f'{nom}.webp'
    Image.fromarray(np.rint(image * 255).astype(np.uint8), 'RGB').save(fichier, quality=qualite, method=6)
    print(f'  {nom:8s} {fichier.stat().st_size / 1024:.0f} Ko')


def main():
    SORTIE.mkdir(parents=True, exist_ok=True)
    # chaux : passes de taloche, grain fin de sable, nuances larges et légères
    larges, fins, grain = gestes(1100, 100, 22), gestes(2600, 40, 7), nuage(0.35, 60, 460)
    nuance = nuage(1.7, 2, 40)
    enregistrer('chaux', larges * 1.5 + fins * 0.2 + grain * 0.2, 0.5 + 0.055 * nuance + 0.035 * larges + 0.02 * grain)
    # pierre calcaire : nuances étirées, petits trous, quelques fossiles clairs
    veines, fond, grain = nuage(1.5, 3, 90, (2.6, 1.0)), nuage(1.2, 4, 200), nuage(0.3, 90, 500)
    trous = np.clip(nuage(0.75, 24, 300) - 2.05, 0, 1.2)
    clairs = np.clip(nuage(0.9, 30, 220) - 1.9, 0, 1)
    enregistrer('pierre', fond * 0.35 + grain * 0.10 - trous * 1.6, 0.5 + 0.05 * veines + 0.045 * fond + 0.022 * grain - 0.22 * trous + 0.12 * clairs)
    # chêne : le fil du bois de Poly Haven, sans ses grandes différences de ton
    source = next((ROOT / '.tools/textures/grey_oak_veneer_01').glob('*_diff_2k.jpg'))
    g = np.asarray(Image.open(source).convert('L').resize((N, N), Image.LANCZOS), np.float64) / 255
    f = np.fft.fft2(g - g.mean())
    fy, fx = np.meshgrid(np.fft.fftfreq(N) * N, np.fft.fftfreq(N) * N, indexing='ij')
    fil = np.real(np.fft.ifft2(f * (1 - np.exp(-(np.hypot(fx, fy) / 5) ** 2))))
    fil /= fil.std()
    ondes = nuage(1.6, 2, 60, (0.7, 5.0))
    pores = np.clip(nuage(0.2, 40, 500, (0.55, 7.0)) - 1.1, 0, 2)
    enregistrer('chene', fil * 0.22 - pores * 0.35, 0.5 + 0.075 * np.clip(fil, -3, 3) + 0.045 * ondes - 0.085 * pores)

    # damas : un semis de palmettes dans des ogives, ton sur ton, sur un fil très fin
    v, u = np.mgrid[0:N, 0:N] / N * 2 * np.pi
    ogive = np.cos(u) + np.cos(v) + 0.18 * np.cos(2 * v) * np.cos(u)
    lisse = lambda x, l=0.022: 1 / (1 + np.exp(-np.clip(x / l, -60, 60)))
    dessin = lisse(0.10 - np.abs(np.abs(ogive) - 0.22))
    for cu, cv in ((0, 0), (np.pi, np.pi)):
        x, y = (u - cu + np.pi) % (2 * np.pi) - np.pi, (v - cv + np.pi) % (2 * np.pi) - np.pi
        a, rayon = np.arctan2(x, -y), np.hypot(x, y * 0.8)
        dessin = np.maximum(dessin, lisse(0.55 + 0.55 * np.abs(np.cos(2.5 * a)) * (1 + 0.35 * np.cos(a)) - rayon) * lisse(rayon - 0.22))
    fil = np.sin(u * 128) * 0.5 + np.sin(v * 128) * 0.5 + 0.5 * nuage(0.2, 120, 500, (0.4, 3.0))      # la trame du tissu
    enregistrer('damas', dessin * 0.8 + fil * 0.12, 0.44 + 0.13 * dessin + 0.022 * fil + 0.01 * nuage(1.4, 2, 60), qualite=88)


if __name__ == '__main__':
    main()
