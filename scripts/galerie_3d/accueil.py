"""Photographie le porche pour l'écran de chargement (regards/galerie/accueil.jpg, accueil-etroit.jpg pour une tablette ou
une petite fenêtre, et accueil-debout.jpg pour un téléphone) : la visite s'ouvre exactement sur l'image que l'on voyait déjà. Lancé par scripts/galerie.py ; il faut
Chrome et playwright (.tools/python), les mêmes que pour les tests."""
import sys
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / '.tools' / 'python')]
IMAGES = {'accueil.jpg': (1920, 1080, 1, 80), 'accueil-etroit.jpg': (900, 1200, 1, 78), 'accueil-debout.jpg': (390, 844, 2, 74)}      # largeur, hauteur, densité, qualité


class Muet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def main():
    from playwright.sync_api import sync_playwright
    serveur = ThreadingHTTPServer(('127.0.0.1', 0), partial(Muet, directory=str(ROOT)))
    threading.Thread(target=serveur.serve_forever, daemon=True).start()
    with sync_playwright() as p:
        navigateur = p.chromium.launch(channel='chrome', args=['--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist', '--enable-unsafe-swiftshader'])
        for nom, (w, h, densite, qualite) in IMAGES.items():
            sortie = ROOT / 'regards' / 'galerie' / nom
            page = navigateur.new_page(viewport={'width': w, 'height': h}, device_scale_factor=densite, is_mobile=densite > 1, has_touch=densite > 1, reduced_motion='reduce')
            page.goto(f'http://127.0.0.1:{serveur.server_port}/regards/galerie/index.html')
            page.wait_for_function("performance.getEntriesByName('galerie-prete').length > 0", timeout=180000)
            page.add_style_tag(content='#ui,#loading{display:none!important}')
            page.evaluate('__galerie.reste')
            page.evaluate('__galerie.suite')      # l'arbre au complet, les matières fines
            page.evaluate('__galerie.visite.salir(4)')
            page.wait_for_timeout(2500)
            page.screenshot(path=str(sortie), type='jpeg', quality=qualite)
            page.close()
            print(f'  {nom} {sortie.stat().st_size / 1024:.0f} Ko')
        navigateur.close()
    serveur.shutdown()


if __name__ == '__main__':
    main()
