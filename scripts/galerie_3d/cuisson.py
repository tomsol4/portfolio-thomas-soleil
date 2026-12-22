"""Calcule dans Blender la lumière du musée (architecture.py), salle par salle. Lancé par scripts/galerie.py.

    blender -b --factory-startup -P scripts/galerie_3d/cuisson.py -- <dossier> <côté> <échantillons> [salle,salle…]

Pour chaque salle, <dossier>/<salle>.npy : ce que reçoit chaque point de ses murs, de son sol, de ses photos, soleil,
ciel, projecteurs et rebonds compris (Cycles), puis débruité (Open Image Denoise) sans perdre les ombres nettes.
"""
import math
import os
import sys
import time

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import architecture as A

DOSSIER, COTE, ECHANTILLONS, *RESTE = sys.argv[sys.argv.index('--') + 1:]
COTE, ECHANTILLONS, DOSSIER = int(COTE), int(ECHANTILLONS), os.path.abspath(DOSSIER)
os.makedirs(DOSSIER, exist_ok=True)


def B(p):
    return Vector((p[0], -p[2], p[1]))


def matiere(nom, albedo):
    mat = bpy.data.materials.get(nom)
    if mat:
        return mat
    mat = bpy.data.materials.new(nom)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    bsdf, out = nodes.new('ShaderNodeBsdfDiffuse'), nodes.new('ShaderNodeOutputMaterial')
    bsdf.inputs['Color'].default_value = (*albedo, 1)
    mat.node_tree.links.new(bsdf.outputs[0], out.inputs['Surface'])
    return mat


def maillage(nom, sommets, faces, mats, indices=None, uv=None):
    me = bpy.data.meshes.new(nom)
    me.from_pydata([B(p) for p in sommets], [], faces)
    for m in mats:
        me.materials.append(m)
    if indices:
        me.polygons.foreach_set('material_index', indices)
    if uv:
        couche = me.uv_layers.new(name='lumiere')
        couche.data.foreach_set('uv', [c for f in faces for i in f for c in uv[i]])
    me.update()
    obj = bpy.data.objects.new(nom, me)
    bpy.context.collection.objects.link(obj)
    return obj


def polygones(listes):
    base, faces = 0, []
    for q in listes:
        faces.append(tuple(range(base, base + len(q))))
        base += len(q)
    return faces


def boite(nom, o, ex, ey, ez, mat):
    """Boîte de coin o et d'arêtes ex, ey, ez."""
    s = [o]
    s = s + [A.add(p, ex) for p in s]
    s = s + [A.add(p, ey) for p in s]
    s = s + [A.add(p, ez) for p in s]
    maillage(nom, s, [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)], [mat])


def viser(obj, depuis, vers, haut=None):
    z = -(B(vers)).normalized()          # une lampe éclaire vers -Z
    x = (B(haut) if haut else Vector((0, 0, 1))).cross(z)
    if x.length < 1e-4:
        x = Vector((1, 0, 0))
    x.normalize()
    obj.matrix_world = Matrix.Translation(B(depuis)) @ Matrix((x, z.cross(x), z)).transposed().to_4x4()


def au_soleil(p, musee):
    """Vrai pour les surfaces où le soleil peut se poser : le sol de la salle au rai de lumière, le tour de sa fenêtre."""
    s, f = musee.soleil, musee.soleil['fenetre']
    if p['salle'] != s['salle']:
        return False
    dedans = lambda v: f['x'][0] - 0.01 <= v[0] <= f['x'][1] + 0.01 and v[1] > 1 and v[2] >= f['z'][0] - 1e-6
    return all(abs(v[1]) < 1e-6 and v[2] <= f['z'][0] + 1e-6 for v in p['sommets']) or all(map(dedans, p['sommets']))


def scene_musee(musee):
    salles = {}
    noms = list(A.MATIERES)
    mats = [matiere(n, A.MATIERES[n]['albedo']) for n in noms] + [matiere('oeuvre', (0.5, 0.49, 0.47))]
    for salle in musee.salles:
        s, f, idx, uv = [], [], [], []
        soleil = [p for p in musee.pans if p['salle'] == salle and au_soleil(p, musee)]
        for p in musee.pans:
            if p['salle'] == salle and p not in soleil:
                base = len(s)
                s += p['sommets']
                uv += p['uv1']
                f += [tuple(base + i for i in t) for t in p['faces']]
                idx += [noms.index(p['matiere'])] * len(p['faces'])
        for o in musee.oeuvres:
            if o['salle'] != salle:
                continue
            style = A.CADRES[salle]
            ep, bag, n, d = style['epaisseur'], style['baguette'], o['normale'], o['droite']
            W, H = o['w'] + 2 * o['marge'], o['h'] + 2 * o['marge']
            at = lambda a, b, c: A.add(A.add(A.add(o['centre'], d, a), A.HAUT, b), n, c)
            base = len(s)
            s += [at(-W / 2, -H / 2, ep - 0.014), at(W / 2, -H / 2, ep - 0.014), at(W / 2, H / 2, ep - 0.014), at(-W / 2, H / 2, ep - 0.014)]
            uv += o['uv1']
            f += [(base, base + 1, base + 2), (base, base + 2, base + 3)]
            idx += [len(noms)] * 2
            cadre = matiere('cadre_' + salle, [min(c, 0.5) for c in style['couleur']])
            v = lambda k, vec: tuple(k * c for c in vec)
            for a, b, la, lb in ((-W / 2 - bag, -H / 2 - bag, W + 2 * bag, bag), (-W / 2 - bag, H / 2, W + 2 * bag, bag),
                                 (-W / 2 - bag, -H / 2, bag, H), (W / 2, -H / 2, bag, H)):
                boite('cadre', at(a, b, 0.001), v(la, d), v(lb, A.HAUT), v(ep, n), cadre)
        salles[salle] = [maillage(salle, s, f, mats, idx, uv)]
        if soleil:
            base = np.cumsum([0] + [len(p['sommets']) for p in soleil]).tolist()
            salles[salle].append(maillage(salle + '_soleil', [v for p in soleil for v in p['sommets']], [tuple(b + i for i in t) for b, p in zip(base, soleil) for t in p['faces']], mats,
                                          [noms.index(p['matiere']) for p in soleil for _ in p['faces']], [v for p in soleil for v in p['uv1']]))
    noir = mats[noms.index('noir')]
    teinte = lambda o: mats[noms.index(o['matiere'])]
    maillage('doublures', [p for q in musee.dos for p in q], polygones(musee.dos), [noir])
    for o in musee.objets:
        if 'quad' in o:
            q = o['quad']      # prolongé derrière le mur : aucune lumière du dehors ne passe par la fente
            maillage('joint', [A.add(q[0], A.HAUT, -0.1), A.add(q[1], A.HAUT, -0.1), A.add(q[2], A.HAUT, 0.2), A.add(q[3], A.HAUT, 0.2)] if 'fond' in o else q, [(0, 1, 2, 3)], [noir if 'fond' in o else teinte(o)])
        elif 'boite' in o:
            x0, y0, z0, x1, y1, z1 = o['boite']
            boite('barre', (x0, y0, z0), (x1 - x0, 0, 0), (0, y1 - y0, 0), (0, 0, z1 - z0), teinte(o))
    # derrière les vitres, un volet noir : le soleil n'entre que par la fenêtre de La Garde
    for l in musee.lueurs:
        if l['salle'] in ('garde', 'couvent'):
            continue
        p = l['points']
        n = A.norm(A.cross(A.sub(p[1], p[0]), A.sub(p[2], p[0])))
        c = tuple(sum(q[i] for q in p) / len(p) for i in range(3))
        salle = musee.salles[l['salle']]['contour']
        dedans = (sum(q[0] for q in salle) / len(salle), 1.5, sum(q[1] for q in salle) / len(salle))
        k = 0.06 if A.dot(n, A.sub(dedans, c)) < 0 else -0.06
        grand = [A.add(q, A.norm(A.sub(q, c)), 0.35) for q in p]      # plus large que la vitre : le soleil, oblique, passerait sur les côtés
        maillage('volet', [A.add(q, n, k) for q in grand], [tuple(range(len(p)))], [noir])
    # un écran dans l'épaisseur du mur sud de La Garde : le soleil ne passe que par sa fenêtre
    f = musee.soleil['fenetre']
    (a0, a1), (b0, b1), z = f['x'], f['y'], sum(f['z']) / 2
    for x0, x1, y0, y1 in ((-30, a0, 2.7, 30), (a1, 40, 2.7, 30), (a0, a1, 2.7, b0), (a0, a1, b1, 30)):
        maillage('ecran', [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], [(0, 1, 2, 3)], [noir])
    for l in musee.lumieres:
        genre = 'AREA' if l['type'] == 'aire' else 'SPOT'
        lampe = bpy.data.lights.new(l['nom'], genre)
        lampe.energy, lampe.color = l['puissance'], l['couleur']
        obj = bpy.data.objects.new(l['nom'], lampe)
        bpy.context.collection.objects.link(obj)
        if genre == 'AREA':
            lampe.shape, (lampe.size, lampe.size_y) = 'RECTANGLE', l['taille']
            lampe.spread = math.radians(l['ouverture'])
            viser(obj, l['centre'], l['vers'], l['haut'])
        else:
            lampe.spot_size, lampe.spot_blend, lampe.shadow_soft_size = 2 * l['demi_angle'], l['flou'], l['rayon']
            viser(obj, l['centre'], A.sub(l['cible'], l['centre']))
    soleil = bpy.data.lights.new('soleil', 'SUN')
    soleil.energy, soleil.color, soleil.angle = musee.soleil['force'], musee.soleil['couleur'], math.radians(0.7)
    obj = bpy.data.objects.new('soleil', soleil)
    bpy.context.collection.objects.link(obj)
    viser(obj, (0, 30, 30), tuple(-c for c in musee.soleil['vers']))
    eclaire = bpy.data.collections.new('au_soleil')        # il n'éclaire que le sol et l'encadrement de la fenêtre : jamais un tirage
    eclaire.objects.link(salles[musee.soleil['salle']][1])
    obj.light_linking.receiver_collection = eclaire
    return salles


def etendre(rgb, plein, pas):
    """Prolonge la lumière au-delà du bord de chaque pan (moyenne des voisins connus)."""
    rgb, plein = rgb.copy(), plein.copy()
    for _ in range(pas):
        somme, nombre = np.zeros_like(rgb), np.zeros(plein.shape, np.float32)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            voisin = np.roll(plein, (dy, dx), (0, 1))
            somme += np.roll(rgb, (dy, dx), (0, 1)) * voisin[..., None]
            nombre += voisin
        neuf = ~plein & (nombre > 0)
        rgb[neuf] = somme[neuf] / nombre[neuf][:, None]
        plein |= neuf
    return rgb


def ebarber(rgb, plein):
    """Au bord exact d'un pan, Cycles vise parfois à côté et ramène un point bien trop clair, que le débruitage étale en
    un rond de lumière : on le ramène au niveau de ses voisins."""
    rgb, h, w = rgb.copy(), *plein.shape
    p = np.pad(plein, 2)
    interieur = np.ones_like(plein)
    for dy in range(-2, 3):
        for dx in range(-2, 3):
            interieur &= p[2 + dy:2 + dy + h, 2 + dx:2 + dx + w]
    lum, n = rgb @ np.array([0.2126, 0.7152, 0.0722], np.float32), 0
    for y, x in np.argwhere(plein & ~interieur):
        zone = np.s_[max(y - 4, 0):y + 5, max(x - 4, 0):x + 5]
        niveau = 1.6 * np.median(lum[zone][plein[zone]]) + 0.02
        if lum[y, x] > niveau:
            rgb[y, x] *= niveau / lum[y, x]
            n += 1
    return rgb, n


def reborder(rgb, plein):
    """La dernière rangée de points de chaque pan déborde parfois derrière le mur voisin (trop sombre) : elle reprend la
    valeur des points juste à l'intérieur. Les angles sont nets et sans taches."""
    dedans = plein.copy()
    for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        dedans &= np.roll(plein, (dy, dx), (0, 1))
    proche = etendre(rgb, dedans, 1)
    voisin = np.zeros_like(plein)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            voisin |= np.roll(dedans, (dy, dx), (0, 1))
    bord = plein & ~dedans & voisin
    rgb = rgb.copy()
    rgb[bord] = proche[bord]
    return rgb


def debruiter(rgb, nom):
    """Open Image Denoise, tel que Cycles l'embarque : la carte est « photographiée » à plat, un pixel pour un pixel."""
    h, w = rgb.shape[:2]
    scene = bpy.data.scenes.new('debruitage')
    scene.world = bpy.data.worlds.new('noir')
    image = bpy.data.images.new(nom, w, h, float_buffer=True, alpha=False)
    image.colorspace_settings.name = 'Non-Color'
    px = np.ones((h, w, 4), np.float32)
    px[..., :3] = rgb
    image.pixels.foreach_set(px.ravel())
    image.update()
    mat = bpy.data.materials.new('carte')
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    tex, emi, out = nodes.new('ShaderNodeTexImage'), nodes.new('ShaderNodeEmission'), nodes.new('ShaderNodeOutputMaterial')
    tex.image, tex.interpolation = image, 'Closest'
    mat.node_tree.links.new(tex.outputs['Color'], emi.inputs['Color'])
    mat.node_tree.links.new(emi.outputs[0], out.inputs['Surface'])
    me = bpy.data.meshes.new('plan')
    me.from_pydata([(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], [], [(0, 1, 2, 3)])
    couche = me.uv_layers.new()
    couche.data.foreach_set('uv', [0, 0, 1, 0, 1, 1, 0, 1])
    me.materials.append(mat)
    scene.collection.objects.link(bpy.data.objects.new('plan', me))
    cam = bpy.data.cameras.new('plat')
    cam.type, cam.ortho_scale = 'ORTHO', 2
    obj = bpy.data.objects.new('plat', cam)
    obj.location.z = 1
    scene.collection.objects.link(obj)
    scene.camera = obj
    scene.render.engine = 'CYCLES'
    scene.cycles.samples, scene.cycles.use_adaptive_sampling = 1, False
    scene.cycles.pixel_filter_type = 'BOX'
    scene.cycles.filter_width = 0.01
    scene.cycles.use_denoising, scene.cycles.denoiser = True, 'OPENIMAGEDENOISE'
    scene.cycles.denoising_input_passes = 'RGB'
    scene.cycles.denoising_prefilter = 'NONE'
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = w, h, 100
    scene.view_settings.view_transform = 'Raw'
    reglages = scene.render.image_settings
    reglages.file_format, reglages.color_depth, reglages.color_mode = 'OPEN_EXR', '32', 'RGB'
    scene.render.filepath = os.path.join(DOSSIER, f'{nom}_net.exr')
    bpy.ops.render.render(write_still=True, scene=scene.name)
    lu = bpy.data.images.load(scene.render.filepath, check_existing=False)
    lu.colorspace_settings.name = 'Non-Color'
    net = np.empty(w * h * 4, np.float32)
    lu.pixels.foreach_get(net)
    bpy.data.images.remove(lu)
    os.remove(scene.render.filepath)
    bpy.data.scenes.remove(scene)
    return net.reshape(h, w, 4)[..., :3]


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    c = scene.cycles
    c.device, c.samples = 'CPU', ECHANTILLONS
    c.use_adaptive_sampling = False
    c.max_bounces = c.diffuse_bounces = 10
    c.sample_clamp_indirect = 4
    c.caustics_reflective = c.caustics_refractive = False
    scene.world = bpy.data.worlds.new('dehors')
    musee = A.cartes(A.Musee(), COTE, bord=4 if COTE >= 2048 else 3)
    salles = scene_musee(musee)
    demandees = RESTE[0].split(',') if RESTE else list(musee.salles)
    for nom in demandees:
        debut, objets = time.time(), salles[nom]
        image = bpy.data.images.new('carte_' + nom, COTE, COTE, float_buffer=True, alpha=True)
        noeuds = []
        for slot in objets[0].material_slots:      # la carte où écrire, dans chaque matière
            node = slot.material.node_tree.nodes.new('ShaderNodeTexImage')
            node.image = image
            slot.material.node_tree.nodes.active = node
            noeuds.append((slot.material, node))
        bpy.ops.object.select_all(action='DESELECT')
        for obj in objets:
            obj.select_set(True)
        bpy.context.view_layer.objects.active = objets[0]
        bpy.ops.object.bake(type='DIFFUSE', pass_filter={'DIRECT', 'INDIRECT'}, margin=0, use_clear=True, uv_layer='lumiere')
        for mat, node in noeuds:
            mat.node_tree.nodes.remove(node)
        px = np.empty(COTE * COTE * 4, np.float32)
        image.pixels.foreach_get(px)
        bpy.data.images.remove(image)
        px = px.reshape(COTE, COTE, 4)
        plein = px[..., 3] > 0.5
        net, eclats = ebarber(px[..., :3], plein)
        brut = etendre(reborder(net, plein), plein, 8)
        cuit = time.time()
        net = np.maximum(debruiter(brut, nom), 0)
        net = np.maximum(debruiter(net, nom), 0)      # deux passes : la première laisse des plaques de grain
        net = etendre(net, plein, 8)
        np.save(os.path.join(DOSSIER, f'{nom}.npy'), net.astype(np.float32))
        np.save(os.path.join(DOSSIER, f'{nom}_plein.npy'), plein)
        lum = net[plein] @ np.array([0.2126, 0.7152, 0.0722], np.float32)
        q = np.percentile(lum, [5, 50, 95, 99.9])
        print(f'LUMIERE {nom} : {cuit - debut:.0f} s de calcul, {time.time() - cuit:.0f} s de débruitage ; {eclats} éclats ôtés ; '
              f'médiane {q[1]:.3f}, 5 % {q[0]:.3f}, 95 % {q[2]:.2f}, max {q[3]:.2f}', flush=True)


main()
