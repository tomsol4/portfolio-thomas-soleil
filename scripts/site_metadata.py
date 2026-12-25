"""Données structurées et adresses publiques partagées par toutes les pages."""
import base64
from html import escape
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Adresse du site et du compte Instagram : écrites ici seulement, tout le reste les reprend.
BASE = 'https://www.tsoleil.fr'
INSTAGRAM = 'https://www.instagram.com/tomsol_photo/'


def legal_data(root=ROOT):
    """Coordonnées légales : data/legal.json (sur GitHub), complété par data/legal-perso.json (adresse, email,
    téléphone), qui reste sur ce PC (.gitignore) pour que ces données n'apparaissent jamais en clair sur GitHub."""
    data = json.loads((root / 'data/legal.json').read_text(encoding='utf-8'))
    personal = root / 'data/legal-perso.json'
    if personal.is_file():
        data.update({key: value for key, value in json.loads(personal.read_text(encoding='utf-8')).items()
                     if not key.startswith('_')})
    return data


def protected(value, link=''):
    """Donnée personnelle (email, adresse, téléphone) cachée aux robots qui ramassent les coordonnées : le texte est
    retourné puis encodé dans la page, et js/main.js le remet en clair pour les visiteurs. `link` : « mailto: » ou
    « tel: » pour en faire un lien."""
    code = base64.b64encode(value[::-1].encode('utf-8')).decode('ascii')
    tag = 'a' if link else 'span'
    extra = f' data-link="{escape(link, quote=True)}"' if link else ''
    return f'<{tag} class="protected" data-protected="{code}"{extra}>(visible avec JavaScript)</{tag}>'


def photo_descriptions(root=Path(__file__).resolve().parents[1]):
    """Descriptions des photos, facultatives : lues aux personnes aveugles, elles aident aussi Google Images.

    Une photo sans description est décrite par le titre de son album (« Titre — photographie 12 »). Les photos des
    albums protégés n'en ont pas : leur description dirait ce que l'album cache.
    """
    return json.loads((root / 'data/photo-descriptions.json').read_text(encoding='utf-8'))


PHOTO_DESCRIPTIONS = photo_descriptions()


def public_url(path):
    """Adresse publique d'une page : les index sont servis à l'adresse de leur dossier."""
    if path == 'index.html':
        return BASE + '/'
    if path.endswith('/index.html'):
        return BASE + '/' + path[:-len('index.html')]
    return BASE + '/' + path


def structured_data(title, description, url, cover, page_type='WebPage', extra=()):
    """Informations lisibles par Google : le photographe, son activité, le site et la page."""
    person_id = BASE + '/#photographer'
    website_id = BASE + '/#website'
    business_id = BASE + '/#business'
    graph = [
        {'@type': 'Person', '@id': person_id, 'name': 'Thomas Soleil',
         'jobTitle': 'Photographe', 'url': BASE + '/',
         'sameAs': [INSTAGRAM],
         'knowsAbout': ['Photographie sportive', 'Photographie de mariages',
                        'Photographie de concert', 'Photographie argentique']},
        {'@type': 'ProfessionalService', '@id': business_id, 'name': 'Thomas Soleil — Photographe',
         'description': 'Photographe de mariages, de sport et de concert en Occitanie.',
         'url': BASE + '/', 'image': BASE + '/images/optimized/og-home-cover.jpg',
         'founder': {'@id': person_id},
         'address': {'@type': 'PostalAddress', 'addressLocality': 'Toulouse',
                     'addressRegion': 'Occitanie', 'addressCountry': 'FR'},
         'areaServed': [{'@type': 'City', 'name': 'Toulouse'}, {'@type': 'City', 'name': 'Castres'},
                        {'@type': 'AdministrativeArea', 'name': 'Occitanie'}],
         'sameAs': [INSTAGRAM]},
        {'@type': 'WebSite', '@id': website_id, 'url': BASE + '/',
         'name': 'Thomas Soleil — Photographe', 'inLanguage': 'fr-FR',
         'publisher': {'@id': person_id}},
        {'@type': page_type, '@id': url + '#page', 'url': url,
         'name': title, 'description': description, 'inLanguage': 'fr-FR',
         'isPartOf': {'@id': website_id}, 'author': {'@id': person_id},
         'about': {'@id': business_id},
         'image': BASE + '/' + cover},
        *extra
    ]
    payload = json.dumps({'@context': 'https://schema.org', '@graph': graph}, ensure_ascii=False)
    return '<script type="application/ld+json">' + payload.replace('<', '\\u003c') + '</script>'


def photo_credits(photos):
    """Auteur et crédit de chaque photo d'un album public, que Google Images peut afficher : (adresse, description)."""
    author = {'@id': BASE + '/#photographer'}
    return [{'@type': 'ImageObject', 'contentUrl': f'{BASE}/{path}', 'caption': caption, 'creator': author,
             'creditText': 'Thomas Soleil', 'copyrightNotice': '© Thomas Soleil',
             'license': BASE + '/mentions.html#photographies', 'acquireLicensePage': BASE + '/#contact'} for path, caption in photos]


def breadcrumb(*steps):
    """Chemin de la page (Accueil › Concerts › Album), que Google affiche à la place de l'adresse."""
    return {'@type': 'BreadcrumbList', 'itemListElement': [
        {'@type': 'ListItem', 'position': position, 'name': name, 'item': url}
        for position, (name, url) in enumerate(steps, 1)]}


def offers(items, area='Toulouse, Castres et Occitanie', starting=()):
    """Prestations à prix affiché, telles qu'elles figurent sur la page ; `starting` : celles « à partir de »."""
    def offer(name, price):
        if name in starting:
            return {'@type': 'Offer', 'priceSpecification': {'@type': 'PriceSpecification', 'minPrice': str(price), 'priceCurrency': 'EUR'}}
        return {'@type': 'Offer', 'price': str(price), 'priceCurrency': 'EUR'}
    return [{'@type': 'Service', 'name': name, 'serviceType': 'Photographie', 'areaServed': area,
             'provider': {'@id': BASE + '/#business'},
             'offers': offer(name, price)}
            for name, price in items]
