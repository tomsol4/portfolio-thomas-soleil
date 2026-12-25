"""Galerie 3D des projets personnels (regards/galerie/) : tout ce qu'elle charge est publié avec le site,
et la visite fonctionne dans Chrome (vue en grand, bouton « retour », clic droit).

La galerie elle-même est fabriquée par scripts/galerie.py (dans Blender)."""
import json
import re
import unittest

import support
from support import ROOT, CHROME, expect, offline, watch_errors
from playwright.sync_api import sync_playwright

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
            for module in re.findall(r"from '(\./[^'?]+)", source):
                self.assertTrue((GALLERY / module).is_file(), f'{file.name} → {module}')
        # une seule version pour tous les modules : sinon le navigateur en mélangerait deux
        self.assertEqual(len(set(re.findall(r'\.(?:js|css)\?v=(\d+)', code))), 1, 'même numéro « ?v= » partout')
        # aucune adresse extérieure (seul l'aperçu local est proposé quand on ouvre le fichier par un double-clic)
        self.assertNotRegex(code, r'https?://(?!www\.tsoleil\.fr|localhost:8765/)', 'aucune adresse extérieure')

    def test_every_loaded_file_exists(self):
        """Géométrie, lumière de chaque salle, matières, photos et paysage de la baie : tous les fichiers existent."""
        self.assertTrue((GALLERY / 'musee.bin').is_file())
        self.assertEqual(set(self.plan['lumieres']), set(self.plan['salles']))
        for name, light in self.plan['lumieres'].items():
            self.assertTrue((GALLERY / light['fichier']).is_file(), name)
            self.assertTrue((GALLERY / light['legere']).is_file(), name)
        for name, material in self.plan['matieres'].items():
            if 'motif' in material:
                self.assertTrue((GALLERY / f"matieres/{material['motif']}.webp").is_file(), name)
        view = self.plan['matieres']['vue']
        for width in view['tailles']:
            self.assertTrue((OPTIMIZED / f"{view['photo']}-{width}.webp").is_file(), 'paysage de la baie')
        self.assertTrue((GALLERY / self.plan['apercus']).is_file(), 'aperçus de toutes les photos')
        self.assertTrue((GALLERY / 'accueil.jpg').is_file(), 'image de l’écran de chargement')
        hanging = json.loads((GALLERY / 'accrochage.json').read_text(encoding='utf-8'))
        self.assertEqual([art['photo'] for art in hanging], [art['photo'] for art in self.plan['oeuvres']])
        for art in self.plan['oeuvres']:
            with self.subTest(photo=art['photo']):
                self.assertTrue(art['tailles'], 'au moins une taille de photo')
                for width in art['tailles']:
                    self.assertTrue((OPTIMIZED / f"{art['photo']}-{width}.webp").is_file(), width)

    def test_gallery_stays_light(self):
        """Ce qu'il faut pour entrer (hors photos) reste raisonnable sur un téléphone."""
        files = [GALLERY / 'musee.bin', GALLERY / 'plan.json', GALLERY / 'accueil.jpg', GALLERY / 'apercus.webp', *GALLERY.glob('*.js'), *GALLERY.glob('lib/*.js'),
                 *GALLERY.glob('lumiere/*'), *GALLERY.glob('matieres/*')]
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
        self.assertEqual(set(self.plan['visite']), set(self.plan['salles']), 'toutes les salles sont dans la visite')

    def test_labels_follow_the_choices(self):
        """Chaque cartel (data/galerie-cartels.json) vise une salle ou une photo accrochée, et la visite l'affiche ;
        chaque salle a sa photo maîtresse, celle que l'on voit en arrivant sur un téléphone."""
        labels = json.loads((ROOT / 'data/galerie-cartels.json').read_text(encoding='utf-8'))
        self.assertLessEqual(set(labels['salles']), set(self.plan['salles']))
        arts = {art['photo'].removeprefix('projet_perso_'): art for art in self.plan['oeuvres']}
        self.assertLessEqual(set(labels['photos']), set(arts), 'cartel d’une photo qui n’est pas accrochée')
        for photo, art in arts.items():
            label = {**labels['salles'].get(art['salle'], {}), **labels['photos'].get(photo, {})}
            self.assertEqual({key: value for key, value in label.items() if value}, art['cartel'], f'{photo} : relancer python scripts/galerie.py --sans-lumiere')
        for name, room in self.plan['salles'].items():
            self.assertIn(room.get('maitresse'), {art['id'] for art in self.plan['oeuvres'] if art['salle'] == name}, name)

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
    """La visite dans Chrome sans fenêtre (la 3D tourne sans carte graphique, plus lentement)."""

    @classmethod
    def setUpClass(cls):
        cls._site = support.local_site()
        cls.base = cls._site.__enter__()
        cls._playwright = sync_playwright().start()
        cls.browser = cls._playwright.chromium.launch(executable_path=CHROME, args=['--enable-unsafe-swiftshader'])
        cls.plan = json.loads((GALLERY / 'plan.json').read_text(encoding='utf-8'))

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls._playwright.stop()
        cls._site.__exit__(None, None, None)

    def test_visit_and_photo_in_large(self):
        """La visite s'ouvre sans erreur ; une photo en hauteur se voit entière en grand, sans le titre dessus ;
        le clic droit ne propose pas de l'enregistrer ; « retour » ferme la photo sans quitter la galerie."""
        context = offline(self.browser.new_context(viewport={'width': 1280, 'height': 720}))
        page = context.new_page()
        errors = []
        watch_errors(page, self.base, errors)
        page.on('console', lambda message: message.type == 'error' and errors.append(message.text))
        page.goto(self.base + '/regards/index.html')
        page.goto(self.base + '/regards/galerie/index.html')
        page.wait_for_function("performance.getEntriesByName('galerie-prete').length > 0", timeout=120000)

        # la lumière complète remplace la légère, salle après salle, une fois la porte ouverte
        page.wait_for_function('Object.values(window.__galerie.musee.cartes).every(c => c.cote.value >= 1024)', timeout=60000)

        artworks = page.evaluate('window.__galerie.oeuvres()')
        tall = next(i for i, art in enumerate(artworks) if art['cadre'][1] > art['cadre'][0])
        page.evaluate(f'window.__galerie.art({tall}, true)')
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

        page.evaluate('history.back()')
        expect(page.locator('#viewer')).to_be_hidden()
        self.assertIn('/regards/galerie/index.html', page.url)
        context.close()
        self.assertFalse(errors, errors)

    def test_no_empty_frame(self):
        """Même si aucune photo n'arrive (réseau coupé), chaque cadre montre déjà l'aperçu de la sienne, jamais du blanc."""
        context = offline(self.browser.new_context(viewport={'width': 800, 'height': 600}))
        page = context.new_page()
        page.route('**/images/optimized/**', lambda route: route.abort())
        page.goto(self.base + '/regards/galerie/index.html')
        page.wait_for_function("performance.getEntriesByName('galerie-prete').length > 0", timeout=120000)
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
        self.assertEqual(max(art['largeur'] for art in page.evaluate('window.__galerie.oeuvres()')), 0, 'aucune vraie photo')
        self.assertFalse(empty, empty)
        context.close()

    def test_link_to_a_room(self):
        """« index.html#garde » ouvre la visite directement dans la salle La Garde."""
        context = offline(self.browser.new_context(viewport={'width': 1280, 'height': 720}))
        page = context.new_page()
        errors = []
        watch_errors(page, self.base, errors)
        page.goto(self.base + '/regards/galerie/index.html#garde')
        page.wait_for_function("performance.getEntriesByName('galerie-prete').length > 0", timeout=120000)
        expect(page.locator('#room-title')).to_have_text(self.plan['salles']['garde']['titre'])
        context.close()
        self.assertFalse(errors, errors)

    def test_every_photo_can_be_reached(self):
        """On peut aller à pied devant chaque photo, depuis le hall, et le plan mène à toutes les salles."""
        context = offline(self.browser.new_context(viewport={'width': 1280, 'height': 720}))
        page = context.new_page()
        errors = []
        watch_errors(page, self.base, errors)
        page.goto(self.base + '/regards/galerie/index.html')
        page.wait_for_function("performance.getEntriesByName('galerie-prete').length > 0", timeout=120000)
        lost = page.evaluate('''() => { const g = window.__galerie, v = g.visite; v.entrer('hall');
            return g.musee.oeuvres.filter(o => { const p = v.devantPhoto(o.index);
                return !isFinite(v.longueurVers(p.x, p.z)) || Math.hypot(o.c.x - p.x, o.c.z - p.z) < 0.8 || v.sol.salleEn(p.x, p.z) !== o.salle; }).map(o => o.photo); }''')
        self.assertFalse(lost, lost)
        page.locator('#rooms').click()
        expect(page.locator('#salles button')).to_have_count(len(self.plan['salles']))
        page.locator('#salles button', has_text='Messe').click()
        expect(page.locator('#room-title')).to_have_text('Messe', timeout=30000)
        expect(page.locator('#plan')).to_be_hidden()
        self.assertTrue(page.url.endswith('#messe'), page.url)
        context.close()
        self.assertFalse(errors, errors)

    def test_phone_gestures(self):
        """Sur un téléphone : un bouton pour commencer, balayer change de photo, toucher à côté recule pour voir la
        salle, toucher la photo l'agrandit."""
        context = offline(self.browser.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True))
        page = context.new_page()
        errors = []
        watch_errors(page, self.base, errors)
        page.goto(self.base + '/regards/galerie/index.html')
        page.wait_for_function("performance.getEntriesByName('galerie-prete').length > 0", timeout=120000)
        touch = context.new_cdp_session(page)

        def swipe(start, end):
            touch.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': start, 'y': 400}]})
            for step in range(1, 5):
                touch.send('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': [{'x': start + (end - start) * step / 4, 'y': 400}]})
            touch.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})

        def arrived(expected):
            page.wait_for_function(f'!window.__galerie.visite.trajet && window.__galerie.visite.face === {expected}', timeout=30000)
        photos = page.evaluate('window.__galerie.visite.parSalle.hall')
        page.locator('#commencer').tap()
        arrived(photos[0])
        expect(page.locator('#commencer')).to_be_hidden()
        swipe(300, 100)
        arrived(photos[1])
        swipe(100, 300)
        arrived(photos[0])
        page.touchscreen.tap(195, 660)
        arrived('null')
        expect(page.locator('#commencer')).to_be_visible()
        page.locator('#commencer').tap()
        arrived(photos[0])
        page.touchscreen.tap(195, 360)
        expect(page.locator('#viewer')).to_be_visible()
        context.close()
        self.assertFalse(errors, errors)

    def test_walk_like_a_game(self):
        """Comme dans un jeu : la touche Z (W en QWERTY) fait marcher, on s'arrête en douceur en la lâchant,
        on ne traverse pas le banc du hall ; seules les photos de la salle où l'on est passent en grand."""
        context = offline(self.browser.new_context(viewport={'width': 1280, 'height': 720}))
        page = context.new_page()
        errors = []
        watch_errors(page, self.base, errors)
        page.goto(self.base + '/regards/galerie/index.html')
        page.wait_for_function("performance.getEntriesByName('galerie-prete').length > 0", timeout=120000)
        bench = next(o for o in self.plan['obstacles'] if o[0] > 0 and o[1] < 6 and o[2] < 7 and o[3] > 0)
        page.evaluate(f'window.__galerie.visite.poser({(bench[0] + bench[1]) / 2}, 5, 0)')     # face à un banc du hall
        start = page.evaluate('window.__galerie.pose.pos.z')
        page.keyboard.down('KeyW')
        page.wait_for_function(f'window.__galerie.pose.pos.z < {start} - 0.5', timeout=20000)
        page.wait_for_timeout(4000)   # assez pour arriver au banc, s'il n'arrêtait pas
        page.keyboard.up('KeyW')
        page.wait_for_function('window.__galerie.vel.length() === 0', timeout=20000)
        self.assertGreater(page.evaluate('window.__galerie.pose.pos.z'), bench[3], 'arrêté devant le banc')
        page.wait_for_function("window.__galerie.oeuvres().filter(o => o.salle === 'hall').every(o => o.largeur >= 960)", timeout=30000)
        widths = [art['largeur'] for art in page.evaluate('window.__galerie.oeuvres()') if art['salle'] == 'messe']
        self.assertLessEqual(max(widths), 480, 'photos des autres salles encore légères')
        context.close()
        self.assertFalse(errors, errors)


if __name__ == '__main__':
    unittest.main()
