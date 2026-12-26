"""Galerie 3D des projets personnels (regards/galerie/) : tout ce qu'elle charge est publié avec le site,
et la visite fonctionne dans Chrome (photo en grand, bouton « retour », gestes, page actualisée, achat d'un tirage).

La galerie elle-même est fabriquée par scripts/galerie.py (dans Blender)."""
from array import array
from bisect import bisect_left, bisect_right
import json
import math
import re
import unittest

import support
from support import ROOT, CHROME, expect, offline, watch_errors
from playwright.sync_api import sync_playwright
from contact_form import FORM_ACTION

GALLERY = ROOT / 'regards/galerie'
OPTIMIZED = ROOT / 'images/optimized'

# Le salon des tirages : d'où l'on regarde, ce qui est au mur, et si les cotes collent au cadre (leur plus grand écart, en
# pixels). « faux » : ce qui est coupé, caché ou recouvert, vu de face.
PRINT_ROOM = r"""() => { const { musee, visite, ui } = __galerie, t = musee.tiree, o = visite.orbite, { l: droite, h: bas } = ui.achat.zone, [a, b, c] = t.coins;
    const ecran = v => { const p = v.clone().project(visite.camera); return [(p.x + 1) / 2 * innerWidth, (1 - p.y) / 2 * innerHeight]; };
    const haut = b.clone().sub(c).normalize(), cote = b.clone().sub(a).normalize(), faux = [];
    let ecart = 0;
    for (const [nom, p, q, dehors] of [['large', a, b, haut], ['haut', b, c, cote]]) {
        const trait = document.querySelector(`#cotes .${nom} path`).getAttribute('d').match(/-?[\d.]+/g).map(Number);
        // à 13 pixels du bord du cadre que l'on voit : celui de devant, ou celui qui touche le mur
        const loin = Math.min(...[0, t.epaisseur].map(e => {
            const [P, Q] = [p, q].map(v => ecran(v.clone().addScaledVector(dehors, t.cadre).addScaledVector(o.n, -e))), d = Math.hypot(Q[0] - P[0], Q[1] - P[1]), u = [(Q[1] - P[1]) / d, (P[0] - Q[0]) / d];
            if (Math.min((trait[0] - P[0]) * u[0] + (trait[1] - P[1]) * u[1], (trait[2] - Q[0]) * u[0] + (trait[3] - Q[1]) * u[1]) < 11) ecart = 99;      // une cote qui passerait sur la tranche du cadre
            return Math.max(Math.hypot(trait[0] - P[0] - 13 * u[0], trait[1] - P[1] - 13 * u[1]), Math.hypot(trait[2] - Q[0] - 13 * u[0], trait[3] - Q[1] - 13 * u[1]));
        }));
        ecart = Math.max(ecart, loin);
    }
    const boite = e => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; }, dedans = r => r[0] >= 0 && r[1] >= 0 && r[2] <= droite && r[3] <= bas, touche = (r, s) => r[0] < s[2] && s[0] < r[2] && r[1] < s[3] && s[1] < r[3];
    const [A, C] = [[a, -1], [c, 1]].map(([p, s]) => ecran(p.clone().addScaledVector(cote, s * t.cadre).addScaledVector(haut, -s * t.cadre))), tirage = [...A, ...C];
    const boutons = ['achat-fermer', 'achat-face'].map(id => document.getElementById(id)).filter(e => !e.hidden).map(boite), demander = boite(document.getElementById('achat-suite'));
    if (!dedans(tirage)) faux.push(['tirage coupé', tirage]);
    if (boutons.some(r => touche(r, tirage))) faux.push(['tirage sous un bouton', tirage]);
    if (demander[3] > innerHeight || demander[1] < 0) faux.push(['« Demander ce tirage » hors de l’écran', demander]);
    for (const g of document.querySelectorAll('#cotes g')) { const r = boite(g.lastElementChild);
        if (g.style.opacity === '0' || !dedans(r) || touche(r, tirage) || boutons.some(s => touche(r, s))) faux.push(['cote illisible', r]); }
    return { angle: o.a * 180 / Math.PI, distance: o.r, ecart, faux, bonne: t.photo === ui.achat.oeuvre.photo, choix: ui.achat.resume(), taille: ui.achat.format.taille[1], centre: ecran(a.clone().add(c).multiplyScalar(0.5)) }; }"""
# Où l'on est, pour comparer avant et après avoir actualisé la page.
PLACE = """() => { const { visite, ui, pose, musee: { tiree } } = __galerie, o = visite.orbite, n = v => Math.round(v * 1000) / 1000;
    return { vue: [pose.pos.x, pose.pos.y, pose.pos.z, Math.cos(pose.cap), Math.sin(pose.cap), pose.tangage].map(n), salle: visite.salle, photo: visite.face, nuit: visite.nuitVoulue, adresse: location.hash,
        ecran: ui.etat.vue ?? null, tirage: o && ui.achat.resume(), etape: o && ui.achat.ou, replie: o && ui.achat.plie, mur: ui.etat.vue === 'piece' && [tiree.photo, tiree.papier.join(' × '), tiree.cadre] }; }"""
# La croix de la fenêtre des choix : pour chaque photo, ce qui la cache ou la touche.
CROSS = """() => { const { ui } = __galerie, panneau = document.getElementById('achat'), croix = document.getElementById('achat-croix'), boite = e => e.getBoundingClientRect(), faux = [];
    for (const o of ui.oeuvres) if (o.vente.length) {
        ui.achat.preparer(o.index); panneau.scrollTop = 0;
        const c = boite(croix), touche = (r, marge) => r.width && r.right > c.left + marge && r.left < c.right - marge && r.bottom > c.top + marge && r.top < c.bottom - marge;
        if (!croix.contains(document.elementFromPoint((c.left + c.right) / 2, (c.top + c.bottom) / 2))) faux.push([o.id, 'cachée']);
        for (const id of ['achat-titre', 'achat-sous']) { const r = document.createRange(); r.selectNodeContents(document.getElementById(id)); if ([...r.getClientRects()].some(q => touche(q, 8))) faux.push([o.id, id]); }
        for (const e of panneau.querySelectorAll('button:not(#achat-croix), label')) if (touche(boite(e), 1)) faux.push([o.id, e.id || e.textContent.trim() || 'une photo de la bande']);
    }
    return faux; }"""


class Gallery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = json.loads((GALLERY / 'plan.json').read_text(encoding='utf-8'))
        cls.page = (GALLERY / 'index.html').read_text(encoding='utf-8')

    def test_engine_is_in_the_site(self):
        """Le moteur 3D est copié dans le site : aucune dépendance à un autre site, et chaque module est là."""
        importmap = json.loads(re.search(r'<script type="importmap">(.*?)</script>', self.page, re.S)[1])['imports']
        for name, path in importmap.items():
            with self.subTest(module=name):
                self.assertTrue(path.startswith('./'), f'{name} doit venir du site, pas de {path}')
                self.assertTrue((GALLERY / path).is_file(), path)
        self.assertTrue((GALLERY / 'lib/LICENSE').is_file(), 'licence de three.js gardée avec le moteur')
        code = self.page
        for file in [*GALLERY.glob('*.js'), GALLERY / 'style.css']:
            source = file.read_text(encoding='utf-8')
            code += source
            for module in re.findall(r"(?:from |import\()'(\./[^'?]+)", source):
                self.assertTrue((GALLERY / module).is_file(), f'{file.name} → {module}')
        # une seule version pour tous les modules : sinon le navigateur en mélangerait deux
        self.assertEqual(len(set(re.findall(r'\.(?:js|css)\?v=(\d+)', code))), 1, 'même numéro « ?v= » partout')
        # aucune adresse extérieure (seul l'aperçu local est proposé quand on ouvre le fichier par un double-clic)
        self.assertNotRegex(code, r'https?://(?!www\.tsoleil\.fr|localhost:8765/)', 'aucune adresse extérieure')

    def test_every_loaded_file_exists(self):
        """Géométrie et lumière de chaque salle, matières, photos, ciel et paysage de la baie : tous les fichiers existent."""
        self.assertEqual(set(self.plan['lumieres']), set(self.plan['salles']))
        for name, room in self.plan['salles'].items():
            self.assertTrue((GALLERY / room['geometrie']).is_file(), name)
            for light in self.plan['lumieres'][name].values():
                self.assertTrue((GALLERY / light['fichier']).is_file(), name)
                self.assertTrue((GALLERY / light['legere']).is_file(), name)
        for name, material in self.plan['matieres'].items():
            if 'motif' in material:
                self.assertTrue((GALLERY / f"matieres/{material['motif']}.webp").is_file(), name)
        view = self.plan['matieres']['vue']
        for width in view['tailles']:
            self.assertTrue((OPTIMIZED / f"{view['photo']}-{width}.webp").is_file(), 'paysage de la baie')
        for file in (self.plan['apercus'], self.plan['ciel']['fichier'], self.plan['eau']['masque'], 'accueil.jpg', 'accueil-debout.jpg'):
            self.assertTrue((GALLERY / file).is_file(), file)
        hanging = json.loads((GALLERY / 'accrochage.json').read_text(encoding='utf-8'))
        self.assertEqual([art['photo'] for art in hanging], [art['photo'] for art in self.plan['oeuvres']])
        for art in self.plan['oeuvres']:
            with self.subTest(photo=art['photo']):
                self.assertTrue(art['tailles'], 'au moins une taille de photo')
                for width in art['tailles']:
                    self.assertTrue((OPTIMIZED / f"{art['photo']}-{width}.webp").is_file(), width)

    def test_gallery_stays_light(self):
        """Ce qu'il faut pour toute la visite (hors photos) reste raisonnable sur un téléphone."""
        files = [GALLERY / 'plan.json', GALLERY / 'accueil.jpg', *GALLERY.glob('*.webp'), *GALLERY.glob('*.js'), *GALLERY.glob('lib/*.js'),
                 *GALLERY.glob('geometrie/*'), *GALLERY.glob('lumiere/*'), *GALLERY.glob('matieres/*')]
        self.assertLess(sum(f.stat().st_size for f in files) / 1e6, 14, 'en Mo')

    def test_hanging_follows_the_choices(self):
        """Chaque photo choisie (data/galerie-accrochage.json) est accrochée, dans sa salle, à une taille visible."""
        choices = json.loads((ROOT / 'data/galerie-accrochage.json').read_text(encoding='utf-8'))
        wanted = {(room, 'projet_perso_' + (photo if isinstance(photo, str) else photo['photo']))
                  for room, content in choices['salles'].items() for wall in content['murs'].values() for photo in wall}
        self.assertEqual(wanted, {(art['salle'], art['photo']) for art in self.plan['oeuvres']}, 'relancer python scripts/galerie.py')
        for art in self.plan['oeuvres']:
            with self.subTest(photo=art['photo']):
                self.assertGreater(min(art['w'], art['h']), 0.5)
        self.assertEqual(set(self.plan['visite']), {name for name, room in self.plan['salles'].items() if not room.get('annexe')}, 'toutes les salles sont dans la visite')

    def test_labels_follow_the_choices(self):
        """Chaque cartel (data/galerie-cartels.json) vise une salle ou une photo accrochée, et la visite l'affiche ;
        chaque salle a sa photo maîtresse, celle que l'on voit en arrivant."""
        labels = json.loads((ROOT / 'data/galerie-cartels.json').read_text(encoding='utf-8'))
        self.assertLessEqual(set(labels['salles']), set(self.plan['salles']))
        arts = {art['photo'].removeprefix('projet_perso_'): art for art in self.plan['oeuvres']}
        self.assertLessEqual(set(labels['photos']), set(arts), 'cartel d’une photo qui n’est pas accrochée')
        for photo, art in arts.items():
            label = {**labels['salles'].get(art['salle'], {}), **labels['photos'].get(photo, {})}
            self.assertEqual({key: value for key, value in label.items() if value}, art['cartel'], f'{photo} : relancer python scripts/galerie.py --sans-lumiere')
        for name, room in self.plan['salles'].items():
            if not room.get('annexe'):
                self.assertIn(room.get('maitresse'), {art['id'] for art in self.plan['oeuvres'] if art['salle'] == name}, name)

    def test_walls_share_their_edges(self):
        """Deux murs qui se touchent ont les mêmes points le long de leur bord commun, même d'une salle à l'autre : sinon la
        carte graphique laisse entre eux une fente d'un pixel, et l'on y voit le ciel."""
        lines, edges = {}, set()
        for mesh in self.plan['maillages']:
            room = self.plan['salles'][mesh['salle']]
            *corner, grain = room['boite']
            origin = [round(value / grain) for value in corner]
            self.assertEqual([value * grain for value in origin], corner, f"{mesh['salle']} : pas sur la grille commune")
            data = (GALLERY / room['geometrie']).read_bytes()
            raw = array('H', data[mesh['position']:mesh['position'] + mesh['sommets'] * 8])
            points = [tuple(raw[4 * i + k] + origin[k] for k in range(3)) for i in range(mesh['sommets'])]
            index = array('I' if mesh['grand'] else 'H', data[mesh['index']:mesh['index'] + mesh['indices'] * (4 if mesh['grand'] else 2)])
            for point in points:
                for k in range(3):
                    lines.setdefault((k, *point[:k], *point[k + 1:]), set()).add(point[k])
            for i in range(0, len(index), 3):
                triangle = [points[j] for j in index[i:i + 3]]
                for p, q in zip(triangle, triangle[1:] + triangle[:1]):
                    along = [k for k in range(3) if p[k] != q[k]]
                    if len(along) == 1:
                        edges.add((along[0], min(p, q), max(p, q)))
        lines = {key: sorted(values) for key, values in lines.items()}
        gaps = []
        for k, p, q in edges:
            line = lines[(k, *p[:k], *p[k + 1:])]
            if bisect_left(line, q[k] - 1) > bisect_right(line, p[k] + 1):
                gaps.append([[round(value * grain, 3) for value in point] for point in (p, q)])
        self.assertGreater(len(edges), 5000)
        self.assertEqual(gaps, [], f'{len(gaps)} bords non partagés')

    def test_prints_follow_the_choices(self):
        """Les tirages (data/tirages.json) : chaque photo propose les formats standard qui ont ses proportions ; prix et
        cadres sont ceux que l'on a choisis ; une photo retirée de la vente n'y est pas ; la demande part par le formulaire du site."""
        choices = json.loads((ROOT / 'data/tirages.json').read_text(encoding='utf-8'))
        again = 'relancer python scripts/galerie.py --sans-lumiere'
        self.assertEqual(self.plan['tirages']['formats'], choices['formats'], again)
        self.assertEqual(self.plan['tirages']['finitions'], choices['finitions'], again)
        self.assertEqual(self.plan['tirages']['envoi'], FORM_ACTION)
        arts = {art['photo'].removeprefix('projet_perso_'): art for art in self.plan['oeuvres']}
        self.assertLessEqual({*choices['pas_en_vente'], *choices['grand_maximum']}, set(arts), 'photo inconnue dans data/tirages.json')
        for photo, art in arts.items():
            ratio = max(art['w'], art['h']) / min(art['w'], art['h'])
            gap = lambda size: abs(math.log(size['taille'][1] / size['taille'][0] / ratio))
            nearest = min(map(gap, choices['formats']))
            sizes = [i for i, size in enumerate(choices['formats']) if gap(size) < nearest + 0.02 and size['taille'][1] <= choices['grand_maximum'].get(photo, 1e9)]
            self.assertEqual(art['vente'], sizes if choices['en_vente'] and photo not in choices['pas_en_vente'] else [], f'{photo} : {again}')

    def test_projects_page_leads_to_the_gallery(self):
        """La page Projets perso et les albums perso ont le bouton « Visite en 3D » (depuis un album, droit dans sa
        salle) ; la galerie y ramène."""
        for page, target in (('regards/index.html', 'index.html"'), ('albums/la_garde.html', 'index.html#garde"')):
            with self.subTest(page=page):
                self.assertIn(f'class="art-visit-link" href="../regards/galerie/{target}', (ROOT / page).read_text(encoding='utf-8'))
        self.assertIn('href="../index.html"', self.page)
        for room in self.plan['salles'].values():
            if 'lien' in room:
                self.assertTrue((GALLERY / room['lien']).resolve().is_file(), room['lien'])


class GalleryInBrowser(unittest.TestCase):
    """La visite dans Chrome sans fenêtre."""

    @classmethod
    def setUpClass(cls):
        cls._site = support.local_site()
        cls.base = cls._site.__enter__()
        cls._playwright = sync_playwright().start()
        cls.browser = cls._playwright.chromium.launch(executable_path=CHROME, args=['--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist', '--enable-unsafe-swiftshader'])
        cls.plan = json.loads((GALLERY / 'plan.json').read_text(encoding='utf-8'))

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls._playwright.stop()
        cls._site.__exit__(None, None, None)

    def visit(self, address='', phone=False, before=None, size=(1280, 720)):
        """Ouvre la galerie ; donne la page et la liste où s'écrivent les erreurs."""
        context = offline(self.browser.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True) if phone else
                          self.browser.new_context(viewport={'width': size[0], 'height': size[1]}))
        self.addCleanup(context.close)
        page, errors = context.new_page(), []
        watch_errors(page, self.base, errors)
        page.on('console', lambda message: message.type == 'error' and errors.append(message.text))
        if before:
            before(page)
        page.goto(self.base + '/regards/galerie/index.html' + address)
        page.wait_for_function("performance.getEntriesByName('galerie-prete').length > 0", timeout=120000)
        return page, errors

    def settled(self, page, photo=None):
        """Attend d'être arrivé : devant la photo dont on donne le numéro, sinon devant aucune."""
        page.wait_for_function(f"""!__galerie.visite.trajet && !document.getElementById('fondu').classList.contains('plein')
            && __galerie.visite.face === {'null' if photo is None else photo}""", timeout=40000)

    def print_room(self, page):
        """Attend que la vue du tirage ne bouge plus ; vérifie que la bonne photo est au mur et que les cotes collent au
        cadre, et donne ce que l'on voit."""
        expect(page.locator('#achat')).to_be_visible(timeout=20000)
        page.wait_for_function('''() => { const v = __galerie.visite, o = v.orbite; return o && !v.fige && o.a === o.va && Math.abs(o.r - v.distance(o.va, o.vr)) < 1e-6
            && document.getElementById('achat').getAnimations().every(a => a.playState !== 'running'); }''', timeout=20000)
        page.evaluate('new Promise(done => requestAnimationFrame(() => requestAnimationFrame(() => requestAnimationFrame(() => done()))))')
        seen = page.evaluate(PRINT_ROOM)
        self.assertLess(seen['ecart'], 0.6, 'les cotes restent sur le cadre')
        self.assertTrue(seen['bonne'], 'la photo choisie est au mur')
        return seen

    def choose(self, page, group, value):
        """Choisit un format ou un cadre dans le panneau, et attend qu'il soit au mur."""
        page.evaluate('void (window.avant = __galerie.musee.tiree)')
        page.locator(f'#achat-{group} label', has=page.locator(f'input[value="{value}"]')).click()
        page.wait_for_function('__galerie.musee.tiree !== avant', timeout=10000)

    def refreshed(self, page):
        """Actualise la page, et vérifie que l'on est exactement au même endroit, sans repasser par l'accueil."""
        page.wait_for_timeout(400)
        before = page.evaluate(PLACE)
        page.reload()
        page.wait_for_function("performance.getEntriesByName('galerie-prete').length > 0", timeout=60000)
        expect(page.locator('#loading')).to_have_count(0, timeout=10000)
        after = page.evaluate(PLACE)
        for was, now in zip(before.pop('vue'), after.pop('vue')):
            self.assertAlmostEqual(was, now, delta=0.01)
        self.assertEqual(before, after)

    def test_visit_and_photo_in_large(self):
        """La visite s'ouvre sans erreur et toutes les salles se construisent ; une photo en hauteur se voit entière en
        grand, sans le titre dessus ; le clic droit ne propose pas de l'enregistrer ; « retour » la referme."""
        page, errors = self.visit(before=lambda page: page.goto(self.base + '/regards/index.html'))
        page.locator('#entrer').click()
        self.settled(page)
        page.evaluate('__galerie.reste')
        self.assertEqual(set(page.evaluate('Object.keys(__galerie.musee.groupes)')), set(self.plan['salles']))

        artworks = page.evaluate('__galerie.oeuvres()')
        tall = next(i for i, art in enumerate(artworks) if art['cadre'][1] > art['cadre'][0])
        page.evaluate(f'__galerie.art({tall}, true)')
        image = page.locator('#viewer-img')
        expect(page.locator('#viewer')).to_be_visible()
        page.wait_for_function("document.getElementById('viewer-img').complete && document.getElementById('viewer-img').naturalWidth > 0")
        box, footer = image.bounding_box(), page.locator('#viewer footer').bounding_box()
        self.assertGreaterEqual(box['y'], 0)
        self.assertLessEqual(box['y'] + box['height'], footer['y'] + 1, 'photo entière, au-dessus de son titre')
        for target in ('#viewer-img', 'canvas'):
            blocked = page.locator(target).evaluate(
                'el => !el.dispatchEvent(new MouseEvent("contextmenu", {bubbles: true, cancelable: true}))')
            self.assertTrue(blocked, f'clic droit bloqué sur {target}')
        page.go_back()
        expect(page.locator('#viewer')).to_be_hidden()
        self.assertIn('/regards/galerie/index.html', page.url)
        self.assertFalse(errors, errors)

    def test_no_empty_frame(self):
        """Même si aucune photo n'arrive (réseau coupé), chaque cadre montre déjà l'aperçu de la sienne, jamais du blanc."""
        page, _ = self.visit(before=lambda page: page.route('**/images/optimized/**', lambda route: route.abort()), size=(800, 600))
        page.evaluate('__galerie.reste')
        empty = page.evaluate('''() => { const g = window.__galerie, c = document.createElement('canvas'), x = c.getContext('2d', { willReadFrequently: true });
            c.width = c.height = 40;
            return g.musee.oeuvres.filter(o => {
                g.art(o.index); g.visite.dessiner();
                const s = g.visite.canvas, k = Math.min(s.width, s.height) * 0.3;
                x.drawImage(s, (s.width - k) / 2, (s.height - k) / 2, k, k, 0, 0, 40, 40);
                const d = x.getImageData(0, 0, 40, 40).data, l = [];
                for (let i = 0; i < d.length; i += 4) l.push(d[i] + d[i + 1] + d[i + 2]);
                const m = l.reduce((a, b) => a + b) / l.length;
                return Math.sqrt(l.reduce((a, b) => a + (b - m) ** 2, 0) / l.length) < 12;
            }).map(o => o.photo); }''')
        self.assertEqual(max(art['largeur'] for art in page.evaluate('__galerie.oeuvres()')), 0, 'aucune vraie photo')
        self.assertFalse(empty, empty)

    def test_link_to_a_room_and_to_a_photo(self):
        """« index.html#garde » ouvre la visite dans la salle La Garde, « #garde-3 » devant sa troisième photo."""
        page, errors = self.visit('#garde')
        expect(page.locator('#cartel-titre')).to_have_text(self.plan['salles']['garde']['titre'])
        expect(page.locator('#loading')).to_have_count(0, timeout=10000)
        self.assertFalse(errors, errors)
        page, errors = self.visit('#garde-3')
        self.settled(page, page.evaluate('__galerie.visite.parSalle.garde[2]'))
        self.assertFalse(errors, errors)

    def test_every_photo_can_be_reached(self):
        """On peut aller à pied devant chaque photo, depuis le cloître, et le plan mène à toutes les salles."""
        page, errors = self.visit()
        start = page.evaluate('[__galerie.pose.pos.x, __galerie.pose.pos.z]')
        page.locator('#entrer').click()
        page.wait_for_timeout(2500)      # on reste à l'entrée : la galerie n'avance jamais toute seule
        self.assertEqual(page.evaluate('[__galerie.pose.pos.x, __galerie.pose.pos.z]'), start)
        self.settled(page)
        lost = page.evaluate('''() => { const g = window.__galerie, v = g.visite;
            return g.musee.oeuvres.filter(o => { const p = v.devantPhoto(o.index);
                return !isFinite(v.longueurVers(p.x, p.z)) || Math.hypot(o.c.x - p.x, o.c.z - p.z) < 0.8 || v.sol.salleEn(p.x, p.z) !== o.salle; }).map(o => o.photo); }''')
        self.assertFalse(lost, lost)
        page.mouse.move(640, 300)
        page.locator('#rooms').click()
        self.assertEqual(set(page.locator('#carte button').evaluate_all('l => l.map(b => b.dataset.salle)')), {*self.plan['visite'], 'porche', 'salon'})
        page.locator('#carte button', has_text='Messe').click()
        self.settled(page)
        expect(page.locator('#cartel-titre')).to_have_text('Messe')
        expect(page.locator('#plan')).to_be_hidden()
        self.assertTrue(page.url.endswith('#messe'), page.url)
        self.assertFalse(errors, errors)

    def test_titles_can_be_read(self):
        """Sans toucher à rien, la consigne de l'entrée reste lisible, puis le titre et « Acheter » après la marche jusqu'à une
        photo lointaine. L'écran ne se vide qu'ensuite, et le moindre geste ramène tout."""
        page, errors = self.visit()
        page.locator('#entrer').click()
        resting = "document.getElementById('ui').classList.contains('repos')"
        page.wait_for_timeout(7000)
        self.assertFalse(page.evaluate(resting), 'la consigne est encore affichée')
        expect(page.locator('#hint')).to_be_visible()
        page.evaluate('__galerie.ui.aider(); __galerie.ui.allerPhoto(4)')
        self.settled(page, 4)
        page.wait_for_timeout(3000)
        self.assertFalse(page.evaluate(resting), 'on vient d’arriver devant la photo')
        page.wait_for_function(resting, timeout=10000)
        page.mouse.move(600, 300)
        self.assertFalse(page.evaluate(resting))
        self.assertFalse(errors, errors)

    def test_prints_have_white_borders(self):
        """Chaque photo, dans chaque format, est imprimée entière, avec au moins 2 cm de bord sur les quatre côtés. Au mur, sans
        cadre comme dans chacun des cadres, ces bords sont vraiment blancs, et un cadre blanc est plus clair que le mur."""
        page, errors = self.visit()
        wrong = page.evaluate('''() => { const { musee, ui } = window.__galerie, faux = [];
            for (const o of musee.oeuvres) for (const k of o.vente) {
                const [w, h] = ui.achat.dimensions(o, musee.plan.tirages.formats[k]), [W, H] = musee.imprimee(o, [w, h]);
                if (!(Math.min(w - W, h - H) / 2 > 1.999 && W * H > 0.6 * w * h && Math.abs(W / H / (o.w / o.h) - 1) < 1e-6)) faux.push([o.photo, w, h, W, H]);
            }
            return faux; }''')
        self.assertFalse(wrong, wrong)
        page.locator('#entrer').click()
        page.evaluate(f"__galerie.ui.achat.ouvrir({next(i for i, art in enumerate(self.plan['oeuvres']) if art['vente'])})")
        expect(page.locator('#achat')).to_be_visible(timeout=20000)
        colours = """() => { const { musee, visite } = __galerie, t = musee.tiree, image = t.mesh.material.uniforms.demiPhoto.value, [a, b, c] = t.coins;
            const milieu = a.clone().add(c).multiplyScalar(0.5), droite = b.clone().sub(a).normalize(), haut = b.clone().sub(c).normalize(), X = a.distanceTo(b) / 2, Y = b.distanceTo(c) / 2;
            visite.dessiner();
            const s = visite.canvas, copie = document.createElement('canvas'), x = copie.getContext('2d');
            copie.width = s.width; copie.height = s.height; x.drawImage(s, 0, 0);
            const lire = (u, v) => { const p = milieu.clone().addScaledVector(droite, u).addScaledVector(haut, v).project(visite.camera);
                return [...x.getImageData(Math.round((p.x + 1) / 2 * s.width), Math.round((1 - p.y) / 2 * s.height), 1, 1).data].slice(0, 3); };
            return { bords: [[-1, 0], [1, 0], [0, -1], [0, 1]].map(([i, j]) => lire(i * (image.x + X) / 2, j * (image.y + Y) / 2)), cadre: lire(-X - 0.009, 0), mur: lire(-X - 0.25, 0) }; }"""
        for finish in self.plan['tirages']['finitions']:
            with self.subTest(finish=finish['nom']):
                if not page.locator(f"#achat-finitions input[value='{finish['id']}']").is_checked():
                    self.choose(page, 'finitions', finish['id'])
                seen = page.evaluate(colours)
                for border in seen['bords']:
                    self.assertGreater(min(border), 220, seen)
                if finish['id'] == 'blanc':
                    self.assertGreater(min(seen['cadre']), max(seen['mur']) + 15, seen)
        self.assertFalse(errors, errors)

    def test_sizes_stay_on_screen(self):
        """Au mur du salon, le cadre et ses deux cotes se voient en entier dans chaque format, au téléphone comme à
        l'ordinateur : ni coupés par le bord de l'écran, ni cachés par le panneau ou par un bouton."""
        arts = self.plan['oeuvres']
        ratios = {'hauteur': lambda r: r < 0.7, 'largeur': lambda r: r > 1.4, 'carré': lambda r: abs(r - 1) < 0.02, 'presque carré': lambda r: 0.72 < r < 0.85}
        photos = {name: next(i for i, art in enumerate(arts) if art['vente'] and test(art['w'] / art['h'])) for name, test in ratios.items()}
        for phone in (True, False):
            page, errors = self.visit(f"#tirage-{arts[photos['hauteur']]['id']}", phone=phone)
            self.print_room(page)
            self.choose(page, 'finitions', 'noir')
            for name, index in photos.items():
                page.evaluate(f'__galerie.ui.achat.essayer({index})')
                expect(page.locator('#achat-formats label')).to_have_count(len(arts[index]['vente']))
                for label in page.locator('#achat-formats label').all():
                    wide, high = re.findall(r'\d+', label.inner_text())
                    label.click()
                    page.wait_for_function(f"document.querySelector('#cotes .large').textContent === '{wide} cm' && document.querySelector('#cotes .haut').textContent === '{high} cm'", timeout=10000)
                    seen = self.print_room(page)
                    self.assertFalse(seen['faux'], f"{'téléphone' if phone else 'ordinateur'}, photo en {name}, {wide} × {high}")
                    self.assertEqual((seen['angle'], seen['distance']), (0, 5.9), 'changer de format ne fait pas bouger la vue')
            self.assertFalse(errors, errors)

    def test_print_room_fits_every_screen(self):
        """Du petit téléphone au grand écran, tenu debout ou couché : le plus grand tirage se voit en entier, de loin comme de
        près, avec ses cotes, et « Demander ce tirage » est toujours à l'écran."""
        arts = self.plan['oeuvres']
        photos = [next(i for i, art in enumerate(arts) if art['vente'] and test(art['w'] / art['h'])) for test in (lambda r: r < 0.7, lambda r: r > 1.4)]
        # toucher le tirage, sans attendre la fin du mouvement
        jump = 'void (__galerie.ui.achat.approcher(), __galerie.visite.orbite.vif = 1e9, document.getAnimations().forEach(a => a.finish()))'
        for phone, sizes in ((True, ((320, 568), (360, 640), (412, 915), (667, 375), (844, 390))), (False, ((1000, 600), (1366, 650), (2200, 1200), (820, 1180), (900, 1000), (1180, 820)))):
            page, errors = self.visit(f"#tirage-{arts[photos[0]]['id']}", phone=phone)
            self.print_room(page)
            self.choose(page, 'finitions', 'noir')
            for index in photos:
                page.evaluate(f'__galerie.ui.achat.essayer({index})')
                largest = str(arts[index]['vente'][-1])
                if not page.locator(f'#achat-formats input[value="{largest}"]').is_checked():
                    self.choose(page, 'formats', largest)
                for width, height in sizes:
                    with self.subTest(photo=arts[index]['id'], screen=f'{width} × {height}'):
                        page.set_viewport_size({'width': width, 'height': height})
                        page.wait_for_timeout(120)
                        self.assertFalse(self.print_room(page)['faux'], 'de loin')
                        page.evaluate(jump)
                        self.assertFalse(self.print_room(page)['faux'], 'de près')
                        page.evaluate(jump)
                        self.assertGreater(self.print_room(page)['distance'], 5.8)
            self.assertFalse(errors, errors)

    def test_walking_around_a_print(self):
        """Panneau ouvert, on se déplace autour du tirage pour le voir sous différents angles : en glissant, à la molette, au
        clavier, d'un clic au sol ou sur le tirage. Les cotes restent collées au cadre, et les choix marchent toujours."""
        index, art = next((i, art) for i, art in enumerate(self.plan['oeuvres']) if len(art['vente']) > 2)
        page, errors = self.visit(f"#tirage-{art['id']}")
        seen = self.print_room(page)
        self.assertEqual((seen['angle'], seen['distance']), (0, 5.9))
        self.choose(page, 'finitions', 'noir')
        back = page.locator('#achat-face')
        expect(back).to_be_hidden()

        def drag(start, end):
            page.mouse.move(start, 300)
            page.mouse.down()
            page.mouse.move(end, 310, steps=8)
            self.assertLess(page.evaluate(PRINT_ROOM)['ecart'], 0.6, 'les cotes suivent pendant le geste')
            page.mouse.up()
            return self.print_room(page)
        self.assertLess(drag(200, 480)['angle'], -15)
        expect(back).to_have_text('Revoir de face')
        for _ in range(4):
            seen = drag(700, 100)
        self.assertTrue(55 < seen['angle'] <= 60.5, 'on s’arrête sur le côté, sans passer derrière le mur')
        self.assertTrue(page.evaluate('__galerie.visite.sol.salleEn(__galerie.pose.pos.x, __galerie.pose.pos.z)') == 'salon')
        back.click()
        seen = self.print_room(page)
        self.assertEqual((round(seen['angle'], 1), round(seen['distance'], 1)), (0, 5.9))
        expect(back).to_be_hidden()
        page.mouse.move(300, 400)
        for _ in range(4):
            page.mouse.wheel(0, -120)
        self.assertLess(self.print_room(page)['distance'], 4.8, 'la molette approche')
        back.click()
        # un clic sur le tirage : on le voit de près ; un autre : on recule
        page.mouse.click(*self.print_room(page)['centre'])
        self.assertLess(self.print_room(page)['distance'], 3.2)
        page.mouse.click(*self.print_room(page)['centre'])
        self.assertGreater(self.print_room(page)['distance'], 5.8)
        ground = page.evaluate("""() => { const { visite, ui } = __galerie, l = ui.achat.zone.l; for (let y = innerHeight - 12; y > innerHeight / 2; y -= 12) for (let x = 20; x < l * 0.4; x += 20) if (visite.viser(x, y)?.genre === 'sol') return [x, y]; }""")
        page.mouse.click(*ground)
        seen = self.print_room(page)
        self.assertLess(seen['angle'], -3, 'un clic au sol y mène')
        page.keyboard.down('ArrowRight')
        page.wait_for_timeout(700)
        page.keyboard.up('ArrowRight')
        turned = self.print_room(page)
        self.assertGreater(turned['angle'], seen['angle'] + 10, 'les flèches tournent')
        # une autre taille, un autre cadre : on garde le même point de vue
        self.choose(page, 'finitions', 'chene')
        self.choose(page, 'formats', str(art['vente'][-1]))
        seen = self.print_room(page)
        self.assertAlmostEqual(seen['angle'], turned['angle'], delta=0.5)
        self.assertIn('chêne', seen['choix'])
        page.keyboard.press('ArrowLeft')
        self.assertLess(self.print_room(page)['taille'], seen['taille'], 'dans le panneau, les flèches changent la taille')
        self.assertAlmostEqual(self.print_room(page)['angle'], turned['angle'], delta=0.5)
        # la bande des photos : elle défile à la molette, et la dernière photo touchée est au mur
        strip = page.locator('#achat-photos')
        before, box = strip.evaluate('e => e.scrollLeft'), strip.bounding_box()
        page.mouse.move(box['x'] + 200, box['y'] + 30)
        page.mouse.wheel(0, 400)
        page.wait_for_function(f"document.getElementById('achat-photos').scrollLeft !== {before}")
        for button in strip.locator('button').all()[-4:]:
            button.evaluate('e => e.click()')
        self.print_room(page)
        # Échap ferme la fenêtre, comme la croix ; encore une fois : retour à la photo
        page.keyboard.press('Escape')
        expect(page.locator('#achat')).to_be_hidden()
        self.assertEqual(page.evaluate('__galerie.visite.salle'), 'salon')
        page.keyboard.press('Escape')
        self.settled(page, page.evaluate('__galerie.ui.achat.index'))
        self.assertFalse(errors, errors)

    def test_closing_the_choices_to_walk_in_the_room(self):
        self.walk_in_the_room(phone=False)

    def test_closing_the_choices_on_a_phone(self):
        self.walk_in_the_room(phone=True)

    def walk_in_the_room(self, phone):
        """La croix ferme la fenêtre des choix : la vue s'élargit sans à-coup et l'on marche librement dans la pièce, le même
        tirage au mur. Les choix se rouvrent comme on les avait laissés ; page actualisée et bouton « retour » suivent."""
        index, other = [i for i, art in enumerate(self.plan['oeuvres']) if len(art['vente']) > 2 and art['salle'] == 'garde'][:2]
        film = """void (window.film = [], (function image(t) { const { musee, visite } = __galerie, p = musee.tiree.c.clone().project(visite.camera);
            film.push([t ?? performance.now(), (p.x + 1) / 2 * innerWidth, (1 - p.y) / 2 * innerHeight]); if (film.length < 200) requestAnimationFrame(image); })())"""
        where = '() => { const { visite: v, pose: p } = __galerie; return [p.pos.x, p.pos.z, p.cap, v.sol.libre(p.pos.x, p.pos.z), v.salle]; }'
        page, errors = self.visit('#garde', phone=phone)
        press = lambda name: page.locator(name).tap() if phone else page.locator(name).click()
        touch = lambda point: page.touchscreen.tap(*point) if phone else page.mouse.click(*point)
        still = lambda: page.wait_for_function('!__galerie.visite.trajet && !__galerie.visite.recentrage && !__galerie.visite.enMarche', timeout=20000)

        def close(smooth=False):
            if smooth:
                page.evaluate(film)
            press('#achat-croix')
            expect(page.locator('#achat')).to_be_hidden()
            expect(page.locator('#acheter')).to_have_text('Rouvrir les choix')
            still()
            x, z, _, free, room = page.evaluate(where)
            self.assertTrue(free and room == 'salon', (x, z, room))

        def shown():
            return self.print_room(page)['choix'], page.evaluate(wall)
        wall = '[__galerie.musee.tiree.photo, ...__galerie.musee.tiree.papier]'
        page.evaluate(f'__galerie.ui.allerPhoto({index})')
        self.settled(page, index)
        press('#acheter')
        self.print_room(page)
        page.evaluate(f'__galerie.ui.achat.essayer({other})')      # une autre photo, prise dans la bande
        self.choose(page, 'finitions', 'chene')
        self.choose(page, 'formats', str(self.plan['oeuvres'][other]['vente'][-1]))
        chosen, address, steps = shown(), page.url, page.evaluate('history.length')
        close(smooth=True)
        frames = page.evaluate('film')
        jump = max(math.dist(a[1:], b[1:]) / max(16, b[0] - a[0]) * 16 for a, b in zip(frames, frames[1:]))
        self.assertLess(jump, 15, 'l’image glisse, sans saut')
        self.assertGreater(math.dist(frames[0][1:], frames[-1][1:]), 60, 'elle s’est élargie')
        self.assertEqual(page.evaluate(wall), chosen[1], 'le même tirage au mur')
        self.assertEqual((page.url, page.evaluate('history.length')), (address, steps))
        expect(page.locator('#cartel-texte')).to_contain_text(re.compile('chêne', re.I))
        # marcher et regarder partout : clavier, souris ou doigt
        if not phone:
            before = page.evaluate(where)
            page.keyboard.down('ArrowUp')
            page.wait_for_timeout(500)
            page.keyboard.up('ArrowUp')
            still()
            self.assertGreater(page.evaluate(where)[0], before[0] + 0.3, 'les flèches font avancer')
            page.mouse.move(700, 300)
            page.mouse.down()
            page.mouse.move(400, 300, steps=8)
            page.mouse.up()
            still()
            self.assertGreater(abs(page.evaluate(where)[2] - before[2]), 0.2, 'glisser fait tourner la tête')
        facing = 'void __galerie.visite.poser(4.35, 13.9, -Math.PI / 2)'
        page.evaluate(facing)
        page.wait_for_timeout(100)
        touch(page.evaluate("""() => { for (let y = innerHeight * 0.8; y > innerHeight / 2; y -= 8) for (const x of [0.3, 0.7, 0.15, 0.85]) if (__galerie.visite.viser(x * innerWidth, y)?.genre === 'sol' && document.elementFromPoint(x * innerWidth, y).id === 'scene') return [x * innerWidth, y]; }"""))
        page.wait_for_timeout(100)
        still()
        self.assertGreater(math.dist((4.35, 13.9), page.evaluate(where)[:2]), 0.3, 'toucher le sol y mène')
        # toucher le tirage : on va le voir de près, bien en face ; une deuxième fois : on recule
        centre = '() => { const { musee, visite } = __galerie, p = musee.tiree.c.clone().project(visite.camera); return [(p.x + 1) / 2 * innerWidth, (1 - p.y) / 2 * innerHeight]; }'
        page.evaluate(facing)
        page.wait_for_timeout(100)
        for near in (True, False):
            touch(page.evaluate(centre))
            page.wait_for_timeout(100)
            still()
            x, z, _, free, _ = page.evaluate(where)
            self.assertEqual((x > 5.5, free), (near, True))
            self.assertAlmostEqual(z, 13.9, delta=0.02)
            self.assertAlmostEqual(page.evaluate(centre)[0], page.viewport_size['width'] / 2, delta=3)
        expect(page.locator('#achat')).to_be_hidden()
        press('#acheter')
        self.assertEqual(shown(), chosen, 'la photo et les choix n’ont pas bougé')
        close()
        # page actualisée au milieu de la pièce : même place, même tirage, fenêtre toujours fermée
        page.evaluate('void __galerie.visite.poser(5.1, 12.4, -1.2, 0.05)')
        self.refreshed(page)
        expect(page.locator('#achat')).to_be_hidden()
        press('#acheter')
        self.assertEqual(shown(), chosen)
        # tout contre le tirage, on était au-dessus du canapé : on se retrouve debout dans la pièce
        page.evaluate('void __galerie.visite.cibler(0.3, 1, 1e9)')
        self.print_room(page)
        close()
        page.go_back()
        self.settled(page, index)
        page.go_forward()
        self.assertEqual(shown(), chosen)
        close()
        press('#retour')
        self.settled(page, other)
        self.assertFalse(errors, errors)

    def test_leaving_the_print_room_on_foot(self):
        """Fenêtre fermée, on sort par la porte et l'on revient : « Choisir un tirage » rouvre celui qui est resté au mur, même si
        la dernière photo regardée dans les salles en est une autre."""
        index, other = [i for i, art in enumerate(self.plan['oeuvres']) if len(art['vente']) > 2 and art['salle'] == 'garde'][:2]
        page, errors = self.visit('#garde')
        page.evaluate(f'__galerie.ui.allerPhoto({index})')
        self.settled(page, index)
        page.locator('#acheter').click()
        self.print_room(page)
        page.evaluate(f'__galerie.ui.achat.essayer({other})')
        self.choose(page, 'finitions', 'noir')
        chosen = self.print_room(page)['choix']
        page.locator('#achat-croix').click()
        page.evaluate('void __galerie.visite.poser(4.6, 13.9, Math.PI / 2)')
        for key, room in (('ArrowUp', 'porche'), ('ArrowDown', 'salon')):
            page.keyboard.down(key)
            page.wait_for_function(f"__galerie.visite.salle === '{room}'", timeout=20000)
            page.wait_for_timeout(300)
            page.keyboard.up(key)
            page.wait_for_function('!__galerie.visite.enMarche', timeout=20000)
            self.assertIsNone(page.evaluate('__galerie.ui.etat.vue ?? null'), 'sorti à pied : on visite')
        page.locator('#acheter').click()
        self.assertEqual(self.print_room(page)['choix'], chosen)
        self.assertEqual(page.evaluate('[__galerie.ui.achat.index, __galerie.musee.tiree.photo]'), [other, self.plan['oeuvres'][other]['photo']])
        self.assertFalse(errors, errors)

    def test_cross_is_always_within_reach(self):
        """Quelle que soit la photo, du petit téléphone au grand écran, la croix se touche et ne gêne ni le titre ni un choix."""
        for phone, sizes in ((True, ((320, 568), (360, 640), (390, 844), (667, 375), (844, 390))), (False, ((544, 780), (1024, 600), (1366, 650), (1920, 1080)))):
            page, errors = self.visit(f"#tirage-{next(art['id'] for art in self.plan['oeuvres'] if art['vente'])}", phone=phone)
            self.print_room(page)
            for width, height in sizes:
                with self.subTest(screen=f'{width} × {height}'):
                    page.set_viewport_size({'width': width, 'height': height})
                    page.wait_for_timeout(200)
                    self.assertFalse(page.evaluate(CROSS))
            self.assertFalse(errors, errors)

    def test_print_room_on_a_phone(self):
        """Au doigt : glisser tourne autour du tirage, écarter deux doigts approche ; toucher le tirage le montre de près et
        replie le panneau, le chevron le rouvre ; on peut tourner le téléphone."""
        art = next(art for art in self.plan['oeuvres'] if len(art['vente']) > 2 and art['h'] > art['w'])
        page, errors = self.visit(f"#tirage-{art['id']}", phone=True)
        touch = page.context.new_cdp_session(page)

        def fingers(*steps):
            for k, points in enumerate(steps):
                touch.send('Input.dispatchTouchEvent', {'type': 'touchMove' if k else 'touchStart', 'touchPoints': [{'x': x, 'y': y, 'id': i} for i, (x, y) in enumerate(points)]})
                page.wait_for_timeout(16)
            touch.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
            return self.print_room(page)
        height = lambda: page.locator('#achat').evaluate('e => e.offsetHeight')
        opened = self.print_room(page)
        self.assertFalse(opened['faux'], opened['faux'])
        full = height()
        self.assertGreater(fingers(*[[(300 - 20 * k, 150)] for k in range(9)])['angle'], 15)
        page.locator('#achat-face').tap()
        self.assertAlmostEqual(self.print_room(page)['angle'], 0, delta=0.1)
        near = fingers(*[[(175 - 9 * k, 120), (215 + 9 * k, 120)] for k in range(9)])['distance']
        self.assertLess(near, 4, 'écarter deux doigts approche')
        self.assertGreater(fingers(*[[(95 + 9 * k, 120), (295 - 9 * k, 120)] for k in range(9)])['distance'], near + 1)
        page.locator('#achat-face').tap()
        page.touchscreen.tap(*self.print_room(page)['centre'])
        seen = self.print_room(page)
        self.assertLess(seen['distance'], 3)
        self.assertLess(height(), full / 2, 'le panneau s’est replié')
        self.assertFalse(seen['faux'], seen['faux'])
        page.locator('#achat-plier').tap()
        self.assertGreater(self.print_room(page)['distance'], 4)
        self.assertGreater(height(), full - 5)
        for width, tall in ((844, 390), (390, 844)):
            page.set_viewport_size({'width': width, 'height': tall})
            page.wait_for_timeout(150)
            seen = self.print_room(page)
            self.assertFalse(seen['faux'], seen['faux'])
        self.assertFalse(errors, errors)

    def test_print_appears_without_waiting(self):
        """Même si les photos n'arrivent pas (réseau coupé), celle que l'on choisit est tout de suite au mur, par son aperçu :
        jamais un tirage vide, ni la photo d'avant."""
        arts = [art for art in self.plan['oeuvres'] if art['vente']]
        page, _ = self.visit(f"#tirage-{arts[0]['id']}", before=lambda page: page.route('**/images/optimized/**', lambda route: route.abort()))
        look = """() => { const { musee, visite } = __galerie, c = document.createElement('canvas'), x = c.getContext('2d'), [a, , b] = musee.tiree.coins, s = visite.canvas;
            const p = a.clone().add(b).multiplyScalar(0.5).project(visite.camera), k = s.height * 0.05;
            c.width = c.height = 24; visite.dessiner(); x.drawImage(s, (p.x + 1) / 2 * s.width - k, (1 - p.y) / 2 * s.height - k, 2 * k, 2 * k, 0, 0, 24, 24);
            return [...x.getImageData(0, 0, 24, 24).data].filter((_, i) => i % 4 < 3); }"""
        spread = lambda values: (sum((v - sum(values) / len(values)) ** 2 for v in values) / len(values)) ** 0.5
        previous = None
        for art in arts[::max(1, len(arts) // 6)]:
            page.evaluate(f"__galerie.ui.achat.essayer({self.plan['oeuvres'].index(art)})")
            self.print_room(page)
            image = page.evaluate(look)
            self.assertGreater(spread(image), 15, art['photo'])
            if previous:
                self.assertGreater(sum(abs(p - q) for p, q in zip(image, previous)) / len(image), 25, art['photo'])
            previous = image

    def test_buying_while_still_walking(self):
        """« Acheter » cliqué sans s'être arrêté : l'adresse est celle du tirage, on arrive bien de face ; « retour » ramène à la
        photo, et « suivant » au tirage."""
        photo = next(i for i, art in enumerate(self.plan['oeuvres']) if art['vente'] and art['salle'] == 'garde')
        page, errors = self.visit('#garde')
        page.wait_for_function("!document.getElementById('loading')", timeout=10000)
        page.evaluate(f'__galerie.ui.allerPhoto({photo})')
        self.settled(page, photo)
        page.mouse.move(500, 300)
        page.mouse.wheel(0, -900)
        page.mouse.move(505, 300)
        page.locator('#acheter').click()
        seen = self.print_room(page)
        self.assertEqual((seen['angle'], seen['distance']), (0, 5.9))
        self.assertTrue(page.url.endswith(f"#tirage-{self.plan['oeuvres'][photo]['id']}"), page.url)
        page.go_back()
        self.settled(page, photo)
        expect(page.locator('#achat')).to_be_hidden()
        page.go_forward()
        self.print_room(page)
        self.assertFalse(errors, errors)

    def test_refresh_keeps_the_place(self):
        """Actualiser la page laisse exactement où l'on était : à pied dans le cloître ou dans une salle, devant une photo, de
        nuit, la photo en grand, devant un tirage avec sa taille, son cadre et son angle, et jusqu'à la demande commencée."""
        page, errors = self.visit(before=lambda page: page.goto(self.base + '/regards/index.html'))
        page.locator('#entrer').click()
        self.settled(page)
        page.evaluate('void __galerie.visite.marcher(4, 9.2, { cap: 0.6 })')
        self.settled(page)
        self.refreshed(page)
        page.evaluate("__galerie.ui.allerSalle('messe')")
        self.settled(page)
        page.locator('canvas').focus()
        page.keyboard.down('ArrowUp')
        page.wait_for_timeout(500)
        page.keyboard.up('ArrowUp')
        page.wait_for_function('__galerie.vel.length() === 0', timeout=20000)
        self.refreshed(page)
        # ailleurs sur le site, puis de retour par le bouton « Visite en 3D » : on reprend aussi où l'on en était
        here = page.evaluate(PLACE)['vue']
        page.evaluate("location.href = '../index.html'")
        page.locator('.art-visit-link').first.click()
        page.wait_for_function("performance.getEntriesByName('galerie-prete').length > 0", timeout=60000)
        self.assertEqual(page.evaluate(PLACE)['vue'], here)
        index, art = next((i, art) for i, art in enumerate(self.plan['oeuvres']) if len(art['vente']) > 1 and art['salle'] == 'garde')
        page.evaluate(f'__galerie.ui.allerPhoto({index})')
        self.settled(page, index)
        page.evaluate('void __galerie.ui.heure(1)')
        self.refreshed(page)
        self.assertEqual(page.evaluate('__galerie.visite.heure'), 1, 'toujours de nuit')
        page.mouse.move(640, 300)
        page.locator('#voir').click()
        self.refreshed(page)
        expect(page.locator('#viewer')).to_be_visible()
        page.go_back()
        expect(page.locator('#viewer')).to_be_hidden()
        page.evaluate(f'__galerie.ui.achat.ouvrir({index})')
        self.print_room(page)
        self.choose(page, 'finitions', 'chene')
        self.choose(page, 'formats', next(value for value in page.locator('#achat-formats input').evaluate_all('l => l.filter(e => !e.checked).map(e => e.value)')))
        page.evaluate('void __galerie.visite.cibler(-0.5, 3.4)')
        self.print_room(page)
        self.refreshed(page)
        self.print_room(page)
        page.locator('#achat-suite').click()
        self.refreshed(page)
        expect(page.locator('#achat-coordonnees')).to_be_visible()
        page.locator('#achat-fermer').click()
        self.settled(page, index)
        self.assertFalse(errors, errors)

    def test_refresh_on_a_phone(self):
        """Sur un téléphone, devant un tirage vu de près, panneau replié : actualiser ne change rien. Et rien d'autre
        n'apparaît avant le tirage, pas même un instant."""
        page, errors = self.visit(f"#tirage-{next(art['id'] for art in self.plan['oeuvres'] if art['vente'])}", phone=True, before=lambda page: page.add_init_script("""
            window.vus = []; (function voir() { const l = document.getElementById('loading'), g = window.__galerie; if (g && (!l || +getComputedStyle(l).opacity < 0.97)) vus.push(g.pose.pos.toArray().map(v => v.toFixed(2)).join()); requestAnimationFrame(voir); })();"""))
        page.touchscreen.tap(*self.print_room(page)['centre'])
        self.assertLess(self.print_room(page)['distance'], 3)
        self.refreshed(page)
        self.assertEqual(page.evaluate('new Set(vus).size'), 1)
        self.assertFalse(errors, errors)

    def test_image_gets_sharp_again(self):
        """Un ralentissement passager allège l'image ; dès que l'on s'arrête, elle redevient nette."""
        page, errors = self.visit('#garde')
        page.wait_for_function("!document.getElementById('loading')", timeout=10000)
        page.wait_for_function('__galerie.visite.finesse === 1', timeout=20000)
        slowed = page.evaluate("""() => { const v = __galerie.visite; Object.assign(v, { net: false, immobile: 0, enMarche: true, durees: [], suite: 20 });
            for (let i = 0; i < 160; i++) v.mesurer(0.07); v.dimensionner(); return v.finesse; }""")
        self.assertLess(slowed, 0.8)
        page.wait_for_function('__galerie.visite.finesse === 1', timeout=20000)
        self.assertFalse(errors, errors)

    def test_a_lost_file_is_said(self):
        """Un fichier de la galerie se perd en route : la page se recharge une fois, toute seule, et s'ouvre. S'il manque
        toujours, elle le dit et propose les séries, au lieu de rester sur l'image d'accueil."""
        for times in (1, 99):
            context = offline(self.browser.new_context(viewport={'width': 1280, 'height': 720}))
            self.addCleanup(context.close)
            page, loads = context.new_page(), []
            page.on('request', lambda request: loads.append(request.url) if request.resource_type == 'document' else None)
            page.route('**/achat.js*', lambda route: route.abort() if len(loads) <= times else route.continue_())
            page.goto(self.base + '/regards/galerie/index.html#garde')
            if times == 1:
                page.wait_for_function("performance.getEntriesByName('galerie-prete').length > 0", timeout=60000)
            else:
                expect(page.locator('#loading-text')).to_contain_text('n’a pas pu se charger', timeout=20000)
                expect(page.locator('#secours a').first).to_be_visible()
            page.wait_for_timeout(500)
            self.assertEqual(len(loads), 2, 'un seul nouvel essai')

    def test_back_goes_one_step(self):
        """Le bouton « retour » du navigateur recule d'un pas : la photo, la salle, le cloître, puis la page d'avant."""
        page, errors = self.visit(before=lambda page: page.goto(self.base + '/regards/index.html'))
        page.locator('#entrer').click()
        self.settled(page)
        page.evaluate("__galerie.ui.allerSalle('toulouse')")
        self.settled(page)
        photo = page.evaluate('__galerie.visite.parSalle.toulouse[1]')
        page.evaluate(f'__galerie.ui.allerPhoto({photo})')
        self.settled(page, photo)
        self.assertTrue(page.url.endswith('#toulouse-2'), page.url)
        page.go_back()
        self.settled(page)
        self.assertTrue(page.url.endswith('#toulouse'), page.url)
        page.go_back()
        self.settled(page)
        self.assertEqual(page.evaluate('__galerie.visite.salle'), 'hall')
        self.assertFalse(errors, errors)
        page.go_back()
        page.wait_for_url('**/regards/index.html')

    def test_phone_gestures(self):
        """Sur un téléphone : balayer change de photo, toucher la photo l'agrandit, toucher à côté recule pour voir la
        salle."""
        page, errors = self.visit(phone=True)
        touch = page.context.new_cdp_session(page)

        def swipe(start, end):
            touch.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': start, 'y': 340}]})
            for step in range(1, 5):
                touch.send('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': [{'x': start + (end - start) * step / 4, 'y': 340}]})
            touch.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
        page.locator('#entrer').tap()
        self.settled(page)
        page.evaluate("__galerie.ui.allerSalle('garde')")
        self.settled(page)
        photos = page.evaluate('__galerie.visite.parSalle.garde')
        page.locator('#voir').tap()
        self.settled(page, photos[0])
        swipe(300, 100)
        self.settled(page, photos[1])
        swipe(100, 300)
        self.settled(page, photos[0])
        page.touchscreen.tap(195, 330)
        expect(page.locator('#viewer')).to_be_visible()
        page.locator('#viewer-close').tap()
        expect(page.locator('#viewer')).to_be_hidden()
        page.touchscreen.tap(195, 75)
        self.settled(page)
        self.assertFalse(errors, errors)

    def test_walk_like_a_game(self):
        """La touche Z (W en QWERTY) fait marcher, on s'arrête en douceur en la lâchant, on contourne le banc sans le
        traverser ; seules les photos de la salle où l'on est passent en grand."""
        page, errors = self.visit('#garde')
        page.wait_for_function("!document.getElementById('loading')", timeout=10000)
        bench = next(o for o in self.plan['obstacles'] if o[0] > 14 and o[1] < 22 and o[3] < -6)
        page.evaluate(f'''() => {{ const v = __galerie.visite, m = window.marche = {{ dedans: 0, x0: {bench[0] - 1.6} }};
            v.poser(m.x0, {(bench[2] + bench[3]) / 2}, -Math.PI / 2);
            (function suivre() {{ const p = v.pose.pos; if (p.x > {bench[0]} && p.x < {bench[1]} && p.z > {bench[2]} && p.z < {bench[3]}) m.dedans++; requestAnimationFrame(suivre); }})(); }}''')
        page.locator('canvas').focus()
        page.keyboard.down('KeyW')
        page.wait_for_function('__galerie.pose.pos.x > marche.x0 + 1.2', timeout=20000)
        page.wait_for_timeout(1500)
        page.keyboard.up('KeyW')
        page.wait_for_function('__galerie.vel.length() === 0', timeout=20000)
        self.assertEqual(page.evaluate('marche.dedans'), 0, 'jamais dans le banc')
        page.wait_for_function("__galerie.oeuvres().filter(o => o.salle === 'garde').every(o => o.largeur >= 960)", timeout=30000)
        widths = [art['largeur'] for art in page.evaluate('__galerie.oeuvres()') if art['salle'] == 'messe']
        self.assertLessEqual(max(widths), 480, 'photos des autres salles encore légères')
        self.assertFalse(errors, errors)

    def test_buying_a_print(self):
        """Une photo en vente s'essaie au mur du salon, et la demande part avec la photo, la taille et le cadre choisis ;
        une photo retirée de la vente n'a pas de bouton d'achat."""
        page, errors = self.visit('#garde')
        page.wait_for_function("!document.getElementById('loading')", timeout=10000)
        sent = []
        page.context.route(self.plan['tirages']['envoi'], lambda route: (sent.append(route.request.post_data or ''), route.fulfill(status=200, content_type='application/json', body='{"ok":true}')))
        hidden = next((i for i, art in enumerate(self.plan['oeuvres']) if not art['vente'] and art['salle'] == 'garde'), None)
        if hidden is not None:
            page.evaluate(f'__galerie.ui.allerPhoto({hidden})')
            self.settled(page, hidden)
            expect(page.locator('#acheter')).to_be_hidden()
        index, art = next((i, art) for i, art in enumerate(self.plan['oeuvres']) if len(art['vente']) > 1 and art['salle'] == 'garde')
        page.evaluate(f'__galerie.ui.allerPhoto({index})')
        self.settled(page, index)
        page.mouse.move(640, 300)
        page.locator('#acheter').click()
        expect(page.locator('#achat')).to_be_visible(timeout=20000)
        sizes = page.locator('#achat-formats label')
        expect(sizes).to_have_count(len(art['vente']))
        size = sizes.nth(1).inner_text()
        sizes.nth(1).click()
        # à sa vraie taille sur le mur, et les cotes le disent
        wide, high = map(int, re.findall(r'\d+', size))
        page.wait_for_function(f"document.querySelector('#cotes .large').textContent === '{wide} cm' && document.querySelector('#cotes .haut').textContent === '{high} cm'", timeout=10000)
        measure = '(() => { const [a, b, c] = __galerie.musee.tiree.coins; return [a.distanceTo(b) * 100, b.distanceTo(c) * 100]; })()'
        measured = page.evaluate(measure)
        self.assertAlmostEqual(measured[0], wide, delta=0.1)
        self.assertAlmostEqual(measured[1], high, delta=0.1)
        page.locator('#achat-finitions label', has_text='Noir').click()
        # encadré : le même tirage, à la même taille
        page.wait_for_function('__galerie.musee.tiree.mesh.material.uniforms.nu.value === 0', timeout=10000)
        self.assertEqual([round(value, 3) for value in page.evaluate(measure)], [round(value, 3) for value in measured])
        page.locator('#achat-suite').click()
        page.locator('#achat-envoyer').click()
        expect(page.locator('#achat-nom-manque')).to_contain_text('nom')
        self.assertFalse(sent, 'rien ne part sans nom ni email')
        page.locator('#achat-nom').fill('Essai')
        page.locator('#achat-email').fill('essai@example.com')
        page.locator('#achat-envoyer').click()
        expect(page.locator('#achat-merci')).to_be_visible()
        for piece in (art['photo'], f'{size} avec bords blancs', 'cadre noir', 'essai@example.com'):
            self.assertIn(piece, sent[0])
        page.locator('#achat-continuer').click()
        self.settled(page, index)
        expect(page.locator('#achat')).to_be_hidden()
        self.assertFalse(errors, errors)


if __name__ == '__main__':
    unittest.main()
