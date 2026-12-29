// La photo que l'on regarde, à la taille exacte où elle est à l'écran (visite.js, affinerDevant). Le navigateur et la carte
// graphique réduisent vite, mais un peu flou : ici, chaque point de l'écran est calculé à partir de tous les points du fichier
// qu'il recouvre (Lanczos). C'est long : on le fait à part, sans que la visite s'arrête.
//   entrée : { n, adresse, place: [x, y, largeur, hauteur], taille: [l, h] }, en points de l'écran, depuis le coin de l'image rendue
//   sortie : { n, image }
const TOURS = 3, lanczos = x => x === 0 ? 1 : Math.abs(x) >= TOURS ? 0 : TOURS * Math.sin(Math.PI * x) * Math.sin(Math.PI * x / TOURS) / (Math.PI * Math.PI * x * x);

// Pour chacun des `combien` points rendus : les points du fichier qu'il prend, leur poids, et la part de lui que la photo couvre
function poids(combien, debut, long, source) {
  const k = source / long, large = Math.max(1, k), pas = Math.ceil(TOURS * large) * 2 + 1, ou = new Int32Array(combien * pas), force = new Float32Array(combien * pas), part = new Float32Array(combien);
  for (let i = 0; i < combien; i++) {
    const centre = (i + 0.5 - debut) * k - 0.5, bas = Math.ceil(centre - TOURS * large);
    let somme = 0;
    for (let j = 0; j < pas; j++) { ou[i * pas + j] = Math.min(source - 1, Math.max(0, bas + j)); somme += force[i * pas + j] = lanczos((bas + j - centre) / large); }
    for (let j = 0; j < pas; j++) force[i * pas + j] /= somme;
    part[i] = Math.max(0, Math.min(1, Math.min(i + 1, debut + long) - Math.max(i, debut)));
  }
  return { pas, ou, force, part };
}

function reduire({ data, width, height }, [x, y, w, h], [l, haut]) {
  const X = poids(l, x, w, width), Y = poids(haut, y, h, height), ligne = new Float32Array(l * height * 3), rendu = new Uint8ClampedArray(l * haut * 4);
  for (let j = 0; j < height; j++) for (let i = 0; i < l; i++) {
    let r = 0, v = 0, b = 0;
    for (let q = i * X.pas, fin = q + X.pas; q < fin; q++) { const s = (j * width + X.ou[q]) * 4, f = X.force[q]; r += data[s] * f; v += data[s + 1] * f; b += data[s + 2] * f; }
    const d = (j * l + i) * 3;
    ligne[d] = r; ligne[d + 1] = v; ligne[d + 2] = b;
  }
  for (let j = 0; j < haut; j++) for (let i = 0; i < l; i++) {
    let r = 0, v = 0, b = 0;
    for (let q = j * Y.pas, fin = q + Y.pas; q < fin; q++) { const s = (Y.ou[q] * l + i) * 3, f = Y.force[q]; r += ligne[s] * f; v += ligne[s + 1] * f; b += ligne[s + 2] * f; }
    const d = (j * l + i) * 4;
    rendu[d] = r; rendu[d + 1] = v; rendu[d + 2] = b; rendu[d + 3] = 255 * X.part[i] * Y.part[j];
  }
  return new ImageData(rendu, l, haut);
}

self.onmessage = async ({ data: { n, adresse, place, taille } }) => {
  try {
    const reponse = await fetch(adresse);
    if (!reponse.ok) throw new Error(reponse.status);
    const photo = await createImageBitmap(await reponse.blob()), toile = new OffscreenCanvas(photo.width, photo.height), c = toile.getContext('2d', { willReadFrequently: true });
    c.drawImage(photo, 0, 0);
    const points = c.getImageData(0, 0, photo.width, photo.height);
    photo.close();
    const image = await createImageBitmap(reduire(points, place, taille));
    self.postMessage({ n, image }, [image]);
  } catch { self.postMessage({ n }); }
};
