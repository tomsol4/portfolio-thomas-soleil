"""Calcule dans Blender la lumière de la maison (architecture.py), une salle à la fois. Lancé par scripts/galerie.py.

    blender -b --factory-startup -P scripts/galerie_3d/cuisson.py -- <dossier> <réduction> <rayons> <salle> [vues | objets]

Dans <dossier> :
  <salle>_jour.npy     ce que reçoit chaque point des murs, du sol, des photos, de la lumière du dehors : soleil, ciel et
                       rebonds (Cycles), puis débruité (Open Image Denoise) sans perdre les ombres nettes ;
  <salle>_lampes.npy   la même chose pour les seules lampes, en deux fois plus petit : la page allume et éteint les deux ;
  <salle>_plein.npy    les points réellement calculés ;
  <salle>_objets.npy   la lumière reçue par chaque sommet des objets (poutres, arbre, mobilier), jour et lampes ;
  <salle>_feuilles.npy celle de chaque feuille ;
  hall_eau.npy         l'endroit où le soleil renvoyé par l'eau touche les voûtes.

`objets` : seulement la lumière des objets et des feuilles, les cartes ne bougent pas.
`vues` : photographies rapides de la salle, pour régler la lumière avant le grand calcul : nom=x,z,cap,tangage,hauteur[,angle].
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

DOSSIER, REDUCTION, ECHANTILLONS, SALLE, *VUES = sys.argv[sys.argv.index('--') + 1:]
REDUCTION, ECHANTILLONS, DOSSIER = float(REDUCTION), int(ECHANTILLONS), os.path.abspath(DOSSIER)
CIEL = str(A.ROOT / '.tools' / 'hdri' / 'kloofendal_48d_partly_cloudy_puresky_2k.hdr')
LUMA = np.array([0.2126, 0.7152, 0.0722], np.float32)
os.makedirs(DOSSIER, exist_ok=True)


def B(p):
    return Vector((p[0], -p[2], p[1]))


def matiere(nom, albedo, feuille=False):
    mat = bpy.data.materials.get(nom)
    if mat:
        return mat
    mat = bpy.data.materials.new(nom)
    mat.use_nodes = True
    nodes, liens = mat.node_tree.nodes, mat.node_tree.links
    nodes.clear()
    bsdf, out = nodes.new('ShaderNodeBsdfDiffuse'), nodes.new('ShaderNodeOutputMaterial')
    bsdf.inputs['Color'].default_value = (*albedo, 1)
    if feuille:      # une feuille laisse passer un peu de soleil
        trans, mix = nodes.new('ShaderNodeBsdfTranslucent'), nodes.new('ShaderNodeMixShader')
        trans.inputs['Color'].default_value = (albedo[0] * 1.3, albedo[1] * 1.5, albedo[2] * 0.6, 1)
        mix.inputs[0].default_value = 0.35
        liens.new(bsdf.outputs[0], mix.inputs[1])
        liens.new(trans.outputs[0], mix.inputs[2])
        liens.new(mix.outputs[0], out.inputs['Surface'])
    else:
        liens.new(bsdf.outputs[0], out.inputs['Surface'])
    return mat


def maillage(nom, sommets, faces, mats, indices=None, uv=None, normales=None):
    me = bpy.data.meshes.new(nom)
    P = np.array(sommets, np.float32)
    me.from_pydata(np.stack([P[:, 0], -P[:, 2], P[:, 1]], 1).tolist(), [], faces)
    for m in mats:
        me.materials.append(m)
    if indices:
        me.polygons.foreach_set('material_index', indices)
    if uv:
        couche = me.uv_layers.new(name='lumiere')
        couche.data.foreach_set('uv', [c for f in faces for i in f for c in uv[i]])
    me.update()
    if normales:
        me.shade_smooth()
        N = np.array(normales, np.float32)
        me.normals_split_custom_set_from_vertices(np.stack([N[:, 0], -N[:, 2], N[:, 1]], 1).tolist())
    obj = bpy.data.objects.new(nom, me)
    bpy.context.collection.objects.link(obj)
    return obj


def decoller(sommets, faces, normales):
    """Là où mesurer la lumière de chaque sommet : un peu vers l'intérieur de sa face, un peu au-dessus. Un sommet posé
    pile contre un mur ne verrait que le noir de ce mur."""
    P, N = np.array(sommets, np.float64), np.array(normales, np.float64)
    somme, nombre = np.zeros_like(P), np.zeros(len(P))
    for f in faces:
        for i in f:
            for j in f:
                if i != j:
                    somme[i] += P[j]
                    nombre[i] += 1
    vers = somme / np.maximum(nombre, 1)[:, None] - P
    vers -= (vers * N).sum(1, keepdims=True) * N
    long = np.linalg.norm(vers, axis=1, keepdims=True)
    return P + vers * np.minimum(0.3, 0.012 / np.maximum(long, 1e-6)) + N * 0.002


def viser(obj, depuis, vers, haut=None):
    z = -(B(vers)).normalized()          # une lampe éclaire vers -Z
    x = (B(haut) if haut else Vector((0, 0, 1))).cross(z)
    if x.length < 1e-4:
        x = Vector((1, 0, 0))
    x.normalize()
    obj.matrix_world = Matrix.Translation(B(depuis)) @ Matrix((x, z.cross(x), z)).transposed().to_4x4()


def lampe(nom, genre):
    data = bpy.data.lights.new(nom, genre)
    obj = bpy.data.objects.new(nom, data)
    bpy.context.collection.objects.link(obj)
    return data, obj


def scene_salle(musee, salle):
    """Une salle seule : ses surfaces, ses objets, ses lampes et son soleil. Des écrans noirs ferment ses portes."""
    noms = list(A.MATIERES)
    mats = [matiere(n, A.MATIERES[n]['albedo']) for n in noms] + [matiere('oeuvre', (0.42, 0.41, 0.39))]
    s, f, idx, uv, nor = [], [], [], [], []
    for p in musee.pans:
        if p['salle'] == salle:
            base = len(s)
            s += p['sommets']
            uv += p['uv1']
            nor += p['normales']
            f += [tuple(base + i for i in t) for t in p['faces']]
            idx += [noms.index(p['matiere'])] * len(p['faces'])
    cadres = [[], []]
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
        nor += [n] * 4
        f += [(base, base + 1, base + 2), (base, base + 2, base + 3)]
        idx += [len(noms)] * 2
        for a, b, la, lb in ((-W / 2 - bag, -H / 2 - bag, W + 2 * bag, bag), (-W / 2 - bag, H / 2, W + 2 * bag, bag), (-W / 2 - bag, -H / 2, bag, H), (W / 2, -H / 2, bag, H)):
            k = len(cadres[0])
            cadres[0] += [at(a + i * la, b + j * lb, 0.001 + e * ep) for e in (0, 1) for j in (0, 1) for i in (0, 1)]
            cadres[1] += [tuple(k + i for i in q) for q in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5))]
    murs = maillage(salle, s, f, mats, idx, uv, nor)
    if cadres[0]:
        maillage('cadres', *cadres, [matiere('cadre', [min(c, 0.5) for c in A.CADRES[salle]['couleur']])])
    noir = mats[noms.index('noir')]
    for c in musee.caches:
        if c['salle'] == salle:
            maillage('cache', c['points'], [tuple(range(len(c['points'])))], [noir])
    for k, v in enumerate(v for v in musee.volets if v['salle'] == salle):
        obj = maillage('volet', v['points'], [(0, 1, 2, 3)], [noir])
        obj.visible_camera, obj['volet'] = False, True      # il ne sert qu'à tailler la lumière des projecteurs
    joints = [j for j in musee.joints if j['salle'] == salle]
    if joints:
        maillage('joints', [p for j in joints for p in j['quad']], [tuple(range(4 * k, 4 * k + 4)) for k in range(len(joints))], [noir])
    pieces, s, f, idx, nor = [p for p in musee.pieces if p['salle'] == salle], [], [], [], []
    for p in pieces:
        base = len(s)
        s += p['sommets']
        nor += p['normales']
        f += [tuple(base + i for i in t) for t in p['faces']]
        idx += [noms.index(p['matiere'])] * len(p['faces'])
    objets = maillage('objets', s, f, mats, idx, None, nor) if s else None
    if objets:      # la lumière se mesure sur un double invisible, à un souffle de la surface
        double = maillage('mesures', decoller(s, f, nor), f, mats, idx, None, nor)
        double.visible_diffuse = double.visible_glossy = double.visible_transmission = double.visible_shadow = double.visible_volume_scatter = False
        objets = double
    feuilles = [q for q in musee.feuilles if q['salle'] == salle]
    ramure = None
    if feuilles:
        s, f = [], []
        for q in feuilles:
            b, m = len(s), A.add(q['p'], q['axe'], q['long'] * 0.45)
            s += [q['p'], A.add(m, q['cote'], q['large']), A.add(q['p'], q['axe'], q['long']), A.add(m, q['cote'], -q['large'])]
            f.append((b, b + 1, b + 2, b + 3))
        verts = [matiere('feuille', (0.15, 0.185, 0.095), True), matiere('feuille_verte', (0.10, 0.155, 0.045), True), matiere('fleur', (0.56, 0.075, 0.25), True), matiere('feuille_citron', (0.075, 0.13, 0.032), True)]
        ramure = maillage('feuilles', s, f, verts, [q.get('genre', 0) for q in feuilles])
    for l in musee.lumieres:
        if l['salle'] != salle:
            continue
        data, obj = lampe(l['nom'], {'aire': 'AREA', 'spot': 'SPOT', 'point': 'POINT'}[l['type']])
        data.energy, data.color, obj['jour'] = l['puissance'], l['couleur'], l['jour']
        if l['type'] == 'point':
            data.shadow_soft_size = l['rayon']
            obj.location = B(l['centre'])
        elif l['type'] == 'aire':
            data.shape, (data.size, data.size_y) = 'RECTANGLE', l['taille']
            data.spread = math.radians(l['ouverture'])
            viser(obj, l['centre'], l['vers'], l['haut'])
        else:
            data.spot_size, data.spot_blend, data.shadow_soft_size = 2 * l['demi_angle'], l['flou'], l['rayon']
            viser(obj, l['centre'], A.sub(l['cible'], l['centre']))
    for l in musee.soleils:
        if l['salle'] == salle:
            data, obj = lampe('soleil', 'SUN')
            obj['jour'] = True
            data.energy, data.color, data.angle = l['force'], l['couleur'], math.radians(l['angle'])
            viser(obj, (0, 30, 0), tuple(-c for c in l['vers']))
    if musee.salles[salle].get('ciel'):
        ciel(musee, next(l for l in musee.soleils if l['salle'] == salle))
    return murs, objets, ramure


def ciel(musee, soleil):
    """Le vrai ciel photographié éclaire la cour ; son soleil est bridé, puisque le nôtre brille déjà."""
    monde = bpy.context.scene.world
    monde.use_nodes = True
    nodes, liens = monde.node_tree.nodes, monde.node_tree.links
    nodes.clear()
    coord, tourne, tex = nodes.new('ShaderNodeTexCoord'), nodes.new('ShaderNodeMapping'), nodes.new('ShaderNodeTexEnvironment')
    borne, fond, out = nodes.new('ShaderNodeVectorMath'), nodes.new('ShaderNodeBackground'), nodes.new('ShaderNodeOutputWorld')
    tex.image = bpy.data.images.load(CIEL)
    # azimut du soleil : dans l'image (colonne 0,5947) et dans la maison
    dans_image = math.atan2(*reversed(direction(0.5947)))
    v = B(soleil['vers'])
    tourne.inputs['Rotation'].default_value = (0, 0, dans_image - math.atan2(v.y, v.x))
    borne.operation = 'MINIMUM'
    borne.inputs[1].default_value = (5, 5, 5)
    fond.inputs['Strength'].default_value = A.CIEL
    liens.new(coord.outputs['Generated'], tourne.inputs['Vector'])
    liens.new(tourne.outputs[0], tex.inputs['Vector'])
    liens.new(tex.outputs['Color'], borne.inputs[0])
    liens.new(borne.outputs[0], fond.inputs['Color'])
    liens.new(fond.outputs[0], out.inputs['Surface'])


def direction(u):
    """Direction horizontale (x, y de Blender) de la colonne u d'une image panoramique."""
    a = (0.5 - u) * 2 * math.pi
    return math.cos(a), math.sin(a)


# ---------- Cartes ----------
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
    lum, n = rgb @ LUMA, 0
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


def choisir(obj):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def cuire_carte(obj, cote, passes):
    image = bpy.data.images.new('carte', cote, cote, float_buffer=True, alpha=True)
    noeuds = []
    for slot in obj.material_slots:      # la carte où écrire, dans chaque matière
        node = slot.material.node_tree.nodes.new('ShaderNodeTexImage')
        node.image = image
        slot.material.node_tree.nodes.active = node
        noeuds.append((slot.material, node))
    choisir(obj)
    bpy.ops.object.bake(type='DIFFUSE', pass_filter=passes, margin=0, use_clear=True, uv_layer='lumiere')
    for mat, node in noeuds:
        mat.node_tree.nodes.remove(node)
    px = np.empty(cote * cote * 4, np.float32)
    image.pixels.foreach_get(px)
    bpy.data.images.remove(image)
    px = px.reshape(cote, cote, 4)
    return px[..., :3], px[..., 3] > 0.5


def cuire_sommets(obj):
    """La lumière reçue par chaque sommet."""
    me = obj.data
    if 'lumiere' in me.color_attributes:      # sinon la seconde couche s'écrirait à côté, et on relirait la première
        me.color_attributes.remove(me.color_attributes['lumiere'])
    me.color_attributes.active_color = me.color_attributes.new('lumiere', 'FLOAT_COLOR', 'POINT')
    choisir(obj)
    bpy.ops.object.bake(type='DIFFUSE', pass_filter={'DIRECT', 'INDIRECT'}, target='VERTEX_COLORS')
    v = np.empty(len(me.vertices) * 4, np.float32)
    me.color_attributes['lumiere'].data.foreach_get('color', v)
    return v.reshape(-1, 4)[:, :3]


# ---------- Photographies d'essai ----------
def photographier(musee, salle):
    scene = bpy.context.scene
    c = scene.cycles
    c.use_denoising, c.denoiser = True, 'OPENIMAGEDENOISE'
    c.use_adaptive_sampling, c.adaptive_threshold = True, 0.05
    scene.render.resolution_x, scene.render.resolution_y = 800, 450
    scene.view_settings.view_transform, scene.view_settings.look = 'AgX', 'AgX - Medium High Contrast'
    scene.view_settings.exposure = math.log2(musee.salles[salle]['expo'][0])
    for l in musee.lueurs:      # les vitres, allumées, invisibles pour le calcul
        if l['salle'] == salle:
            mat = bpy.data.materials.new('vitre')
            mat.use_nodes = True
            nodes = mat.node_tree.nodes
            nodes.clear()
            emi, out = nodes.new('ShaderNodeEmission'), nodes.new('ShaderNodeOutputMaterial')
            emi.inputs['Color'].default_value = (*[v / 3.14 for v in l['bas']], 1)
            mat.node_tree.links.new(emi.outputs[0], out.inputs['Surface'])
            obj = maillage('vitre', l['points'], [tuple(range(len(l['points'])))], [mat])
            obj.visible_diffuse = obj.visible_glossy = obj.visible_shadow = obj.visible_transmission = False
    for vue in VUES:
        nom, v = vue.split('=')
        x, z, cap, tangage, y, *angle = map(float, v.split(','))
        cam = bpy.data.cameras.new(nom)
        cam.sensor_fit, cam.angle = 'VERTICAL', math.radians(angle[0] if angle else 58)
        cam.clip_start = 0.05
        obj = bpy.data.objects.new(nom, cam)
        scene.collection.objects.link(obj)
        a, b = math.radians(cap), math.radians(tangage)
        viser(obj, (x, y, z), (-math.sin(a) * math.cos(b), math.sin(b), -math.cos(a) * math.cos(b)))
        scene.camera = obj
        reglages = scene.render.image_settings
        reglages.file_format, reglages.quality = 'JPEG', 90
        scene.render.filepath = os.path.join(DOSSIER, f'{salle}_{nom}.jpg')
        t = time.time()
        bpy.ops.render.render(write_still=True)
        print(f'VUE {salle} {nom} : {time.time() - t:.0f} s', flush=True)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    c = scene.cycles
    c.device, c.samples = 'CPU', ECHANTILLONS
    c.use_adaptive_sampling = False
    c.max_bounces = c.diffuse_bounces = 8
    c.sample_clamp_indirect = 4
    c.caustics_reflective = c.caustics_refractive = False
    scene.world = bpy.data.worlds.new('dehors')
    musee = A.cartes(A.Musee(), REDUCTION)
    murs, objets, ramure = scene_salle(musee, SALLE)
    seuls = VUES == ['objets']
    if VUES and not seuls:
        photographier(musee, SALLE)
        return
    lampes = [o for o in scene.objects if o.type == 'LIGHT']
    ciel_, nuit = scene.world, bpy.data.worlds.new('nuit')
    sommets, feuillage = [], []
    for couche in ('jour', 'lampes'):
        for l in lampes:
            l.hide_render = bool(l.get('jour')) != (couche == 'jour')
        for o in bpy.data.objects:
            if o.get('volet'):
                o.hide_render = couche == 'jour'
        scene.world = ciel_ if couche == 'jour' else nuit
        cote, debut = musee.salles[SALLE]['cote'] // (1 if couche == 'jour' else 2), time.time()
        if not seuls:
            c.samples = ECHANTILLONS
            brut, plein = cuire_carte(murs, cote, {'DIRECT', 'INDIRECT'})
            net, eclats = ebarber(brut, plein)
            net = etendre(reborder(net, plein), plein, 8)
            cuit = time.time()
            net = np.maximum(debruiter(net, SALLE), 0)
            net = np.maximum(debruiter(net, SALLE), 0)      # deux passes : la première laisse des plaques de grain
            np.save(os.path.join(DOSSIER, f'{SALLE}_{couche}.npy'), etendre(net, plein, 8).astype(np.float32))
            np.save(os.path.join(DOSSIER, f'{SALLE}_{couche}_plein.npy'), plein)
        fini = time.time()
        c.samples = max(512, ECHANTILLONS * 8)
        if objets:
            sommets.append(cuire_sommets(objets))
        if ramure:
            c.samples = max(128, ECHANTILLONS * 2)
            feuillage.append(cuire_sommets(ramure).reshape(-1, 4, 3).mean(1))
        print(f'OBJETS {SALLE} {couche} : {time.time() - fini:.0f} s', flush=True)
        if seuls:
            continue
        lum = net[plein] @ LUMA
        q = np.percentile(lum, [5, 50, 95, 99.9])
        print(f'LUMIERE {SALLE} {couche} ({cote} px) : {cuit - debut:.0f} s de calcul, {fini - cuit:.0f} s de débruitage, {eclats} éclats ôtés ; '
              f'médiane {q[1]:.3f}, 5 % {q[0]:.3f}, 95 % {q[2]:.2f}, max {q[3]:.2f}', flush=True)
    if sommets:
        np.save(os.path.join(DOSSIER, f'{SALLE}_objets.npy'), np.stack(sommets, 1))
    if feuillage:
        np.save(os.path.join(DOSSIER, f'{SALLE}_feuilles.npy'), np.stack(feuillage, 1))
    if SALLE == 'hall' and not seuls:      # le même soleil, renvoyé par l'eau : il monte à travers le bassin et touche les voûtes
        s, cote = next(l for l in musee.soleils if l['salle'] == 'hall'), musee.salles['hall']['cote'] // 2
        for obj in list(scene.objects):
            if obj.type == 'LIGHT':
                bpy.data.objects.remove(obj)
        scene.world = bpy.data.worlds.new('nuit')
        eau = [p for p in murs.data.polygons if murs.data.materials[p.material_index].name == 'eau']
        import bmesh
        bm = bmesh.new()
        bm.from_mesh(murs.data)
        bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[bm.faces[p.index] for p in eau], context='FACES')
        bm.to_mesh(murs.data)
        data, obj = lampe('reflet', 'SUN')
        data.energy, data.angle = 1.0, math.radians(2.6)
        viser(obj, (0, -30, 0), (-s['vers'][0], s['vers'][1], -s['vers'][2]))
        c.samples = 24
        masque, plein = cuire_carte(murs, cote, {'DIRECT'})
        np.save(os.path.join(DOSSIER, 'hall_eau.npy'), etendre(masque, plein, 6)[..., 0].astype(np.float32))


main()
