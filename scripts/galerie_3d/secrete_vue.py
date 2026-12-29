"""La salle secrète : quels triangles du modèle un visiteur peut-il voir ? Lancé par scripts/salle_secrete.py.

Le modèle est dessiné dans Chrome depuis tous les endroits où l'on peut se tenir, dans toutes les directions, chaque triangle
avec sa propre couleur. Ceux qui n'apparaissent nulle part (l'intérieur des pièces, les dos cachés) ne partiront pas sur le
site : la salle est plus légère, et l'image ne change pas.
"""
import base64
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'tests'), str(ROOT / '.tools' / 'python')]
from support import CHROME
from playwright.sync_api import sync_playwright

PAGE = r"""async ({ yeux, cote }) => {
  const g = document.createElement('canvas').getContext('webgl2', { antialias: false }), lot = window.lot, n = lot.length / 9, vus = new Uint8Array(n);
  const p = g.createProgram(), s = (t, c) => { const x = g.createShader(t); g.shaderSource(x, '#version 300 es\nprecision highp float; precision highp int;\n' + c); g.compileShader(x); if (!g.getShaderParameter(x, g.COMPILE_STATUS)) throw Error(g.getShaderInfoLog(x)); g.attachShader(p, x); };
  s(g.VERTEX_SHADER, 'layout(location=0) in vec3 p; uniform vec3 o, a, b, c; flat out int k; void main() { vec3 d = p - o; float w = dot(d, c); k = gl_VertexID / 3 + 1; gl_Position = vec4(dot(d, a) * 0.998, dot(d, b) * 0.998, w * 1.002 - 0.06, w); }');
  s(g.FRAGMENT_SHADER, 'flat in int k; out vec4 r; void main() { r = vec4(k & 255, (k >> 8) & 255, (k >> 16) & 255, 255) / 255.0; }');
  g.linkProgram(p); g.useProgram(p);
  g.bindBuffer(g.ARRAY_BUFFER, g.createBuffer()); g.bufferData(g.ARRAY_BUFFER, lot, g.STATIC_DRAW); g.enableVertexAttribArray(0); g.vertexAttribPointer(0, 3, g.FLOAT, false, 0, 0);
  const f = g.createFramebuffer(), t = g.createTexture(), z = g.createRenderbuffer(), px = new Uint32Array(cote * cote), octets = new Uint8Array(px.buffer), U = k => g.getUniformLocation(p, k);
  g.bindTexture(g.TEXTURE_2D, t); g.texStorage2D(g.TEXTURE_2D, 1, g.RGBA8, cote, cote); g.bindFramebuffer(g.FRAMEBUFFER, f); g.framebufferTexture2D(g.FRAMEBUFFER, g.COLOR_ATTACHMENT0, g.TEXTURE_2D, t, 0);
  g.bindRenderbuffer(g.RENDERBUFFER, z); g.renderbufferStorage(g.RENDERBUFFER, g.DEPTH_COMPONENT32F, cote, cote); g.framebufferRenderbuffer(g.FRAMEBUFFER, g.DEPTH_ATTACHMENT, g.RENDERBUFFER, z);
  g.viewport(0, 0, cote, cote); g.enable(g.DEPTH_TEST);
  const faces = [[[1,0,0],[0,1,0],[0,0,-1]], [[-1,0,0],[0,1,0],[0,0,1]], [[0,0,1],[0,1,0],[1,0,0]], [[0,0,-1],[0,1,0],[-1,0,0]], [[1,0,0],[0,0,1],[0,1,0]], [[1,0,0],[0,0,-1],[0,-1,0]]];
  for (const o of yeux) { g.uniform3fv(U('o'), o);
    for (const [a, b, c] of faces) { g.uniform3fv(U('a'), a); g.uniform3fv(U('b'), b); g.uniform3fv(U('c'), c); g.clear(g.COLOR_BUFFER_BIT | g.DEPTH_BUFFER_BIT); g.drawArrays(g.TRIANGLES, 0, n * 3); g.readPixels(0, 0, cote, cote, g.RGBA, g.UNSIGNED_BYTE, octets);
      let avant = 0; for (let i = 0; i < px.length; i++) { const v = px[i] & 0xffffff; if (v !== avant) { avant = v; if (v) vus[v - 1] = 1; } } }
    await new Promise(r => setTimeout(r)); }
  const e = g.getError(); if (e) throw Error('WebGL ' + e);
  let texte = ''; for (let i = 0; i < n; i += 32768) texte += String.fromCharCode(...vus.subarray(i, i + 32768)); return btoa(texte);
}"""


def endroits(marche, oeil, ecart=0.42):
    """Là où l'on peut se tenir (secrete_marche.py), dans les mesures du modèle : un endroit tous les 40 cm, aux trois étages et sur
    les escaliers."""
    lignes, pris, sortie = json.loads(marche), {}, []
    for x, y, z in lignes:
        case = tuple(math.floor(c / ecart) for c in (x, y, z))
        if all(math.dist((x, y, z), q) >= ecart * 0.9 for a in (-1, 0, 1) for b in (-1, 0, 1) for c in (-1, 0, 1) for q in pris.get((case[0] + a, case[1] + b, case[2] + c), ())):
            pris.setdefault(case, []).append((x, y, z))
            sortie.append((x, y + oeil + (0.1 if len(sortie) % 2 else -0.1), z))
    return sortie


def visibles(triangles, marche, oeil=1.6, cote=1536):
    """triangles : octets, neuf nombres (float32) par triangle. Rend un octet par triangle : 1 s'il se voit."""
    with sync_playwright() as p:
        nav = p.chromium.launch(executable_path=CHROME, args=['--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist'])
        page = nav.new_page()
        page.route('http://modele.local/**', lambda r: r.fulfill(body=triangles if r.request.url.endswith('lot') else '<title>modèle</title>', content_type='application/octet-stream' if r.request.url.endswith('lot') else 'text/html'))
        page.goto('http://modele.local/')
        page.evaluate("fetch('lot').then(r => r.arrayBuffer()).then(b => { window.lot = new Float32Array(b); })")
        vus = base64.b64decode(page.evaluate(PAGE, {'yeux': endroits(marche, oeil), 'cote': cote}))
        nav.close()
    return vus


if __name__ == '__main__':
    entree, marche, sortie = map(Path, sys.argv[1:4])
    vus = visibles(entree.read_bytes(), marche.read_text())
    sortie.write_bytes(vus)
    print(f'  {sum(vus)} triangles visibles sur {len(vus)}')
