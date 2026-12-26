"""Textures de la visite en 3D : chaux, pierre, chêne, toile. Quatre images pour toute la maison (regards/galerie/matieres/).

Dans chacune : vert, le ton (clair ou foncé) ; rouge et bleu, la pente du relief. Le WebP garde le vert bien plus net
que les deux autres : le dessin y est donc. La couleur vient de la page, qui
dessine aussi les dalles et les lames une par une : chacune prend un autre morceau de la texture, rien ne se répète.
La pierre et la toile sont calculées ici ; la chaux et le chêne viennent de Poly Haven (« painted plaster wall », « grey oak
veneer 01 », CC0, .tools/textures).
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


def scan(dossier, motif, mode='L'):
    """Un relevé de Poly Haven, réduit à N points."""
    return np.asarray(Image.open(next((ROOT / '.tools/textures' / dossier).glob(motif))).convert(mode).resize((N, N), Image.LANCZOS), np.float64) / 255


def sans_grandes_taches(g, ondes):
    """Retire ce qui varie lentement : sur un grand mur, on verrait la même tache revenir."""
    fy, fx = np.meshgrid(np.fft.fftfreq(N) * N, np.fft.fftfreq(N) * N, indexing='ij')
    z = np.real(np.fft.ifft2(np.fft.fft2(g - g.mean()) * (1 - np.exp(-(np.hypot(fx, fy) / ondes) ** 2))))
    return z / z.std()

def enregistrer(nom, relief, ton, qualite=86, pentes=None):
    """relief : hauteur en pixels ; ton : 0,5 = la couleur de la matière."""
    gx, gy = pentes or ((np.roll(relief, -1, 1) - np.roll(relief, 1, 1)) / 2, (np.roll(relief, -1, 0) - np.roll(relief, 1, 0)) / 2)
    k = 1 / np.sqrt(gx ** 2 + gy ** 2 + 1)
    image = np.stack([-gx * k * 0.5 + 0.5, np.clip(ton, 0, 1), -gy * k * 0.5 + 0.5], -1)
    fichier = SORTIE / f'{nom}.webp'
    Image.fromarray(np.rint(image * 255).astype(np.uint8), 'RGB').save(fichier, quality=qualite, method=6)
    print(f'  {nom:8s} {fichier.stat().st_size / 1024:.0f} Ko')


def main():
    SORTIE.mkdir(parents=True, exist_ok=True)
    # chaux : le relevé d'un vrai mur enduit à la main, son relief et ses nuances
    n, g = scan('painted_plaster_wall', '*_nor_gl_2k.jpg', 'RGB'), scan('painted_plaster_wall', '*_diff_2k.jpg')
    n = n * 2 - 1
    z = np.maximum(n[..., 2], 0.3)
    pentes = [-(p - p.mean()) for p in (n[..., 0] / z, -n[..., 1] / z)]
    fin = sans_grandes_taches(g, 3)
    enregistrer('chaux', None, 0.5 + 0.075 * np.clip(fin, -3, 3) + 0.03 * nuage(1.7, 2, 30), pentes=pentes)
    # pierre calcaire : nuances étirées, lits fins, petits trous, quelques fossiles clairs
    veines, fond, grain = nuage(1.4, 3, 120, (2.6, 1.0)), nuage(1.1, 4, 260), nuage(0.25, 120, 512)
    trous = np.clip(nuage(0.7, 30, 420, (1.5, 1.0)) - 1.9, 0, 1.2)
    clairs = np.clip(nuage(0.85, 40, 300) - 1.8, 0, 1)
    enregistrer('pierre', fond * 0.30 + grain * 0.16 - trous * 1.7, 0.5 + 0.055 * veines + 0.05 * fond + 0.035 * grain - 0.24 * trous + 0.14 * clairs)
    # chêne : le fil du bois de Poly Haven, sans ses grandes différences de ton
    fil = sans_grandes_taches(scan('grey_oak_veneer_01', '*_diff_2k.jpg'), 5)
    ondes = nuage(1.6, 2, 60, (0.7, 5.0))
    pores = np.clip(nuage(0.2, 40, 512, (0.55, 7.0)) - 1.1, 0, 2)
    enregistrer('chene', fil * 0.24 - pores * 0.38, 0.5 + 0.08 * np.clip(fil, -3, 3) + 0.05 * ondes - 0.09 * pores)
    # toile de lin : des fils jamais tout à fait droits ni de même grosseur, dessus, dessous
    v, u = np.mgrid[0:N, 0:N] / N * 2 * np.pi
    F = 144
    uu, vv = u * F + 0.55 * nuage(1.3, 2, 60, (0.4, 3.0)), v * F + 0.55 * nuage(1.3, 2, 60, (3.0, 0.4))
    gros_u, gros_v = nuage(0.6, 8, 160, (0.15, 6.0)), nuage(0.6, 8, 160, (6.0, 0.15))
    a, b = np.cos(uu) * (1 + 0.22 * gros_u), np.cos(vv) * (1 + 0.22 * gros_v)
    croise = np.sign(np.sin(uu / 2) * np.sin(vv / 2))
    relief = np.where(croise > 0, a + 0.35 * b, b + 0.35 * a)
    enregistrer('toile', relief * 0.55, 0.47 + 0.10 * relief + 0.035 * gros_u + 0.035 * gros_v)


if __name__ == '__main__':
    main()