// Ce que l'on entend, si on le demande : rien n'est enregistré, tout est fabriqué ici. Le vent dans l'olivier, l'eau du
// bassin, les martinets, une cloche au loin ; les grillons la nuit ; ses propres pas, et l'écho de chaque salle.
const alea = (a, b) => a + Math.random() * (b - a);

export class Son {
  constructor(ui) {
    this.ui = ui; this.v = ui.v; this.marche = false;
    const b = document.getElementById('son');
    b.onclick = () => { this.basculer(); b.setAttribute('aria-pressed', String(this.marche)); b.title = this.marche ? 'Couper le son' : 'Écouter la galerie'; b.setAttribute('aria-label', b.title); };
    ui.surLieu = id => this.lieu(id);
    ui.surHeure = () => this.lieu(this.v.salle);
    ui.surEau = () => this.goutte(1);
    addEventListener('visibilitychange', () => { if (this.ctx) document.hidden ? this.ctx.suspend() : this.marche && this.ctx.resume(); });
  }
  basculer() {
    this.marche = !this.marche;
    if (this.marche && !this.ctx) this.fabriquer();
    const t = this.ctx.currentTime;
    this.sortie.gain.cancelScheduledValues(t);
    this.sortie.gain.setTargetAtTime(this.marche ? 0.9 : 0, t, 0.5);
    if (this.marche) { this.ctx.resume(); this.lieu(this.v.salle); this.vivre(); } else { clearInterval(this.battement); setTimeout(() => { if (!this.marche) this.ctx.suspend(); }, 2500); }
  }

  // ---------- Les instruments ----------
  gain(v, vers) { const g = this.ctx.createGain(); g.gain.value = v; g.connect(vers); return g; }
  filtre(type, f, q, vers) { const n = this.ctx.createBiquadFilter(); n.type = type; n.frequency.value = f; n.Q.value = q; n.connect(vers); return n; }
  souffle(vers) { const s = this.ctx.createBufferSource(); s.buffer = this.bruit; s.loop = true; s.playbackRate.value = alea(0.9, 1.1); s.connect(vers); s.start(0, alea(0, 4)); return s; }
  fabriquer() {
    const c = this.ctx = new (window.AudioContext ?? window.webkitAudioContext)(), n = c.sampleRate;
    const plafond = c.createDynamicsCompressor();
    plafond.threshold.value = -16; plafond.connect(c.destination);
    this.sortie = this.gain(0, plafond);
    // le bruit : la matière du vent, de l'eau et des pas
    this.bruit = c.createBuffer(1, n * 5, n);
    const d = this.bruit.getChannelData(0);
    let a = 0;
    for (let i = 0; i < d.length; i++) { a = 0.985 * a + 0.12 * (Math.random() * 2 - 1); d[i] = a * 0.6 + (Math.random() * 2 - 1) * 0.12; }
    // l'écho : court dans la chapelle de bois, long sous la coupole
    this.salles = {};
    for (const [nom, duree, sourd] of [['pierre', 2.6, 3200], ['coupole', 5.2, 2400], ['petit', 0.7, 2600]]) {
      const b = c.createBuffer(2, n * duree, n);
      for (let k = 0; k < 2; k++) { const x = b.getChannelData(k); let y = 0; const g = Math.exp(-2 * Math.PI * sourd / n); for (let i = 0; i < x.length; i++) { const t = i / x.length; y = g * y + (1 - g) * (Math.random() * 2 - 1); x[i] = y * (1 - t) ** 3.2 * (i < 400 ? i / 400 : 1); } }
      const conv = c.createConvolver(); conv.buffer = b;
      this.salles[nom] = this.gain(0, conv); conv.connect(this.sortie);
    }
    this.sec = this.gain(1, this.sortie);
    // le dehors : tout passe par une porte plus ou moins ouverte selon la salle
    this.dehors = this.gain(0, this.filtreDehors = this.filtre('lowpass', 9000, 0.3, this.sec));
    this.vent = this.gain(0.35, this.dehors);
    this.souffle(this.ventF = this.filtre('bandpass', 420, 0.5, this.vent));
    this.feuilles = this.gain(0.05, this.dehors);
    this.souffle(this.filtre('highpass', 3200, 0.4, this.feuilles));
    this.eau = this.gain(0.05, this.dehors);
    this.souffle(this.filtre('bandpass', 950, 1.4, this.eau));
    this.grave = this.gain(0, this.sortie);      // le souffle d'une grande pièce vide
    this.souffle(this.filtre('lowpass', 130, 0.4, this.grave));
  }
  vers() { return this.envoi ?? this.sec; }
  jouer(noeud, echo = 0.4) { noeud.connect(this.sec); const g = this.gain(echo, this.salles[this.echo ?? 'pierre']); noeud.connect(g); }
  note(f, t0, duree, force, type = 'sine') {
    const c = this.ctx, o = c.createOscillator(), g = c.createGain();
    o.type = type; o.frequency.value = f; g.gain.setValueAtTime(0, t0); g.gain.linearRampToValueAtTime(force, t0 + 0.005); g.gain.exponentialRampToValueAtTime(force * 0.001, t0 + duree);
    o.connect(g); o.start(t0); o.stop(t0 + duree + 0.05);
    return [o, g];
  }

  // ---------- Ce qui se passe ----------
  lieu(id) {
    if (!this.ctx) return;
    const t = this.ctx.currentTime, nuit = this.v.nuitVoulue, dehors = { hall: 1, porche: 0.5, montagne: 0.35, salon: 0.12, toulouse: 0.4, couvent: 0.28, garde: 0.22, messe: 0.1 }[id] ?? 0.2;
    this.echo = id === 'messe' ? 'coupole' : id === 'salon' || id === 'garde' ? 'petit' : 'pierre';
    for (const [nom, g] of Object.entries(this.salles)) g.gain.setTargetAtTime(nom === this.echo ? 1 : 0, t, 0.6);
    this.dehors.gain.setTargetAtTime(dehors, t, 0.9);
    this.filtreDehors.frequency.setTargetAtTime(id === 'hall' ? 11000 : 1500, t, 0.9);
    this.grave.gain.setTargetAtTime(id === 'hall' ? 0.05 : id === 'messe' ? 0.5 : 0.22, t, 1.2);
    this.nuit = nuit; this.ouvert = dehors;
  }
  vivre() {
    clearInterval(this.battement);
    let x = this.v.pose.pos.x, z = this.v.pose.pos.z, pas = 0, pied = 0, prochain = { martinet: 2, cloche: 9, goutte: 3, grillon: 1, rafale: 0 };
    this.battement = setInterval(() => {
      if (!this.marche) return;
      const p = this.v.pose.pos, d = Math.hypot(p.x - x, p.z - z), t = this.ctx.currentTime;
      x = p.x; z = p.z;
      if (d < 0.6) pas += d;
      if (pas > 0.78) { pas = 0; this.pas(pied ^= 1); }
      for (const k in prochain) prochain[k] -= 0.08;
      if (prochain.rafale < 0) { prochain.rafale = alea(3, 7); const f = alea(0.12, 0.6); this.vent.gain.setTargetAtTime(f, t, 1.6); this.feuilles.gain.setTargetAtTime(f * 0.14, t, 1.4); this.ventF.frequency.setTargetAtTime(alea(280, 620), t, 2); }
      if (prochain.goutte < 0) { prochain.goutte = alea(1.5, 6); this.goutte(alea(0.15, 0.4)); }
      if (!this.nuit && prochain.martinet < 0) { prochain.martinet = alea(5, 15); this.martinet(); }
      if (!this.nuit && prochain.cloche < 0) { prochain.cloche = alea(70, 130); this.cloche(); }
      if (this.nuit && prochain.grillon < 0) { prochain.grillon = alea(0.5, 1.1); this.grillon(); }
    }, 80);
  }
  pas(pied) {      // le talon puis la semelle, sur la pierre ou sur le bois
    const c = this.ctx, t = c.currentTime, bois = ['garde', 'montagne', 'salon'].includes(this.v.salle);
    for (const [dt, f, force, duree] of [[0, bois ? 190 : 620, bois ? 0.5 : 0.22, 0.09], [0.075, bois ? 420 : 1900, 0.07, 0.06]]) {
      const s = c.createBufferSource(), g = c.createGain(), q = c.createBiquadFilter(), pan = c.createStereoPanner?.() ?? c.createGain();
      s.buffer = this.bruit; q.type = 'bandpass'; q.frequency.value = f * alea(0.88, 1.12); q.Q.value = 1.1;
      g.gain.setValueAtTime(force * alea(0.8, 1.1), t + dt); g.gain.exponentialRampToValueAtTime(0.0008, t + dt + duree);
      if (pan.pan) pan.pan.value = pied ? 0.18 : -0.18;
      s.connect(q); q.connect(g); g.connect(pan); this.jouer(pan, 0.7);
      s.start(t + dt, alea(0, 4), duree + 0.05);
    }
  }
  goutte(force) {
    if (!this.ctx || !this.marche) return;
    const t = this.ctx.currentTime, f = alea(520, 1100), [o, g] = this.note(f, t, 0.16, 0.10 * force);
    o.frequency.exponentialRampToValueAtTime(f * 2.1, t + 0.09);
    const v = this.gain(this.ouvert ?? 1, this.sec); g.connect(v); v.connect(this.gain(0.8, this.salles[this.echo ?? 'pierre']));
  }
  martinet() {      // un cri aigu qui passe d'une oreille à l'autre
    const c = this.ctx, t = c.currentTime, pan = c.createStereoPanner?.(), sortie = this.gain(0.016 * (this.ouvert ?? 1), pan ?? this.sec);
    if (pan) { const s = Math.random() < 0.5 ? 1 : -1; pan.pan.setValueAtTime(-s, t); pan.pan.linearRampToValueAtTime(s, t + 2.6); pan.connect(this.sec); }
    for (let k = 0; k < 3 + Math.random() * 3; k++) { const d = t + k * alea(0.28, 0.5), [o, g] = this.note(5200, d, 0.34, 0.8, 'triangle'); o.frequency.setValueAtTime(alea(4700, 5400), d); o.frequency.linearRampToValueAtTime(alea(5600, 6300), d + 0.12); o.frequency.linearRampToValueAtTime(4500, d + 0.34); g.connect(sortie); }
  }
  cloche() {      // celle du clocheton : ses partiels ne sont pas ceux d'une corde
    const t = this.ctx.currentTime, f = 392;
    for (let k = 0; k < 3; k++) for (const [r, a, duree] of [[0.5, 0.30, 7], [1, 0.42, 5], [1.19, 0.26, 4], [1.5, 0.16, 3], [2, 0.30, 2.6], [2.74, 0.12, 1.6], [3.76, 0.07, 1], [5.4, 0.04, 0.5]]) {
      const [, g] = this.note(f * r, t + k * 2.3, duree, a * 0.05 * (1 - k * 0.15)); g.connect(this.gain(this.ouvert ?? 1, this.sec)); g.connect(this.gain(0.5 * (this.ouvert ?? 1), this.salles[this.echo ?? 'pierre']));
    }
  }
  grillon() {
    const t = this.ctx.currentTime, sortie = this.gain(0.012 * (this.ouvert ?? 1), this.sec), f = alea(4150, 4350);
    for (let k = 0; k < 3; k++) { const [, g] = this.note(f, t + k * 0.055, 0.045, 1); g.connect(sortie); }
  }
}
