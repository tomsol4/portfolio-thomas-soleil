"""Galerie 3D des projets personnels (regards/galerie/) : tout ce qu'elle charge est publié avec le site,
et la visite fonctionne dans Chrome (photo en grand, bouton « retour », gestes, achat d'un tirage).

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
        page.wait_for_timeout(2500)      # on reste à l'entrée : seule la visite guidée avance toute seule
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
        measured = page.evaluate('(() => { const [a, b, c] = __galerie.musee.tiree.coins; return [a.distanceTo(b) * 100, b.distanceTo(c) * 100]; })()')
        self.assertAlmostEqual(measured[0], wide, delta=0.1)
        self.assertAlmostEqual(measured[1], high, delta=0.1)
        page.locator('#achat-finitions label', has_text='Cadre noir').click()
        page.locator('#achat-suite').click()
        page.locator('#achat-envoyer').click()
        expect(page.locator('#achat-nom-manque')).to_contain_text('nom')
        self.assertFalse(sent, 'rien ne part sans nom ni email')
        page.locator('#achat-nom').fill('Essai')
        page.locator('#achat-email').fill('essai@example.com')
        page.locator('#achat-envoyer').click()
        expect(page.locator('#achat-merci')).to_be_visible()
        for piece in (art['photo'], size, 'cadre noir', 'essai@example.com'):
            self.assertIn(piece, sent[0])
        page.locator('#achat-continuer').click()
        self.settled(page, index)
        expect(page.locator('#achat')).to_be_hidden()
        self.assertFalse(errors, errors)


if __name__ == '__main__':
    unittest.main()
