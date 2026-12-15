// palhaco3d.js: o palhaço do BRIME em 3D (extrudado do vetor logo-shapes.json), fundo transparente.
// Corpo preto brilhante com a borda (lateral da extrusão) dourada; o rosto (olhos, nariz, boca) é uma placa amarela recuada.
// A composição define window.P3D_ESTADO(t) -> {rx, ry, rz, s, x, y, brilho, borrao} e este módulo só desenha.
// Protocolo do HyperFrames: evento 'hf-seek' com o tempo; a promessa window.__hf.buildReady.cena3d nasce na página.
import * as THREE from './three.module.min.js';
import DADOS from './logo-shapes.js';

function prng(seed) { return function () { seed |= 0; seed = (seed + 0x6D2B79F5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }

function forma(pts, furos = []) {
  const s = new THREE.Shape(pts.map(([x, y]) => new THREE.Vector2(x, y)));
  for (const f of furos) s.holes.push(new THREE.Path(f.map(([x, y]) => new THREE.Vector2(x, y))));
  return s;
}

// ambiente pra reflexo do preto brilhante: uma sala escura com painéis de luz (amarelo e branco)
function ambiente(renderer) {
  const sala = new THREE.Scene();
  const caixa = new THREE.Mesh(new THREE.BoxGeometry(20, 20, 20), new THREE.MeshBasicMaterial({ color: 0x050505, side: THREE.BackSide }));
  sala.add(caixa);
  const painel = (cor, w, h, x, y, z, ry = 0, rx = 0) => {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ color: cor, side: THREE.DoubleSide }));
    m.position.set(x, y, z); m.rotation.y = ry; m.rotation.x = rx; sala.add(m);
  };
  painel(0xffffff, 6, 2.2, 0, 6, 4, 0, Math.PI / 2.6);
  painel(0xffd84d, 3, 9, -8, 1, 0, Math.PI / 2);
  painel(0xffd84d, 3, 9, 8, 1, -2, -Math.PI / 2);
  painel(0x9fb3ff, 8, 1.2, 0, -3, 8, 0, -0.3);
  const pm = new THREE.PMREMGenerator(renderer);
  const env = pm.fromScene(sala, 0.02).texture;
  pm.dispose();
  return env;
}

export function iniciar(canvas) {
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, preserveDrawingBuffer: true });
  renderer.setPixelRatio(1);
  renderer.setSize(canvas.width, canvas.height, false);
  renderer.setClearColor(0x000000, 0);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.05;
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(26, canvas.width / canvas.height, 0.1, 100);
  camera.position.set(0, 0, 9);
  const grupo = new THREE.Group(); // pivô no centro do logo
  scene.add(grupo);
  let pronto = false, pedido = null;

  const desenhar = (t) => {
    const e = Object.assign({ rx: 0, ry: 0, rz: 0, s: 1, x: 0, y: 0, z: 0, brilho: 0, vis: 1 }, window.P3D_ESTADO ? window.P3D_ESTADO(t) : {});
    grupo.visible = e.vis > 0.001;
    grupo.rotation.set(e.rx, e.ry, e.rz);
    grupo.scale.setScalar(e.s);
    grupo.position.set(e.x, e.y, e.z);
    // brilho: um flash dourado na borda (no tempo da batida)
    if (grupo.userData.borda) grupo.userData.borda.emissiveIntensity = 0.15 + 1.6 * e.brilho;
    if (grupo.userData.placa) grupo.userData.placa.emissiveIntensity = 0.35 + 0.9 * e.brilho;
    renderer.render(scene, camera);
  };
  const seek = (t) => {
    const tl = window.__timelines && window.__timelines.main;
    if (tl && Math.abs(tl.time() - t) > 1e-6) tl.seek(t, false);
    desenhar(t);
  };
  window.addEventListener('hf-seek', (ev) => {
    const t = Math.max(0, Number(ev.detail.time) || 0);
    if (!pronto) { pedido = t; return; }
    seek(t);
  });

  (async () => {
    try {
      const nativo = Math.random; Math.random = prng(20261127);
      try {
        const dados = DADOS;
        scene.environment = ambiente(renderer);
        const preto = new THREE.MeshPhysicalMaterial({ color: 0x0b0b0c, roughness: 0.22, metalness: 0.0, clearcoat: 1, clearcoatRoughness: 0.08, envMapIntensity: 1.25 });
        const borda = new THREE.MeshStandardMaterial({ color: 0xf2c230, roughness: 0.28, metalness: 0.85, emissive: 0xffc21a, emissiveIntensity: 0.15, envMapIntensity: 1.4 });
        const placaM = new THREE.MeshStandardMaterial({ color: 0xf6dd59, roughness: 0.55, metalness: 0.0, emissive: 0xf6d23a, emissiveIntensity: 0.35 });
        grupo.userData.borda = borda; grupo.userData.placa = placaM;
        const P = 0.2; // profundidade do corpo
        const opt = { depth: P, bevelEnabled: true, bevelThickness: 0.025, bevelSize: 0.012, bevelSegments: 3, curveSegments: 4 };
        for (const c of dados.corpo) {
          const g = new THREE.ExtrudeGeometry(forma(c.contorno, c.furos), opt);
          g.translate(0, 0, -P / 2);
          grupo.add(new THREE.Mesh(g, [preto, borda]));
        }
        for (const p of dados.placa) {
          const g = new THREE.ExtrudeGeometry(forma(p), { depth: 0.05, bevelEnabled: false });
          g.translate(0, 0, -0.06);
          grupo.add(new THREE.Mesh(g, placaM));
        }
        const hemi = new THREE.HemisphereLight(0xfff3c4, 0x101018, 0.6); scene.add(hemi);
        const key = new THREE.DirectionalLight(0xffffff, 2.2); key.position.set(3, 4, 6); scene.add(key);
        const rim = new THREE.DirectionalLight(0xffd84d, 3.0); rim.position.set(-5, 2, -4); scene.add(rim);
        const rim2 = new THREE.DirectionalLight(0xffe08a, 2.0); rim2.position.set(5, -2, -3); scene.add(rim2);
      } finally { Math.random = nativo; }
      if (document.fonts && document.fonts.ready) await document.fonts.ready;
      await renderer.compileAsync(scene, camera);
      seek(0);
      const gl = renderer.getContext(); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array(4));
      pronto = true;
      if (pedido != null) seek(pedido);
      window.__pronto3d && window.__pronto3d();
    } catch (err) {
      console.error('[palhaco3d] falhou:', err);
      window.__falha3d && window.__falha3d(err);
    }
  })();
}
