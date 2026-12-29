"""Les outils du chantier : murs percés d'arches, voûtes, ébrasements, poutres, tours de potier. Du Python pur, sans Blender.

Repère de three.js : x vers l'est, y vers le haut, z vers le sud ; en mètres.

Deux sortes de surfaces :
  un « pan » a sa place dans la carte de lumière de sa salle (ombres nettes) ;
  un « objet » garde sa lumière à chacun de ses sommets (poutres, arbre, mobilier : beaucoup de petites pièces).
"""
import math

PLINTHE = 0.012      # joint creux au pied des murs (hauteur)
HAUT = (0.0, 1.0, 0.0)
JOUR = {'porte', 'claustra', 'lancette', 'baie', 'lucarne', 'oculus', 'fenetre', 'ambiance'}      # les lumières du dehors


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


def brisee(points):
    """Ligne brisée [(a, y)…] vue comme une fonction : murs et voûtes qui se touchent suivent exactement les mêmes points."""
    def f(a):
        for (a0, y0), (a1, y1) in zip(points, points[1:]):
            if a <= a1:
                return y0 + (y1 - y0) * min(max((a - a0) / (a1 - a0), 0), 1)
        return points[-1][1]
    return f


def arc(c, w, naissance, n=24):
    """Points d'un plein cintre de centre c, de rayon w, de gauche à droite."""
    return [(c - w * math.cos(math.pi * i / n), naissance + w * math.sin(math.pi * i / n)) for i in range(n + 1)]


def cintre(c, w, naissance, bas=0.0, n=24):
    """Un trou en plein cintre pour `mur` : (début, fin, hauteurs en a, coupes)."""
    pts = arc(c, w, naissance, n)
    f = brisee(pts)
    return (c - w, c + w, lambda a: (bas, f(a)), [p[0] for p in pts])


def quart(a, b, carre, n):
    """Un quart de contour adouci, de (1, 0) à (0, 1), en n pas (demi-axes a et b, en mètres) : réguliers le long des faces,
    plus serrés dans l'arrondi."""
    d, e, N = 2 ** (-carre / 2), (2 - carre) / carre, 600
    autre = lambda v: (1 - v ** (2 / carre)) ** (carre / 2)
    P = [(autre(d * i / N), d * i / N) for i in range(N + 1)]
    P += [(v, u) for u, v in P[-2::-1]]
    tourne = [math.atan2(v ** e / b, u ** e / a) for u, v in P]
    longueurs = [math.hypot((q[0] - p[0]) * a, (q[1] - p[1]) * b) for p, q in zip(P, P[1:])]
    total, cumul = sum(longueurs), [0.0]
    for l, t0, t1 in zip(longueurs, tourne, tourne[1:]):
        cumul.append(cumul[-1] + l / total + 0.45 * (t1 - t0) / (math.pi / 2))
    sortie, i = [(1.0, 0.0)], 0
    for k in range(1, n):
        vise = cumul[-1] * k / n
        while cumul[i + 1] < vise:
            i += 1
        t = (vise - cumul[i]) / max(cumul[i + 1] - cumul[i], 1e-12)
        sortie.append((P[i][0] + (P[i + 1][0] - P[i][0]) * t, P[i][1] + (P[i + 1][1] - P[i][1]) * t))
    return sortie + [(0.0, 1.0)]


class Chantier:
    def __init__(self):
        self.pans, self.pieces, self.lumieres, self.soleils = [], [], [], []
        self.zones, self.passages, self.obstacles, self.textes = [], [], [], []
        self.oeuvres, self.cimaises, self.joints, self.lueurs, self.caches, self.faisceaux = [], {}, [], [], [], []
        self.volets, self.lanternes = [], []

    # ---------- Surfaces ----------
    def pan(self, salle, matiere, sommets, faces, lm, uv=None, normales=None, finesse=1.0):
        """Une surface d'un seul tenant. sommets [(x, y, z)], faces [(i, j, k)…], lm : coordonnées à plat en mètres (carte
        de lumière), uv : coordonnées de la matière en mètres (lm par défaut)."""
        if normales is None:
            n = norm(cross(sub(sommets[faces[0][1]], sommets[faces[0][0]]), sub(sommets[faces[0][2]], sommets[faces[0][0]])))
            normales = [n] * len(sommets)
        self.pans.append({'salle': salle, 'matiere': matiere, 'sommets': sommets, 'faces': faces, 'lm': lm, 'uv': uv or lm,
                          'normales': normales, 'finesse': finesse})
        return self.pans[-1]

    def piece(self, salle, matiere, sommets, faces, normales, uv, nom='', feuille=False):
        """Un objet éclairé à ses sommets."""
        self.pieces.append({'salle': salle, 'matiere': matiere, 'sommets': sommets, 'faces': faces, 'normales': normales, 'uv': uv, 'nom': nom, 'feuille': feuille})
        return self.pieces[-1]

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

    def nappe(self, salle, matiere, grille, vers, lm=None, uv=None, finesse=1.0, ferme=False, objet=False, plate=False, normales=None):
        """Surface tendue sur une grille de points (lignes i, colonnes j). vers(p) : une direction du côté visible.
        ferme : la dernière colonne rejoint la première ; objet : lumière aux sommets ; plate : facettes nettes."""
        n, m = len(grille), len(grille[0])
        if lm is None:
            u, v = [0.0], [0.0]
            for j in range(1, m):
                u.append(u[-1] + max(math.dist(grille[i][j], grille[i][j - 1]) for i in range(n)))
            for i in range(1, n):
                v.append(v[-1] + max(math.dist(grille[i][j], grille[i - 1][j]) for j in range(m)))
            lm = [[(u[j], v[i]) for j in range(m)] for i in range(n)]
        uv = uv or lm
        S, F, N, L, U = [], [], [], [], []
        if plate:
            for i in range(n - 1):
                for j in range(m - 1):
                    q = [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)]
                    p = [grille[a][b] for a, b in q]
                    k = norm(cross(sub(p[2], p[0]), sub(p[3], p[1])))
                    c = tuple(sum(v[a] for v in p) / 4 for a in range(3))
                    if dot(k, vers(c)) < 0:
                        q, k = q[::-1], tuple(-a for a in k)
                    b0 = len(S)
                    S += [grille[a][b] for a, b in q]
                    N += [k] * 4
                    L += [lm[a][b] for a, b in q]
                    U += [uv[a][b] for a, b in q]
                    F += [(b0, b0 + 1, b0 + 2), (b0, b0 + 2, b0 + 3)]
        else:
            for i in range(n):
                for j in range(m):
                    a, b = grille[max(i - 1, 0)][j], grille[min(i + 1, n - 1)][j]
                    if ferme:
                        c, d = grille[i][(j - 1) % (m - 1)], grille[i][(j + 1) % (m - 1)]
                    else:
                        c, d = grille[i][max(j - 1, 0)], grille[i][min(j + 1, m - 1)]
                    k = cross(sub(d, c), sub(b, a))
                    if dot(k, k) < 1e-16:
                        k = vers(grille[i][j])
                    k = norm(k)
                    S.append(grille[i][j])
                    N.append(k if dot(k, vers(grille[i][j])) >= 0 else tuple(-x for x in k))
                    L.append(lm[i][j])
                    U.append(uv[i][j])
            if normales:
                N = [norm(normales(p)) for p in S]
            for i in range(n - 1):
                for j in range(m - 1):
                    k = i * m + j
                    for t in ((k, k + 1, k + m), (k + 1, k + m + 1, k + m)):
                        g = cross(sub(S[t[1]], S[t[0]]), sub(S[t[2]], S[t[0]]))
                        if dot(g, g) < 1e-18:
                            continue
                        moyen = add(add(N[t[0]], N[t[1]]), N[t[2]])
                        F.append(t if dot(g, moyen) >= 0 else (t[0], t[2], t[1]))
        if objet:
            return self.piece(salle, matiere, S, F, N, U)
        return self.pan(salle, matiere, S, F, L, U, N, finesse)

    # ---------- Murs ----------
    def mur(self, salle, matiere, p0, p1, haut, trous=(), profil=None, coupes=(), nom=None, finesse=1.0, pied=True, bas=None):
        """Mur de p0 à p1 (x, z), de gauche à droite pour qui le regarde. trous : (a0, a1, b0, b1), ou une forme (a0, a1,
        fonction a → (b0, b1), coupes) comme celles de `cintre`. profil : hauteur du mur en a (sous une voûte)."""
        ex = norm((p1[0] - p0[0], 0.0, p1[1] - p0[1]))
        long = math.dist(p0, p1)
        o = (p0[0], 0.0, p0[1])
        formes = [(t[0], t[1], t[2]) if callable(t[2]) else (t[0], t[1], (lambda a, b=t[2], c=t[3]: (b, c))) for t in trous]
        cuts = {0.0, long, *coupes}
        for t in trous:
            cuts |= {t[0], t[1]} | (set(t[3]) if callable(t[2]) else set())
        cuts = sorted(c for c in cuts if -1e-9 <= c <= long + 1e-9)
        top = profil or (lambda a: haut)
        base0 = bas if bas is not None else (PLINTHE if pied else 0.0)
        morceaux = []
        for a0, a1 in zip(cuts, cuts[1:]):
            if a1 - a0 < 1e-6:
                continue
            m = (a0 + a1) / 2
            vides = sorted((f for f in formes if f[0] < m < f[1]), key=lambda f: f[2](m)[0])
            bas0 = bas1 = base0
            for f in vides:
                (l0, h0), (l1, h1) = f[2](a0), f[2](a1)
                if min(l0, l1) > base0:
                    morceaux.append([(a0, bas0), (a1, bas1), (a1, l1), (a0, l0)])
                bas0, bas1 = h0, h1
            morceaux.append([(a0, bas0), (a1, bas1), (a1, top(a1)), (a0, top(a0))])
        pan = self.plan(salle, matiere, o, ex, HAUT, morceaux, uv0=(p0[0] * 0.37 + p0[1] * 0.61, 0), finesse=finesse)
        n = cross(ex, HAUT)
        if pied and bas is None:
            # sous le sol, le mur continue : le reflet d'un sol poli ne voit pas la salle d'à côté par-dessous
            for poly in [m for m in morceaux if m[0][1] == PLINTHE and m[1][1] == PLINTHE]:
                a0, a1, base = poly[0][0], poly[1][0], len(pan['sommets'])
                for a, y in ((a0, -1.2), (a1, -1.2), (a1, 0), (a0, 0)):
                    pan['sommets'].append(add(add(o, ex, a), HAUT, y))
                    pan['lm'].append((a, PLINTHE))
                    pan['uv'].append((a, PLINTHE))
                    pan['normales'].append(n)
                pan['faces'] += [(base, base + 1, base + 2), (base, base + 2, base + 3)]
            # joint creux au pied du mur : une ombre fine entre le mur et le sol, cachée derrière le mur même sous une fenêtre basse
            seuil = lambda f: f[2]((f[0] + f[1]) / 2)[0]
            sols, a, sommet = [f for f in formes if seuil(f) < 0.01], 0.0, min([PLINTHE + 0.16, *(seuil(f) - 0.01 for f in formes if seuil(f) >= 0.01)])
            for f in sorted(sols, key=lambda f: f[0]) + [(long, long, None)]:
                if f[0] > a + 0.01:
                    self.joints.append({'salle': salle, 'fond': matiere, 'haut': sommet, 'pied': (add(o, ex, a), add(o, ex, f[0]), ex, n, a < 1e-6, f[0] > long - 1e-6)})
                a = f[1]
        if nom:
            self.cimaises[(salle, nom)] = (o, ex, n, 0.0, long)
        return o, ex, n

    def poser_joints(self):
        """Une fois tous les murs debout : le joint file derrière le mur voisin dans un angle rentrant, et s'arrête avant
        l'arête d'un pilier."""
        for j in self.joints:
            p, q, ex, n, debut, fin = j['pied']
            def rentrant(c, sens):
                for k in self.joints:
                    tourne = dot(k['pied'][3], ex) * sens
                    if k['salle'] == j['salle'] and abs(tourne) > 0.2 and any(math.dist(c, b) < 0.03 for b in k['pied'][:2]):
                        return tourne < 0
                return True
            d0 = (-0.03 if rentrant(p, -1) else 0.02) if debut else 0
            d1 = (0.03 if rentrant(q, 1) else -0.02) if fin else 0
            a, b = add(add(p, ex, d0), n, -0.02), add(add(q, ex, d1), n, -0.02)
            j['quad'] = [add(a, HAUT, -0.15), add(b, HAUT, -0.15), add(b, HAUT, j['haut']), add(a, HAUT, j['haut'])]

    def cimaise(self, salle, nom, mur, a0, a1):
        """Portion d'un mur où l'on accroche des photos."""
        self.cimaises[(salle, nom)] = (*mur, a0, a1)

    def ebrasement(self, salle, matiere, mur, contour, contour2, prof, finesse=1.0, chanfrein=0.0, chanfrein2=0.0, salle2=None, matiere2=None):
        """L'intérieur d'une baie : du contour (a, y) dans le plan du mur au contour2, `prof` mètres derrière. Une arête
        adoucie (chanfrein) de chaque côté accroche la lumière ; salle2 : celle qui voit l'autre arête."""
        o, ex, n = mur
        P = lambda q, d: add(add(add(o, ex, q[0]), HAUT, q[1]), n, -d)
        cx, cy = sum(q[0] for q in contour) / len(contour), sum(q[1] for q in contour) / len(contour)
        dedans = lambda d: (lambda p: sub(P((cx, cy), d), p))
        larges = lambda c, e: [(q[0] + e * (1 if q[0] > cx else -1) * min(1.0, abs(q[0] - cx) / max(abs(c[0][0] - cx), 1e-6)),
                                q[1] + e * max(0.0, (q[1] - naiss(c)) / max(max(p[1] for p in c) - naiss(c), 1e-6))) for q in c]
        naiss = lambda c: max(p[1] for p in c) - max(abs(p[0] - cx) for p in c)
        e, e2 = chanfrein, chanfrein2
        self.nappe(salle, matiere, [[P(q, e), P(q2, prof - e2)] for q, q2 in zip(contour, contour2)], dedans(prof / 2), finesse=finesse)
        if e:
            self.nappe(salle, matiere, [[P(l, 0), P(q, e)] for l, q in zip(larges(contour, e), contour)], lambda p: add(dedans(0)(p), n, 2.0), finesse=finesse)
        if e2:
            self.nappe(salle2 or salle, matiere2 or matiere, [[P(l, prof), P(q, prof - e2)] for l, q in zip(larges(contour2, e2), contour2)], lambda p: add(dedans(prof)(p), n, -2.0), finesse=finesse)

    def sol(self, salle, matiere, x0, x1, z0, z1, y=0.0, finesse=1.0, trous=()):
        """Sol, percé de rectangles (x0, x1, z0, z1)."""
        return self.dalle(salle, matiere, x0, x1, z0, z1, y, trous, finesse, 1)

    def plafond(self, salle, matiere, x0, x1, z0, z1, y, trous=(), finesse=0.6):
        return self.dalle(salle, matiere, x0, x1, z0, z1, y, trous, finesse, -1)

    def dalle(self, salle, matiere, x0, x1, z0, z1, y, trous, finesse, sens):
        xs = sorted({x0, x1, *(v for t in trous for v in t[:2])})
        zs = sorted({z0, z1, *(v for t in trous for v in t[2:])})
        morceaux = []
        for a0, a1 in zip(xs, xs[1:]):
            for b0, b1 in zip(zs, zs[1:]):
                mx, mz = (a0 + a1) / 2, (b0 + b1) / 2
                if not any(t[0] < mx < t[1] and t[2] < mz < t[3] for t in trous):
                    c0, c1 = (z1 - b1, z1 - b0) if sens > 0 else (b0 - z0, b1 - z0)
                    morceaux.append([(a0 - x0, c0), (a1 - x0, c0), (a1 - x0, c1), (a0 - x0, c1)])
        if sens > 0:
            return self.plan(salle, matiere, (x0, y, z1), (1, 0, 0), (0, 0, -1), morceaux, uv0=(x0, -z1), finesse=finesse)
        return self.plan(salle, matiere, (x0, y, z0), (1, 0, 0), (0, 0, 1), morceaux, uv0=(x0, z0), finesse=finesse)

    def pave(self, salle, matiere, lo, hi, sans='', finesse=1.0, fil='x', objet=False, pas=0.0):
        """Pavé ; sans : faces omises, parmi « x X y Y z Z » (minuscule : le côté bas de l'axe). fil : sens du bois.
        objet : lumière aux sommets, avec un sommet tous les `pas` mètres."""
        lo, hi = tuple(map(min, lo, hi)), tuple(map(max, lo, hi))
        (x0, y0, z0), (x1, y1, z1) = lo, hi
        dx, dy, dz = x1 - x0, y1 - y0, z1 - z0
        cotes = {'X': ((x1, y0, z1), (0, 0, -1), HAUT, dz, dy), 'x': ((x0, y0, z0), (0, 0, 1), HAUT, dz, dy),
                 'Z': ((x0, y0, z1), (1, 0, 0), HAUT, dx, dy), 'z': ((x1, y0, z0), (-1, 0, 0), HAUT, dx, dy),
                 'Y': ((x0, y1, z1), (1, 0, 0), (0, 0, -1), dx, dz), 'y': ((x0, y0, z0), (1, 0, 0), (0, 0, 1), dx, dz)}
        for k, (o, ex, ey, a, b) in cotes.items():
            if k in sans or a < 1e-6 or b < 1e-6:
                continue
            u0 = (o[0] * 1.7 + o[2], o[1] + o[2] * 0.83)
            tourne = (k in 'Yy' and fil == 'z') or (k in 'XxZz' and fil == 'y')
            if objet:
                na, nb = max(1, math.ceil(a / pas)) if pas else 1, max(1, math.ceil(b / pas)) if pas else 1
                g = [[add(add(o, ex, a * j / na), ey, b * i / nb) for j in range(na + 1)] for i in range(nb + 1)]
                uv = [[(b * i / nb + u0[1], a * j / na + u0[0]) if tourne else (a * j / na + u0[0], b * i / nb + u0[1]) for j in range(na + 1)] for i in range(nb + 1)]
                n = cross(ex, ey)
                self.nappe(salle, matiere, g, lambda p, n=n: n, uv=uv, objet=True)
                continue
            p = self.plan(salle, matiere, o, ex, ey, [[(0, 0), (a, 0), (a, b), (0, b)]], uv0=u0, finesse=finesse)
            if tourne:
                p['uv'] = [(v, u) for u, v in p['uv']]

    def moulure(self, salle, matiere, x0, x1, z0, z1, profil, portes=None, finesse=1.0):
        """Moulure qui fait le tour d'une pièce rectangulaire, coupée d'onglet dans les angles : rien ne se rentre dedans, la
        lumière s'y lit jusqu'au bord. Dans la carte de lumière, ses bandes étroites sont étirées en largeur : il leur faut assez
        de points. profil : [(saillie, hauteur)…] de bas en haut ; portes : {côté: (a0, a1)}, comme dans `mur`."""
        for cote, o, ex, long in (('nord', (x0, 0, z0), (1, 0, 0), x1 - x0), ('est', (x1, 0, z0), (0, 0, 1), z1 - z0),
                                  ('sud', (x1, 0, z1), (-1, 0, 0), x1 - x0), ('ouest', (x0, 0, z1), (0, 0, -1), z1 - z0)):
            n, porte = cross(ex, HAUT), (portes or {}).get(cote)
            for (d0, y0), (d1, y1) in zip(profil, profil[1:]):
                ey, b = norm(add(add((0, 0, 0), n, d1 - d0), HAUT, y1 - y0)), math.dist((d0, y0), (d1, y1))
                bouts = [(d0, porte[0], porte[0], d1), (porte[1], long - d0, long - d1, porte[1])] if porte else [(d0, long - d0, long - d1, d1)]
                pan = self.plan(salle, matiere, add(add(o, n, d0), HAUT, y0), ex, ey, [[(p, 0), (q, 0), (r, b), (s, b)] for p, q, r, s in bouts],
                                uv0=(o[0] + o[2], d0 * 5.1 + y0 * 7.3), finesse=finesse)
                pan['lm'] = [(u * 0.4, v * max(1, 0.2 / b)) for u, v in pan['lm']]
            coupe = list(dict.fromkeys([(0, profil[0][1]), *profil, (0, profil[-1][1])]))
            for a, avant in zip(porte or (), (True, False)):      # ses deux bouts, de part et d'autre de la porte
                pan = self.plan(salle, matiere, add(o, ex, a), HAUT if avant else n, n if avant else HAUT, [[(y, d) if avant else (d, y) for d, y in coupe]], finesse=finesse)
                pan['lm'] = [(u * 4, v * 4) for u, v in pan['lm']]

    def poutre(self, salle, matiere, p, q, large, haut, dessus=HAUT, pas=0.35, bouts=True):
        """Poutre de p à q (axe), large × haut, en objet : le fil du bois suit sa longueur."""
        axe = norm(sub(q, p))
        cote = norm(cross(axe, dessus))
        haute = cross(cote, axe)
        long, u0 = math.dist(p, q), p[0] * 1.3 + p[2] * 0.7 + p[1]
        m = max(1, math.ceil(long / pas))
        e = 0.006      # arêtes adoucies
        l, h = large / 2, haut / 2
        tour = [(-l + e, -h), (l - e, -h), (l, -h + e), (l, h - e), (l - e, h), (-l + e, h), (-l, h - e), (-l, -h + e)]
        for k in range(8):
            a, b = tour[k], tour[(k + 1) % 8]
            n = norm(add(add((0, 0, 0), cote, a[0] + b[0]), haute, (a[1] + b[1])) if k % 2 else add(add((0, 0, 0), cote, (0, 1, 0, -1)[k // 2]), haute, (-1, 0, 1, 0)[k // 2]))
            g = [[add(add(add(p, axe, long * j / m), cote, c[0]), haute, c[1]) for j in range(m + 1)] for c in (a, b)]
            uv = [[(long * j / m + u0, k * 0.37 + w) for j in range(m + 1)] for w in (0, math.dist(a, b))]
            self.nappe(salle, matiere, g, lambda _, n=n: n, uv=uv, objet=True)
        if bouts:
            for d, s in ((0, -1), (long, 1)):
                c = add(p, axe, d)
                pts = [add(add(c, cote, x), haute, y) for x, y in tour]
                n = tuple(s * v for v in axe)
                faces = [(0, i, i + 1) if s < 0 else (0, i + 1, i) for i in range(1, 7)]
                g = cross(sub(pts[faces[0][1]], pts[0]), sub(pts[faces[0][2]], pts[0]))
                if dot(g, n) < 0:
                    faces = [(a, c2, b) for a, b, c2 in faces]
                self.piece(salle, matiere, pts, faces, [n] * 8, [(x + u0, y) for x, y in tour])

    def tour(self, salle, matiere, centre, profil, n=28, axe=HAUT, objet=True, dedans=False):
        """Forme tournée au tour de potier : profil [(rayon, hauteur)…] autour de `centre`."""
        if sum((r0 + r1) * (y1 - y0) for (r0, y0), (r1, y1) in zip(profil, profil[1:])) < 0:
            profil = profil[::-1]      # toujours de bas en haut par l'extérieur : c'est de là que vient la lumière
        axe = norm(axe)
        a = norm(cross(axe, (0, 0, 1) if abs(axe[2]) < 0.9 else (1, 0, 0)))
        b = cross(axe, a)
        g = [[add(add(add(centre, axe, y), a, r * math.cos(2 * math.pi * j / n)), b, r * math.sin(2 * math.pi * j / n)) for j in range(n + 1)] for r, y in profil]
        def vers(p):
            d = sub(p, centre)
            d = add(d, axe, -dot(d, axe))
            return tuple(-v for v in d) if dedans else d
        # la pente du profil donne la normale (un disque plat regarde vers le haut ou le bas)
        N = []
        for i, (r, y) in enumerate(profil):
            (r0, y0), (r1, y1) = profil[max(i - 1, 0)], profil[min(i + 1, len(profil) - 1)]
            N.append((y1 - y0, -(r1 - r0)))
        lignes = []
        for i, ligne in enumerate(g):
            for j, p in enumerate(ligne):
                t = 2 * math.pi * j / n
                radial = add(tuple(math.cos(t) * v for v in a), b, math.sin(t))
                v = add(tuple(N[i][0] * x for x in radial), axe, N[i][1])
                lignes.append(norm(tuple(-x for x in v) if dedans else v))
        S = [p for l in g for p in l]
        long, L = 0.0, []
        for i, (r, y) in enumerate(profil):
            long += math.dist(profil[i], profil[i - 1]) if i else 0
            L += [(2 * math.pi * max(q[0] for q in profil) * j / n, long) for j in range(n + 1)]
        F, m = [], n + 1
        for i in range(len(profil) - 1):
            for j in range(n):
                k = i * m + j
                for t in ((k, k + 1, k + m), (k + 1, k + m + 1, k + m)):
                    q = cross(sub(S[t[1]], S[t[0]]), sub(S[t[2]], S[t[0]]))
                    if dot(q, q) > 1e-18:
                        F.append(t if dot(q, add(add(lignes[t[0]], lignes[t[1]]), lignes[t[2]])) >= 0 else (t[0], t[2], t[1]))
        if objet:
            return self.piece(salle, matiere, S, F, lignes, L)
        return self.pan(salle, matiere, S, F, L, L, lignes, 1.0)

    def coussin(self, salle, matiere, centre, dims, tourne=0.0, penche=0.0, carre=0.32, maille=0.05):
        """Coussin ou assise : un pavé très adouci. dims (largeur, hauteur, profondeur) ; carre : 1 = boule, 0 = pavé net ;
        maille : distance entre deux points (la lumière est posée sur eux : il en faut aussi au milieu des faces)."""
        ct, st, cp, sp = math.cos(tourne), math.sin(tourne), math.cos(penche), math.sin(penche)
        a, b, c = (d / 2 for d in dims)
        e = (2 - carre) / carre
        pente = lambda v: math.copysign(abs(v) ** e, v)
        coin = quart(a, c, carre, max(4, round((a + c) / maille)) + 4)
        tour = coin[:-1] + [(-v, u) for u, v in quart(c, a, carre, len(coin) - 1)[:-1]]
        tour += [(-u, -v) for u, v in tour] + [(1.0, 0.0)]
        montee = quart(min(a, c), b, carre, max(3, round((min(a, c) + b) / maille)) + 4)
        profil = [(u, -v) for u, v in montee[::-1]] + montee[1:]
        n, m = len(tour) - 1, len(profil) - 1

        def pose(v):
            x, y, z = v
            y, z = y * cp - z * sp, y * sp + z * cp
            return (x * ct + z * st, y, -x * st + z * ct)
        g = [[add(centre, pose((r * u * a, h * b, r * v * c))) for u, v in tour] for r, h in profil]
        nrm = [[norm(pose((pente(r) * pente(u) / a, pente(h) / b, pente(r) * pente(v) / c))) for u, v in tour] for r, h in profil]
        S, N = [p for l in g for p in l], [q for l in nrm for q in l]
        F, w = [], n + 1
        for i in range(m):
            for j in range(n):
                k = i * w + j
                for t in ((k, k + 1, k + w), (k + 1, k + w + 1, k + w)):
                    q = cross(sub(S[t[1]], S[t[0]]), sub(S[t[2]], S[t[0]]))
                    if dot(q, q) > 1e-18:
                        F.append(t if dot(q, add(add(N[t[0]], N[t[1]]), N[t[2]])) >= 0 else (t[0], t[2], t[1]))
        U = [(p[0] * 0.8 + p[2] * 0.6, p[1] + p[2] * 0.3) for p in S]
        return self.piece(salle, matiere, S, F, N, U)

    # ---------- Où l'on marche ----------
    def zone(self, salle, points):
        """Un morceau de sol, polygone convexe : une salle en a un ou plusieurs."""
        self.zones.append({'salle': salle, 'contour': [[round(x, 4), round(z, 4)] for x, z in points]})

    def rectangle(self, salle, x0, x1, z0, z1):
        self.zone(salle, [(x0, z0), (x1, z0), (x1, z1), (x0, z1)])

    def obstacle(self, x0, x1, z0, z1, marge=0.3):
        self.obstacles.append([round(x0 - marge, 3), round(x1 + marge, 3), round(z0 - marge, 3), round(z1 + marge, 3)])

    # ---------- Lumières ----------
    def aire(self, salle, nom, centre, vers, haut, large, hauteur, puissance, couleur=(1, 1, 1), ouverture=180):
        """Panneau lumineux : centre, direction éclairée, taille (large × hauteur), watts. Son nom dit s'il s'éteint la nuit."""
        self.lumieres.append({'salle': salle, 'type': 'aire', 'nom': nom, 'centre': centre, 'vers': norm(vers), 'haut': haut, 'taille': [large, hauteur],
                              'puissance': puissance, 'couleur': couleur, 'ouverture': ouverture, 'jour': nom in JOUR})

    def point(self, salle, nom, centre, puissance, couleur, rayon=0.05):
        self.lumieres.append({'salle': salle, 'type': 'point', 'nom': nom, 'centre': centre, 'puissance': puissance, 'couleur': couleur, 'rayon': rayon, 'jour': False})

    def cadreur(self, salle, nom, source, coins, force, couleur, marge=0.12, doux=0.55):
        """Projecteur à couteaux : un volet percé, devant la lampe, taille la lumière au rectangle du tirage, avec un bord
        très doux (doux : sa largeur sur le mur). Pas de demi-lune au-dessus du cadre. coins : bas gauche, bas droit, haut
        droit, haut gauche."""
        c = tuple(sum(p[i] for p in coins) / 4 for i in range(3))
        d, f = math.dist(source, c), 0.11
        large = [add(p, norm(sub(p, c)), marge * 1.35) for p in coins]
        # le volet est d'équerre avec l'axe de la lampe, et plus grand que son cône : aucun rayon ne passe à côté
        axe = norm(sub(c, source))
        trou = [add(source, sub(p, source), f * d / dot(sub(p, source), axe)) for p in large]
        ouvre = max(math.acos(max(-1.0, min(1.0, dot(norm(sub(p, source)), norm(sub(c, source)))))) for p in large)
        u, m = norm(cross(axe, HAUT)), add(source, axe, f * d)
        v, bord = cross(u, axe), f * d * math.tan(min(1.42, ouvre * 1.12)) * 1.05 + 0.05
        dehors = [add(add(m, u, math.copysign(bord, dot(sub(t, m), u))), v, math.copysign(bord, dot(sub(t, m), v))) for t in trou]
        for i in range(4):
            j = (i + 1) % 4
            self.volets.append({'salle': salle, 'points': [trou[i], trou[j], dehors[j], dehors[i]]})
        self.lumieres.append({'salle': salle, 'type': 'spot', 'nom': nom, 'centre': source, 'cible': c, 'demi_angle': ouvre * 1.12, 'flou': 0.05, 'puissance': force * d * d,
                              'couleur': couleur, 'rayon': doux * f / (1 - f) / 2, 'jour': False})

    def spot(self, salle, nom, centre, cible, demi_angle, puissance, couleur, flou=1.0, rayon=0.04):
        self.lumieres.append({'salle': salle, 'type': 'spot', 'nom': nom, 'centre': centre, 'cible': cible, 'demi_angle': demi_angle, 'flou': flou,
                              'puissance': puissance, 'couleur': couleur, 'rayon': rayon, 'jour': False})

    def soleil(self, salle, vers, force, couleur=(1.0, 0.9, 0.76), angle=0.6):
        """Le soleil d'une salle : direction où il se trouve, force, diamètre apparent en degrés (net ou voilé)."""
        self.soleils.append({'salle': salle, 'vers': norm(vers), 'force': force, 'couleur': couleur, 'angle': angle})

    def lueur(self, salle, points, bas, haut=None):
        """Vitre ou verrière vue par le visiteur : polygone convexe et sa luminance (dégradé de bas en haut)."""
        self.lueurs.append({'salle': salle, 'points': points, 'bas': bas, 'haut': haut or bas})

    def cache(self, salle, points):
        """Écran noir, pour le calcul seulement : la lumière n'entre que par les fenêtres."""
        self.caches.append({'salle': salle, 'points': points})

    def titre(self, salle, texte, mur, a, y, corps, cible=None, encre=(0.03, 0.028, 0.026), style='titre'):
        o, ex, n = mur
        c = add(add(add(o, ex, a), HAUT, y), n, 0.004)
        self.textes.append({'salle': salle, 'texte': texte, 'centre': c, 'normale': n, 'corps': corps, 'cible': cible, 'encre': encre, 'style': style})
