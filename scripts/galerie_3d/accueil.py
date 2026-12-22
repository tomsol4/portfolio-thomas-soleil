"""Photographie le hall pour l'écran de chargement (regards/galerie/accueil.jpg) : on entre dans la salle que l'on voyait
déjà. Lancé par scripts/galerie.py ; il faut Chrome et playwright (.tools/python), les mêmes que pour les tests."""
import sys
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / '.tools' / 'python')]
CHROME = r'C:\Program Files\Google\Chrome\Application\chrome.exe'


class Muet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def main():
    from playwright.sync_api import sync_playwright
    serveur = ThreadingHTTPServer(('127.0.0.1', 0), partial(Muet, directory=str(ROOT)))
    threading.Thread(target=serveur.serve_forever, daemon=True).start()
    sortie = ROOT / 'regards' / 'galerie' / 'accueil.jpg'
    with sync_playwright() as p:
        navigateur = p.chromium.launch(executable_path=CHROME, args=['--enable-unsafe-swiftshader', '--enable-gpu', '--use-angle=d3d11'])
        page = navigateur.new_page(viewport={'width': 1920, 'height': 1200})
        page.goto(f'http://127.0.0.1:{serveur.server_port}/regards/galerie/index.html')
        page.wait_for_function("performance.getEntriesByName('galerie-prete').length > 0", timeout=180000)
        page.add_style_tag(content='#ui,#loading{display:none!important}')
        page.wait_for_function("__galerie.oeuvres().filter(o => o.salle === 'hall').every(o => o.largeur >= 960) && __galerie.musee.vue.material.uniforms.part.value.z === 1", timeout=60000)
        page.wait_for_timeout(1500)
        page.screenshot(path=str(sortie), type='jpeg', quality=78)
        navigateur.close()
    serveur.shutdown()
    print(f'  accueil.jpg {sortie.stat().st_size / 1024:.0f} Ko')


if __name__ == '__main__':
    main()
