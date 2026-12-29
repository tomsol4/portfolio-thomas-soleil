(() => {
    'use strict';
    const form = document.getElementById('contact-form');
    if (!form) return;
    const project = document.getElementById('project');
    const requested = new URLSearchParams(location.search).get('projet');
    if (project?.options && [...project.options].some(option => option.value === requested)) project.value = requested;
    if (project?.options) for (const option of project.options) option.defaultSelected = option.selected;
    // Date choisie au bas des pages mariage.
    const requestedDate = new URLSearchParams(location.search).get('date');
    const date = document.getElementById('date');
    if (date && /^\d{4}-\d{2}-\d{2}$/.test(requestedDate || '')) date.value = requestedDate;
    const offer = document.getElementById('wedding-offer');
    const offerGroup = document.getElementById('wedding-offer-group');
    if (offer && offerGroup) {
        const requestedOffer = new URLSearchParams(location.search).get('offre');
        if (requested === 'mariage' && [...offer.options].some(option => option.value === requestedOffer)) offer.value = requestedOffer;
        for (const option of offer.options) option.defaultSelected = option.selected;
        const updateOffer = () => {
            const wedding = project.value === 'mariage';
            offerGroup.hidden = !wedding;
            offer.disabled = !wedding;
        };
        project.addEventListener('change', updateOffer);
        form.addEventListener('reset', () => requestAnimationFrame(updateOffer));
        updateOffer();
        window.addEventListener('pageshow', updateOffer);   // retour en arrière : le navigateur remet les anciens choix
    }
    const status = document.getElementById('form-status');
    const submit = form.querySelector('[type="submit"]');
    const submitLabel = submit.textContent;
    let sending = false;
    form.addEventListener('submit', async e => {
        e.preventDefault();
        if (sending || !form.reportValidity()) return;
        if (form.elements.namedItem('_gotcha').value) return;
        sending = true;
        submit.disabled = true;
        form.setAttribute('aria-busy', 'true');
        submit.textContent = 'Envoi en cours…';
        status.textContent = '';
        delete status.dataset.state;
        const payload = new FormData(form);
        const submittedValues = JSON.stringify([...payload]);
        const changed = () => JSON.stringify([...new FormData(form)]) !== submittedValues;
        let edited = false;
        const controller = new AbortController();
        const timeout = setTimeout(() => controller.abort(), 20000);
        try {
            const response = await fetch(form.action, {
                method: 'POST', body: payload, headers: { Accept: 'application/json' },
                signal: controller.signal
            });
            if (!response.ok) throw new Error(response.status === 422 ? 'refused' : 'submission-failed');
            edited = changed();
            if (!edited) form.reset();
            status.textContent = form.dataset.successMessage || 'Message bien reçu, merci ! Je vous réponds sous 48 h.';
            if (edited) status.textContent += ' Vos modifications récentes sont conservées dans le formulaire et n’ont pas été envoyées.';
            status.dataset.state = 'success';
        } catch (error) {
            edited = changed();
            status.textContent = error.name === 'AbortError'
                ? 'La confirmation prend trop de temps. Votre message a peut-être été envoyé. Vous pouvez me contacter sur Instagram.'
                : error.message === 'refused' ? 'Votre message n’est pas parti. Vérifiez votre adresse email, puis réessayez.'
                : 'L’envoi n’a pas pu être confirmé. Votre texte est conservé : réessayez, ou écrivez-moi par email ou sur Instagram.';
            status.dataset.state = 'error';
        } finally {
            clearTimeout(timeout);
            sending = false;
            submit.disabled = false;
            submit.textContent = submitLabel;
            form.removeAttribute('aria-busy');
            // Le résultat vient toujours à l'écran, sauf si la personne est déjà en train de récrire son message.
            if (!edited || !form.contains(document.activeElement)) status.focus();
        }
    });
})();
