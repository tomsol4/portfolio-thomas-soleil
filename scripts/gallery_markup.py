"""Visionneuse accessible, partagée par les albums."""


def lightbox_markup():
    return '''<dialog class="lightbox" id="lightbox" aria-label="Visionneuse de photographies">
<div class="lightbox-top"><p id="photo-counter"></p><p id="photo-announce" class="sr-only" role="status"></p><button type="button" class="lightbox-close" aria-label="Fermer la photo" autofocus>×</button></div>
<div class="lightbox-stage"><button type="button" class="lightbox-prev" aria-label="Photo précédente">‹</button><img alt="" hidden><p class="photo-status" id="photo-status" role="status"></p><button type="button" class="lightbox-next" aria-label="Photo suivante">›</button></div>
<div class="lightbox-bottom"><span class="lightbox-hint">← → pour naviguer · Échap pour fermer<span class="lightbox-zoom-hint"> · Clic pour agrandir</span></span><button type="button" class="lightbox-share" id="photo-share" hidden>Partager</button><a id="photo-print" hidden>Demander un tirage</a></div>
</dialog>'''
