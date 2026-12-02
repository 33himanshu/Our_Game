import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { spawn } from 'node:child_process';

const ROOT = 'c:\\Users\\admin\\Desktop\\Our_game';
const PHOTO = 'C:\\Users\\admin\\.gemini\\antigravity\\brain\\3becd2bd-d06c-4c39-9a8d-c68663ab58b1\\.user_uploaded\\media_1796141761108_51049e69.jpg';
const SCRATCH = 'C:\\Users\\admin\\.gemini\\antigravity\\brain\\3becd2bd-d06c-4c39-9a8d-c68663ab58b1\\scratch';
const CHROME = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';

const photoB64 = fs.readFileSync(PHOTO).toString('base64');

const builderHtml = `<!doctype html><html><body style="margin:0;background:#101422">
<script src="/models/xbot.js"></script>
<script type="importmap">
{"imports":{"three":"https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.module.js","three/addons/":"https://cdn.jsdelivr.net/npm/three@0.160.0/examples/jsm/"}}
</script>
<script type="module">
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { GLTFExporter } from 'three/addons/exporters/GLTFExporter.js';

const photoImg = await new Promise((res, rej) => {
  const img = new Image();
  img.onload = () => res(img);
  img.onerror = rej;
  img.src = 'data:image/jpeg;base64,${photoB64}';
});

// Sample warm natural skin color directly from Kishan's cheek + forearm in the photo
function sampleSkinHex() {
  const c = document.createElement('canvas');
  c.width = photoImg.width; c.height = photoImg.height;
  const g = c.getContext('2d');
  g.filter = 'brightness(1.10) contrast(1.04) saturate(1.04)';
  g.drawImage(photoImg, 0, 0);
  const pts = [[0.47, 0.105], [0.51, 0.145], [0.43, 0.145], [0.22, 0.50], [0.72, 0.50]];
  let r = 0, gr = 0, b = 0, n = 0;
  for (const [nx, ny] of pts) {
    const d = g.getImageData(Math.round(photoImg.width * nx) - 5, Math.round(photoImg.height * ny) - 5, 10, 10).data;
    for (let i = 0; i < d.length; i += 4) { r += d[i]; gr += d[i + 1]; b += d[i + 2]; n++; }
  }
  return '#' + [r, gr, b].map(v => Math.min(255, Math.round(v / n)).toString(16).padStart(2, '0')).join('');
}
const SKIN_HEX = sampleSkinHex();

function sharpenCanvas(ctx, w, h, amount = 0.48) {
  const src = ctx.getImageData(0, 0, w, h);
  const out = ctx.createImageData(w, h);
  const s = src.data, d = out.data;
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const i = (y * w + x) * 4;
      if (x === 0 || y === 0 || x === w - 1 || y === h - 1) {
        d[i] = s[i]; d[i+1] = s[i+1]; d[i+2] = s[i+2]; d[i+3] = s[i+3];
        continue;
      }
      for (let c = 0; c < 3; c++) {
        const center = s[i + c];
        const avg = (s[i - 4 + c] + s[i + 4 + c] + s[i - w * 4 + c] + s[i + w * 4 + c]) * 0.25;
        d[i + c] = Math.max(0, Math.min(255, Math.round(center + amount * (center - avg))));
      }
      d[i + 3] = s[i + 3];
    }
  }
  ctx.putImageData(out, 0, 0);
}

// 1. Portrait (256x256): centered on Kishan's head + white collar + navy straps
function makePortrait() {
  const c = document.createElement('canvas');
  c.width = 256; c.height = 256;
  const g = c.getContext('2d');
  g.fillStyle = '#182038';
  g.fillRect(0, 0, 256, 256);
  g.filter = 'brightness(1.20) contrast(1.12) saturate(1.08)';
  const sx = photoImg.width * 0.23, sy = photoImg.height * 0.015;
  const sw = photoImg.width * 0.48, sh = sw;
  g.drawImage(photoImg, sx, sy, sw, sh, 0, 0, 256, 256);
  g.filter = 'none';
  sharpenCanvas(g, 256, 256, 0.35);
  return c.toDataURL('image/png');
}

// 2. Head Face Texture (512x512): illumination-balanced & sharpened full-front photo projection
function makeHeadTexture() {
  const c = document.createElement('canvas');
  c.width = 512; c.height = 512;
  const g = c.getContext('2d');
  g.fillStyle = SKIN_HEX;
  g.fillRect(0, 0, 512, 512);

  // Subtle ambient face-edge shading for 3D wrap
  const sideGrad = g.createLinearGradient(0, 0, 512, 0);
  sideGrad.addColorStop(0, 'rgba(30,17,12,0.22)');
  sideGrad.addColorStop(0.18, 'rgba(0,0,0,0)');
  sideGrad.addColorStop(0.82, 'rgba(0,0,0,0)');
  sideGrad.addColorStop(1, 'rgba(30,17,12,0.22)');
  g.fillStyle = sideGrad;
  g.fillRect(0, 0, 512, 512);

  // Tight inner face crop (excluding photo ears and white background wall completely!)
  const sx = photoImg.width * 0.366, sy = photoImg.height * 0.060;
  const sw = photoImg.width * 0.204, sh = photoImg.height * 0.150;
  const aspectUV = (0.086 / 0.106); // matches headPart rx / ry
  const photoAspect = sw / sh;
  const destH = 420;
  const destW = Math.min(430, Math.round(destH * (photoAspect / aspectUV)));
  const dx = Math.round((512 - destW) / 2);
  const dy = 52;

  const fc = document.createElement('canvas');
  fc.width = 512; fc.height = 512;
  const fg = fc.getContext('2d');
  fg.imageSmoothingQuality = 'high';
  fg.filter = 'brightness(1.10) contrast(1.12) saturate(1.06)';
  fg.drawImage(photoImg, sx, sy, sw, sh, dx, dy, destW, destH);
  fg.filter = 'none';

  // De-light strong one-sided indoor lamp glare (bright screen-right cheek vs shadowed screen-left cheek)
  const blurC = document.createElement('canvas');
  blurC.width = 512; blurC.height = 512;
  const bg = blurC.getContext('2d');
  bg.filter = 'blur(44px)';
  bg.drawImage(fc, 0, 0);
  bg.filter = 'none';

  const imgD = fg.getImageData(0, 0, 512, 512);
  const lowD = bg.getImageData(0, 0, 512, 512).data;
  const p = imgD.data;
  // Measure channel-wise mean skin color in center face box to cancel red/dark shadow cast on left cheek
  let sumR = 0, sumG = 0, sumB = 0, cntL = 0;
  for (let y = 140; y < 370; y += 4) {
    for (let x = 156; x < 356; x += 4) {
      const i = (y * 512 + x) * 4;
      sumR += lowD[i]; sumG += lowD[i + 1]; sumB += lowD[i + 2];
      cntL++;
    }
  }
  const mR = Math.max(60, sumR / Math.max(1, cntL));
  const mG = Math.max(50, sumG / Math.max(1, cntL));
  const mB = Math.max(45, sumB / Math.max(1, cntL));
  for (let i = 0; i < p.length; i += 4) {
    if (p[i + 3] === 0) continue;
    const lr = lowD[i], lg = lowD[i + 1], lb = lowD[i + 2];
    if (lr + lg + lb > 90) {
      const gR = Math.max(0.78, Math.min(1.24, Math.pow(mR / Math.max(25, lr), 0.62)));
      const gG = Math.max(0.78, Math.min(1.28, Math.pow(mG / Math.max(25, lg), 0.65)));
      const gB = Math.max(0.78, Math.min(1.28, Math.pow(mB / Math.max(25, lb), 0.65)));
      p[i]     = Math.max(0, Math.min(255, Math.round(p[i] * gR)));
      p[i + 1] = Math.max(0, Math.min(255, Math.round(p[i + 1] * gG)));
      p[i + 2] = Math.max(0, Math.min(255, Math.round(p[i + 2] * gB)));
    }
  }
  fg.putImageData(imgD, 0, 0);
  sharpenCanvas(fg, 512, 512, 0.62);

  // Sample the balanced outer-cheek/forehead skin RGB of fc so base skin matches 1:1 with ZERO oval halo
  let sr = 0, sg = 0, sb = 0, sn = 0;
  for (const [px, py] of [[156, 150], [356, 150], [164, 290], [348, 290], [256, 118]]) {
    const idx = (py * 512 + px) * 4;
    sr += p[idx]; sg += p[idx + 1]; sb += p[idx + 2]; sn++;
  }
  const faceSkinHex = '#' + [sr, sg, sb].map(v => Math.max(0, Math.min(255, Math.round(v / sn))).toString(16).padStart(2, '0')).join('');
  g.fillStyle = faceSkinHex;
  g.fillRect(0, 0, 512, 512);
  g.fillStyle = sideGrad;
  g.fillRect(0, 0, 512, 512);

  // Smooth progressive feather on outer cheeks & forehead so features stay razor sharp with ZERO hard edge
  fg.save();
  fg.globalCompositeOperation = 'destination-in';
  fg.translate(256, 260);
  fg.scale(0.92, 1.24);
  const mask = fg.createRadialGradient(0, 0, 74, 0, 0, 158);
  mask.addColorStop(0, 'rgba(0,0,0,1)');
  mask.addColorStop(0.55, 'rgba(0,0,0,0.92)');
  mask.addColorStop(0.80, 'rgba(0,0,0,0.45)');
  mask.addColorStop(1, 'rgba(0,0,0,0)');
  fg.fillStyle = mask;
  fg.beginPath();
  fg.arc(0, 0, 162, 0, Math.PI * 2);
  fg.fill();
  fg.restore();

  g.drawImage(fc, 0, 0);
  return { canvas: c, faceSkinHex };
}

// Woven dark-navy fabric texture with subtle waist seam and box-pleat shading
function makeNavyTexture() {
  const c = document.createElement('canvas');
  c.width = 256; c.height = 512;
  const g = c.getContext('2d');
  g.fillStyle = '#1e2e54';
  g.fillRect(0, 0, 256, 512);
  // Subtle box-pleat shadows matching 14 pleats around skirt (stronger at front & lower hem)
  for (let x = 0; x < 256; x++) {
    const wave = Math.sin((x / 256) * Math.PI * 2 * 7);
    const shade = wave * 10;
    const gr = g.createLinearGradient(x, 0, x, 512);
    gr.addColorStop(0.0, 'rgba(0,0,0,' + Math.max(0, -shade * 0.018).toFixed(3) + ')');
    gr.addColorStop(0.55, 'rgba(255,255,255,' + Math.max(0, shade * 0.006).toFixed(3) + ')');
    gr.addColorStop(0.75, 'rgba(0,0,0,0)');
    gr.addColorStop(1.0, 'rgba(0,0,0,0)');
    g.fillStyle = gr;
    g.fillRect(x, 0, 1, 512);
  }
  // Waist seam band around v ~ 0.72 (upper torso meets pleated skirt)
  g.fillStyle = 'rgba(8,12,28,0.45)';
  g.fillRect(0, 354, 256, 5);
  g.fillStyle = 'rgba(130,155,210,0.14)';
  g.fillRect(0, 359, 256, 2);
  return c;
}

// 3. Parse XBOT skeleton cleanly
const draco = new DRACOLoader().setDecoderPath('https://cdn.jsdelivr.net/npm/three@0.160.0/examples/jsm/libs/draco/gltf/');
const xbotBin = Uint8Array.from(atob(window.XBOT_B64), c => c.charCodeAt(0)).buffer;
const xbot = await new Promise((res, rej) => new GLTFLoader().setDRACOLoader(draco).parse(xbotBin, '', res, rej));
xbot.scene.updateMatrixWorld(true);

const bonesByName = {};
const boneList = [];
xbot.scene.traverse(o => {
  if (o.isBone) {
    const short = o.name.replace(/^mixamorig:?/, '');
    bonesByName[short] = o;
    boneList.push(o);
  }
});
const oldMeshes = [];
xbot.scene.traverse(o => { if (o !== xbot.scene && (o.isMesh || o.isSkinnedMesh)) oldMeshes.push(o); });
for (const m of oldMeshes) m.parent?.remove(m);

const J = n => { const p = new THREE.Vector3(); bonesByName[n].getWorldPosition(p); return p; };
const BIDX = n => boneList.indexOf(bonesByName[n]);

class PartBuilder {
  constructor() {
    this.pos = []; this.uv = []; this.si = []; this.sw = []; this.idx = [];
  }
  addVert(x, y, z, u, v, weights) {
    const vi = this.pos.length / 3;
    this.pos.push(x, y, z);
    this.uv.push(u, v);
    const entries = Object.entries(weights).filter(([, w]) => w > 1e-4).sort((a, b) => b[1] - a[1]).slice(0, 4);
    let sum = entries.reduce((s, [, w]) => s + w, 0) || 1;
    const ids = [0, 0, 0, 0], ws = [0, 0, 0, 0];
    entries.forEach(([bn, w], k) => { ids[k] = BIDX(bn); ws[k] = w / sum; });
    this.si.push(...ids);
    this.sw.push(...ws);
    return vi;
  }
  addTri(a, b, c) { this.idx.push(a, b, c); }
  addQuad(a, b, c, d) { this.idx.push(a, b, c, a, c, d); }

  addLoft(rings, weightFn, closedEnds = false, uScale = 1, vScale = 1) {
    const R = rings.length, S = rings[0].length;
    const base = [];
    for (let r = 0; r < R; r++) {
      const row = [];
      const v = (r / (R - 1)) * vScale;
      for (let s = 0; s < S; s++) {
        const [x, y, z] = rings[r][s];
        const u = (s / S) * uScale;
        row.push(this.addVert(x, y, z, u, v, typeof weightFn === 'function' ? weightFn(x, y, z, r, s) : weightFn));
      }
      base.push(row);
    }
    for (let r = 0; r < R - 1; r++) {
      for (let s = 0; s < S; s++) {
        const sn = (s + 1) % S;
        this.addQuad(base[r][s], base[r][sn], base[r + 1][sn], base[r + 1][s]);
      }
    }
    if (closedEnds) {
      const c0 = rings[0].reduce((a, p) => [a[0]+p[0]/S, a[1]+p[1]/S, a[2]+p[2]/S], [0,0,0]);
      const i0 = this.addVert(c0[0], c0[1], c0[2], 0.5, 0, typeof weightFn === 'function' ? weightFn(...c0, 0, 0) : weightFn);
      for (let s = 0; s < S; s++) this.addTri(i0, base[0][(s+1)%S], base[0][s]);
      const c1 = rings[R-1].reduce((a, p) => [a[0]+p[0]/S, a[1]+p[1]/S, a[2]+p[2]/S], [0,0,0]);
      const i1 = this.addVert(c1[0], c1[1], c1[2], 0.5, 1, typeof weightFn === 'function' ? weightFn(...c1, R-1, 0) : weightFn);
      for (let s = 0; s < S; s++) this.addTri(i1, base[R-1][s], base[R-1][(s+1)%S]);
    }
  }

  addCapsule(p0, p1, r0, r1, weightFn, sides = 16, flatZ = 1.0, cap = true) {
    const a = new THREE.Vector3(...p0), b = new THREE.Vector3(...p1);
    const dir = b.clone().sub(a).normalize();
    const ref = Math.abs(dir.y) < 0.9 ? new THREE.Vector3(0, 1, 0) : new THREE.Vector3(0, 0, 1);
    const uAx = new THREE.Vector3().crossVectors(dir, ref).normalize();
    const vAx = new THREE.Vector3().crossVectors(dir, uAx).normalize();
    const rings = [];
    const steps = 5;
    for (let i = 0; i <= steps; i++) {
      const t = i / steps;
      const c = a.clone().lerp(b, t);
      const r = r0 + (r1 - r0) * t;
      const ring = [];
      for (let s = 0; s < sides; s++) {
        const ang = (s / sides) * Math.PI * 2;
        const p = c.clone().addScaledVector(uAx, Math.cos(ang) * r).addScaledVector(vAx, Math.sin(ang) * r * flatZ);
        ring.push([p.x, p.y, p.z]);
      }
      rings.push(ring);
    }
    this.addLoft(rings, weightFn, cap);
  }

  addEllipsoid(cx, cy, cz, rx, ry, rz, weightFn, uSeg = 18, vSeg = 12) {
    const rings = [];
    for (let j = 0; j <= vSeg; j++) {
      const phi = (j / vSeg) * Math.PI;
      const ring = [];
      for (let i = 0; i < uSeg; i++) {
        const th = (i / uSeg) * Math.PI * 2;
        const x = cx + Math.sin(phi) * Math.sin(th) * rx;
        const y = cy - Math.cos(phi) * ry;
        const z = cz + Math.sin(phi) * Math.cos(th) * rz;
        ring.push([x, y, z]);
      }
      rings.push(ring);
    }
    this.addLoft(rings, weightFn, false);
  }

  toGeometry() {
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.Float32BufferAttribute(this.pos, 3));
    geo.setAttribute('uv', new THREE.Float32BufferAttribute(this.uv, 2));
    geo.setAttribute('skinIndex', new THREE.Uint16BufferAttribute(this.si, 4));
    geo.setAttribute('skinWeight', new THREE.Float32BufferAttribute(this.sw, 4));
    geo.setIndex(this.idx);
    geo.computeVertexNormals();
    return geo;
  }
}

const smooth01 = t => { t = Math.max(0, Math.min(1, t)); return t * t * (3 - 2 * t); };

// ---------------- 1. Head (Photo-projected contoured face with fuller jaw matching Kishan)
const headPart = new PartBuilder();
{
  const cx = 0, cy = 1.628, cz = 0.008;
  const rx = 0.086, ry = 0.106, rz = 0.094;
  const uSeg = 48, vSeg = 32;
  const grid = [];
  for (let j = 0; j <= vSeg; j++) {
    const phi = (j / vSeg) * Math.PI;
    const row = [];
    for (let i = 0; i <= uSeg; i++) {
      const th = ((i / uSeg) - 0.5) * Math.PI * 2;
      const sp = Math.sin(phi), cp = -Math.cos(phi);
      const st = Math.sin(th), ct = Math.cos(th);
      const jaw = cp < 0 ? 1 + 0.14 * Math.max(0, -cp) * (1 - Math.abs(cp)) : 1;
      let x = cx + sp * st * rx * jaw;
      let y = cy + cp * ry;
      let z = cz + sp * ct * rz;
      if (ct > 0.22) {
        const front = Math.pow(ct, 1.45);
        const nx = Math.exp(-Math.pow(x / 0.017, 2));
        const ny = Math.exp(-Math.pow((y - 1.630) / 0.026, 2));
        const noseTip = Math.exp(-Math.pow((y - 1.618) / 0.012, 2));
        z += front * (0.013 * nx * ny + 0.007 * nx * noseTip);
        const brow = Math.exp(-Math.pow((y - 1.662) / 0.014, 2)) * Math.exp(-Math.pow(x / 0.056, 2));
        z += front * 0.005 * brow;
        const eyeL = Math.exp(-Math.pow((Math.abs(x) - 0.031) / 0.014, 2)) * Math.exp(-Math.pow((y - 1.644) / 0.011, 2));
        z -= front * 0.004 * eyeL;
        const chin = Math.exp(-Math.pow((y - 1.552) / 0.018, 2)) * Math.exp(-Math.pow(x / 0.028, 2));
        z += front * 0.006 * chin;
      }
      // Map front face across wide natural hemisphere (low halo/egg distortion)
      const u = ct > -0.05 ? 0.5 + (x / (2 * rx * 1.04)) : (x >= 0 ? 0.96 : 0.04);
      const v = ct > -0.15 ? 0.50 + ((y - 1.624) / (2 * ry * 1.02)) : 0.50;
      row.push(headPart.addVert(x, y, z, Math.max(0.02, Math.min(0.98, u)), Math.max(0.02, Math.min(0.98, v)), { Head: 1 }));
    }
    grid.push(row);
  }
  for (let j = 0; j < vSeg; j++) {
    for (let i = 0; i < uSeg; i++) {
      headPart.addQuad(grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]);
    }
  }
}

// ---------------- 2. Sculpted Short Cropped Hair Cap (lower hairline matching forehead & temples)
const hairPart = new PartBuilder();
{
  const cx = 0, cy = 1.628, cz = 0.002;
  const rx = 0.089, ry = 0.114, rz = 0.098;
  const uSeg = 44, vSeg = 18;
  const rings = [];
  for (let j = 0; j <= vSeg; j++) {
    const f = j / vSeg;
    const ring = [];
    for (let i = 0; i < uSeg; i++) {
      const th = ((i / uSeg) - 0.5) * Math.PI * 2;
      const ct = Math.cos(th), absSin = Math.abs(Math.sin(th));
      const edgeY = ct > 0.28 ? 1.668 - 0.020 * Math.pow(absSin, 2.0) : (ct > -0.2 ? 1.620 : 1.590);
      const topY = cy + ry;
      const y = edgeY + (topY - edgeY) * Math.pow(Math.sin(f * Math.PI * 0.5), 0.78);
      const tNorm = Math.max(-1, Math.min(1, (y - cy) / ry));
      // Slight squared crown profile matching his short crop in the photo
      const horiz = Math.pow(Math.max(0.01, 1 - Math.pow(Math.max(0, tNorm), 2.3)), 0.45);
      const proud = (j === 0) ? 0.96 : 1.0;
      ring.push([cx + Math.sin(th) * rx * horiz * proud, y, cz + Math.cos(th) * rz * horiz * proud]);
    }
    rings.push(ring);
  }
  hairPart.addLoft(rings, { Head: 1 }, true);
}

// ---------------- 3. Skin Parts: Neck, Ears, Bare Arms, 5-Finger Hands, Legs & Bare Feet
const skinPart = new PartBuilder();
{
  const NK = J('Neck'), HD = J('Head');
  // Smooth neck (tucked cleanly into collar, no protruding cone)
  skinPart.addCapsule([0, NK.y - 0.06, NK.z + 0.014], [0, HD.y - 0.015, HD.z + 0.01], 0.048, 0.047,
    (x, y) => y < NK.y + 0.03 ? { Spine2: 0.4, Neck: 0.6 } : { Neck: 0.4, Head: 0.6 }, 18);
  // Ears
  for (const sx of [-1, 1]) {
    skinPart.addEllipsoid(sx * 0.083, 1.632, -0.002, 0.012, 0.025, 0.017, { Head: 1 }, 12, 8);
  }

  for (const sd of ['Left', 'Right']) {
    const sx = sd === 'Left' ? 1 : -1;
    const A = J(sd + 'Arm'), F = J(sd + 'ForeArm'), W = J(sd + 'Hand');
    const sleeveEnd = A.clone().lerp(F, 0.44);
    // Upper arm emerging from inside short sleeve -> elbow
    skinPart.addCapsule([sleeveEnd.x, sleeveEnd.y, sleeveEnd.z], [F.x, F.y, F.z], 0.044, 0.040,
      (x) => Math.abs(x) > Math.abs(F.x) - 0.03 ? { [sd + 'Arm']: 0.5, [sd + 'ForeArm']: 0.5 } : { [sd + 'Arm']: 1 }, 16);
    // Bare forearm -> wrist (extend slightly into palm so no wrist gap!)
    const Wext = W.clone().add(new THREE.Vector3(sx * 0.018, 0, 0));
    skinPart.addCapsule([F.x, F.y, F.z], [Wext.x, Wext.y, Wext.z], 0.041, 0.031,
      (x) => {
        const t = Math.abs(x - F.x) / Math.abs(Wext.x - F.x);
        return t < 0.12 ? { [sd + 'Arm']: 0.25, [sd + 'ForeArm']: 0.75 } : t > 0.86 ? { [sd + 'ForeArm']: 0.35, [sd + 'Hand']: 0.65 } : { [sd + 'ForeArm']: 1 };
      }, 16);
    // Palm
    const palmMid = W.clone().lerp(J(sd + 'HandMiddle1'), 0.55);
    skinPart.addEllipsoid(palmMid.x, palmMid.y - 0.003, palmMid.z - 0.003, 0.045, 0.017, 0.040, { [sd + 'Hand']: 1 }, 14, 10);
    // 5 fingers
    const fingers = [
      ['Thumb1', 'Thumb2', 'Thumb3', 'Thumb4', 0.0115, 0.0085],
      ['Index1', 'Index2', 'Index3', 'Index4', 0.0098, 0.0072],
      ['Middle1', 'Middle2', 'Middle3', 'Middle4', 0.0102, 0.0075],
      ['Ring1', 'Ring2', 'Ring3', 'Ring4', 0.0092, 0.0070],
      ['Pinky1', 'Pinky2', 'Pinky3', 'Pinky4', 0.0082, 0.0062],
    ];
    for (const [b1, b2, b3, b4, rA, rB] of fingers) {
      const p1 = J(sd + 'Hand' + b1), p2 = J(sd + 'Hand' + b2), p3 = J(sd + 'Hand' + b3), p4 = J(sd + 'Hand' + b4);
      skinPart.addCapsule([p1.x, p1.y, p1.z], [p2.x, p2.y, p2.z], rA, (rA + rB) * 0.5, { [sd + 'Hand' + b1]: 1 }, 8);
      skinPart.addCapsule([p2.x, p2.y, p2.z], [p3.x, p3.y, p3.z], (rA + rB) * 0.5, rB * 1.05, { [sd + 'Hand' + b2]: 1 }, 8);
      skinPart.addCapsule([p3.x, p3.y, p3.z], [p4.x, p4.y, p4.z], rB * 1.05, rB * 0.85, { [sd + 'Hand' + b3]: 1 }, 8);
    }

    // Bare legs (slimmer inner thighs so never pokes through skirt; bare shins & bare feet below skirt)
    const U = J(sd + 'UpLeg'), K = J(sd + 'Leg'), FT = J(sd + 'Foot'), TB = J(sd + 'ToeBase'), TE = J(sd + 'Toe_End');
    skinPart.addCapsule([U.x, U.y, U.z], [K.x, K.y, K.z], 0.056, 0.048,
      (x, y) => y > U.y - 0.06 ? { Hips: 0.4, [sd + 'UpLeg']: 0.6 } : y < K.y + 0.05 ? { [sd + 'UpLeg']: 0.6, [sd + 'Leg']: 0.4 } : { [sd + 'UpLeg']: 1 }, 14);
    skinPart.addCapsule([K.x, K.y, K.z], [FT.x, FT.y, FT.z], 0.050, 0.035,
      (x, y) => y > K.y - 0.04 ? { [sd + 'UpLeg']: 0.35, [sd + 'Leg']: 0.65 } : y < FT.y + 0.04 ? { [sd + 'Leg']: 0.55, [sd + 'Foot']: 0.45 } : { [sd + 'Leg']: 1 }, 16);
    // Smooth bare foot (ankle -> heel -> instep -> rounded forefoot)
    const fRings = [
      [0, 0.068, -0.025, 0.034, 0.040],
      [0, 0.040, -0.015, 0.036, 0.046],
      [0, 0.028,  0.025, 0.037, 0.050],
      [0, 0.022,  0.075, 0.041, 0.048],
      [0, 0.016,  0.128, 0.040, 0.032],
    ];
    const footRings = [];
    for (const [ox, cyF, czF, rX, rY] of fRings) {
      const ring = [];
      for (let s = 0; s < 16; s++) {
        const ang = (s / 16) * Math.PI * 2;
        const py = Math.max(0.002, cyF + Math.sin(ang) * rY * (Math.sin(ang) < 0 ? 0.55 : 1.0));
        ring.push([FT.x + ox + Math.cos(ang) * rX, py, czF + Math.sin(ang) * 0.006]);
      }
      footRings.push(ring);
    }
    skinPart.addLoft(footRings, (x, y, z) => z < 0.04 ? { [sd + 'Foot']: 0.85, [sd + 'ToeBase']: 0.15 } : { [sd + 'Foot']: 0.3, [sd + 'ToeBase']: 0.7 }, true);
    // 5 subtle toes on the bare forefoot
    const toeSpecs = [
      [-0.025, 0.132, 0.011, 0.022], // big toe (medially)
      [-0.008, 0.135, 0.008, 0.021],
      [ 0.007, 0.133, 0.007, 0.019],
      [ 0.021, 0.128, 0.006, 0.017],
      [ 0.033, 0.120, 0.005, 0.014],
    ];
    for (const [tox, toz, tr, tlen] of toeSpecs) {
      const mx = FT.x + (sd === 'Left' ? -tox : tox);
      skinPart.addCapsule([mx, 0.012, toz], [mx, 0.010, toz + tlen], tr, tr * 0.75, { [sd + 'ToeBase']: 1 }, 8);
    }
  }
}

// ---------------- 4. White Collared Short-Sleeve Shirt (sleek natural fit)
const shirtPart = new PartBuilder();
{
  const torsoW = (x, y) => {
    if (y < 1.15) return { Hips: 0.4, Spine: 0.6 };
    if (y < 1.25) return { Spine: 0.5, Spine1: 0.5 };
    if (y < 1.35) return { Spine1: 0.4, Spine2: 0.6 };
    if (Math.abs(x) > 0.125) return { Spine2: 0.45, [x > 0 ? 'LeftShoulder' : 'RightShoulder']: 0.55 };
    return { Spine2: 1 };
  };
  const levels = [
    [1.16, 0.142, 0.096, 0.008],
    [1.25, 0.152, 0.102, 0.004],
    [1.34, 0.160, 0.100, -0.004],
    [1.42, 0.152, 0.088, -0.014],
    [1.46, 0.105, 0.068, -0.022],
  ];
  const rings = [];
  for (const [y, rx, rz, cz] of levels) {
    const ring = [];
    for (let s = 0; s < 28; s++) {
      const th = (s / 28) * Math.PI * 2;
      // Dip slightly at front throat center to show open collar V
      const frontV = (y > 1.38 && Math.cos(th) > 0.75) ? -0.025 * Math.cos(th) : 0;
      ring.push([Math.sin(th) * rx, y + frontV, cz + Math.cos(th) * rz]);
    }
    rings.push(ring);
  }
  shirtPart.addLoft(rings, torsoW, true);

  // Crisp folded open-collar points on Left & Right of neck
  for (const sd of [-1, 1]) {
    const cRings = [];
    for (let j = 0; j <= 4; j++) {
      const f = j / 4;
      const ring = [];
      for (let s = 0; s < 10; s++) {
        const ang = (s / 10) * Math.PI * 2;
        const cx = sd * (0.044 + 0.032 * f);
        const cy = 1.488 - 0.068 * f;
        const cz = -0.020 + 0.064 * f;
        ring.push([cx + Math.cos(ang) * 0.016, cy + Math.sin(ang) * 0.008, cz + Math.sin(ang) * 0.012]);
      }
      cRings.push(ring);
    }
    shirtPart.addLoft(cRings, { Spine2: 0.65, Neck: 0.35 }, true);
  }

  // Natural contoured short sleeves tucked cleanly into shoulder
  for (const sd of ['Left', 'Right']) {
    const sx = sd === 'Left' ? 1 : -1;
    const A = J(sd + 'Arm');
    const pts = [
      [A.x - sx * 0.055, A.y - 0.014, A.z, 0.015, 0.015],
      [A.x - sx * 0.030, A.y - 0.008, A.z, 0.056, 0.054],
      [A.x + sx * 0.005, A.y - 0.005, A.z, 0.061, 0.058],
      [A.x + sx * 0.055, A.y - 0.005, A.z, 0.058, 0.056],
      [A.x + sx * 0.130, A.y - 0.007, A.z, 0.055, 0.053],
      [A.x + sx * 0.140, A.y - 0.007, A.z, 0.042, 0.042],
    ];
    const sRings = [];
    for (const [cx, cy, cz, ry, rz] of pts) {
      const ring = [];
      for (let s = 0; s < 18; s++) {
        const ang = (s / 18) * Math.PI * 2;
        ring.push([cx, cy + Math.cos(ang) * ry, cz + Math.sin(ang) * rz]);
      }
      sRings.push(ring);
    }
    shirtPart.addLoft(sRings, (x) => Math.abs(x) < 0.155 ? { Spine2: 0.35, [sd + 'Shoulder']: 0.45, [sd + 'Arm']: 0.2 } : { [sd + 'Arm']: 1 }, false);
  }
}

// ---------------- 5. Dark Navy Blue Square-Neck Pinafore Dress & Open Pleated Skirt
const navyPart = new PartBuilder();
{
  const dressW = (x, y) => {
    if (y >= 1.24) return { Spine1: 0.35, Spine2: 0.65 };
    if (y >= 1.12) return { Spine: 0.5, Spine1: 0.5 };
    if (y >= 0.98) return { Hips: 0.55, Spine: 0.45 };
    const legBlend = smooth01((0.98 - y) / 0.34);
    const side = smooth01((Math.abs(x) - 0.012) / 0.065);
    const legName = x >= 0 ? 'Left' : 'Right';
    const upW = legBlend * side * (y > 0.52 ? 0.74 : 0.35);
    const loW = legBlend * side * (y <= 0.52 ? 0.52 : 0.12);
    const hipW = Math.max(0.16, 1 - upW - loW);
    return { Hips: hipW, [legName + 'UpLeg']: upW, [legName + 'Leg']: loW };
  };

  // Open skirt bottom (inner hem fold -> outer hem -> waist -> square neckline!)
  const levels = [
    [0.30, 0.220, 0.168, 0.014, 0.014], // inner hem lip (no flat dark bottom cap!)
    [0.28, 0.242, 0.184, 0.014, 0.018], // outer skirt hem
    [0.42, 0.226, 0.170, 0.015, 0.017],
    [0.58, 0.206, 0.154, 0.016, 0.015],
    [0.74, 0.188, 0.138, 0.018, 0.013],
    [0.88, 0.170, 0.122, 0.020, 0.008],
    [0.98, 0.154, 0.110, 0.021, 0.003], // fitted waist
    [1.08, 0.158, 0.112, 0.017, 0.001],
    [1.18, 0.164, 0.114, 0.010, 0.0],
    [1.26, 0.165, 0.112, 0.004, 0.0],   // square neckline across chest
  ];
  const S = 48, rings = [];
  for (const [y, rx, rz, cz, amp] of levels) {
    const ring = [];
    for (let s = 0; s < S; s++) {
      const th = (s / S) * Math.PI * 2;
      const frontBoost = Math.cos(th) > 0.45 ? 1.85 : 0.75;
      const pleat = amp * frontBoost * Math.cos(th * 14);
      ring.push([Math.sin(th) * rx * (1 + pleat), y, cz + Math.cos(th) * rz * (1 + pleat)]);
    }
    rings.push(ring);
  }
  navyPart.addLoft(rings, dressW, false);

  // Two bold wide navy shoulder straps sitting cleanly OUTSIDE the white shirt
  for (const sx of [-1, 1]) {
    const sd = sx > 0 ? 'Left' : 'Right';
    const strapPts = [
      [sx * 0.104, 1.245, 0.106],
      [sx * 0.108, 1.345, 0.094],
      [sx * 0.105, 1.438, 0.050],
      [sx * 0.102, 1.468, -0.015],
      [sx * 0.100, 1.435, -0.072],
      [sx * 0.102, 1.345, -0.102],
      [sx * 0.102, 1.245, -0.100],
    ];
    const strapW = (x, y) => y > 1.36 ? { Spine2: 0.72, [sd + 'Shoulder']: 0.28 } : { Spine1: 0.3, Spine2: 0.7 };
    const sRings = [];
    for (let j = 0; j < strapPts.length; j++) {
      const p = strapPts[j];
      const pPrev = strapPts[Math.max(0, j - 1)], pNext = strapPts[Math.min(strapPts.length - 1, j + 1)];
      const tang = new THREE.Vector3(pNext[0] - pPrev[0], pNext[1] - pPrev[1], pNext[2] - pPrev[2]).normalize();
      const side = new THREE.Vector3(1, 0, 0);
      const norm = new THREE.Vector3().crossVectors(side, tang).normalize();
      const ring = [];
      for (let s = 0; s < 12; s++) {
        const ang = (s / 12) * Math.PI * 2;
        const pt = new THREE.Vector3(...p).addScaledVector(side, Math.cos(ang) * 0.036).addScaledVector(norm, Math.sin(ang) * 0.015);
        ring.push([pt.x, pt.y, pt.z]);
      }
      sRings.push(ring);
    }
    navyPart.addLoft(sRings, strapW, true);
  }
}

// ---------------- Assemble & Export
const { canvas: faceCanvas, faceSkinHex } = makeHeadTexture();
const faceTex = new THREE.CanvasTexture(faceCanvas);
faceTex.colorSpace = THREE.SRGBColorSpace;
faceTex.flipY = true;

const matFace = new THREE.MeshStandardMaterial({
  name: 'kishan_face',
  map: faceTex,
  color: new THREE.Color('#c8c8c8'),
  emissive: new THREE.Color('#ffffff'),
  emissiveMap: faceTex,
  emissiveIntensity: 0.36,
  roughness: 0.96,
  metalness: 0.0,
});
const matHair = new THREE.MeshStandardMaterial({
  name: 'kishan_hair',
  color: new THREE.Color('#141214'),
  roughness: 0.94,
  metalness: 0.0,
});
const matSkin = new THREE.MeshStandardMaterial({
  name: 'kishan_skin',
  color: new THREE.Color(faceSkinHex),
  roughness: 0.86,
  metalness: 0.0,
});
const matShirt = new THREE.MeshStandardMaterial({
  name: 'kishan_shirt',
  color: new THREE.Color('#eceff4'),
  roughness: 0.88,
  metalness: 0.0,
  side: THREE.DoubleSide,
});
const matNavy = new THREE.MeshStandardMaterial({
  name: 'kishan_navy',
  color: new THREE.Color('#1f2f52'),
  roughness: 0.86,
  metalness: 0.0,
  side: THREE.DoubleSide,
});

const skeleton = new THREE.Skeleton(boneList);
skeleton.calculateInverses();

function makeSkinned(name, builder, mat) {
  const mesh = new THREE.SkinnedMesh(builder.toGeometry(), mat);
  mesh.name = name;
  mesh.bind(skeleton, new THREE.Matrix4());
  return mesh;
}

const hipsParent = bonesByName.Hips.parent || xbot.scene;
hipsParent.add(makeSkinned('KishanHead', headPart, matFace));
hipsParent.add(makeSkinned('KishanHair', hairPart, matHair));
hipsParent.add(makeSkinned('KishanSkin', skinPart, matSkin));
hipsParent.add(makeSkinned('KishanShirt', shirtPart, matShirt));
hipsParent.add(makeSkinned('KishanNavy', navyPart, matNavy));

const exporter = new GLTFExporter();
const glbBuffer = await new Promise((res, rej) => exporter.parse(xbot.scene, res, rej, { binary: true }));
const glbBytes = new Uint8Array(glbBuffer);
let glbBin = '';
for (let i = 0; i < glbBytes.length; i += 8192) {
  glbBin += String.fromCharCode(...glbBytes.subarray(i, i + 8192));
}

window.__exportResult = {
  skinHex: SKIN_HEX,
  glbB64: btoa(glbBin),
  portraitDataUrl: makePortrait(),
  faceDataUrl: faceCanvas.toDataURL('image/png'),
  meta: {
    full: true,
    own: true,
    preserveMaterials: true,
    eyeA: [-0.031, 1.644, 0.090],
    eyeB: [0.031, 1.644, 0.090],
    mouth: [0.0, 1.588, 0.094],
  },
};
</script></body></html>`;

const server = http.createServer((req, res) => {
  const u = new URL(req.url, 'http://127.0.0.1');
  if (u.pathname === '/build.html') { res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' }); return res.end(builderHtml); }
  const full = path.resolve(ROOT, decodeURIComponent(u.pathname.slice(1)));
  if (!full.startsWith(ROOT) || !fs.existsSync(full) || fs.statSync(full).isDirectory()) { res.writeHead(404); return res.end('404'); }
  res.writeHead(200, { 'Content-Type': full.endsWith('.js') ? 'application/javascript' : 'application/octet-stream' });
  fs.createReadStream(full).pipe(res);
});
await new Promise(r => server.listen(0, '127.0.0.1', r));
const dir = fs.mkdtempSync(path.join(process.env.TEMP || 'C:\\Windows\\Temp', 'qcs-buildk-'));
const ch = spawn(CHROME, ['--remote-debugging-port=9257', `--user-data-dir=${dir}`, '--headless=new', '--no-first-run', 'about:blank'], { stdio: 'ignore' });
let ver; for (let i = 0; i < 40; i++) { try { ver = await (await fetch('http://127.0.0.1:9257/json/version')).json(); break; } catch {} await new Promise(r => setTimeout(r, 150)); }
const cdp = async u => { const w = new WebSocket(u); await new Promise(r => w.addEventListener('open', r, { once: true })); let id = 0, p = new Map(); w.addEventListener('message', e => { const m = JSON.parse(e.data); if (m.id && p.has(m.id)) { p.get(m.id)(m.result); p.delete(m.id); } }); return { w, call: (mt, pr = {}) => new Promise(r => { const i = ++id; p.set(i, r); w.send(JSON.stringify({ id: i, method: mt, params: pr })); }) }; };
const b = await cdp(ver.webSocketDebuggerUrl);
const { targetId } = await b.call('Target.createTarget', { url: `http://127.0.0.1:${server.address().port}/build.html` });
const ts = await (await fetch('http://127.0.0.1:9257/json/list')).json();
const pg = await cdp(ts.find(x => x.id === targetId).webSocketDebuggerUrl);
await pg.call('Runtime.enable');
pg.w.addEventListener('message', e => {
  const m = JSON.parse(e.data);
  if (m.method === 'Runtime.exceptionThrown') console.error('EX:', JSON.stringify(m.params.exceptionDetails));
});
for (let i = 0; i < 80; i++) {
  const r = await pg.call('Runtime.evaluate', { expression: '!!window.__exportResult', returnByValue: true });
  if (r.result?.value) break;
  await new Promise(r => setTimeout(r, 200));
}
const out = await pg.call('Runtime.evaluate', { expression: 'window.__exportResult', returnByValue: true });
const res = out.result.value;
if (!res) throw new Error('Export failed');

fs.writeFileSync(path.join(ROOT, 'models', 'kishan.glb'), Buffer.from(res.glbB64, 'base64'));
fs.writeFileSync(path.join(ROOT, 'models', 'kishan-portrait.png'), Buffer.from(res.portraitDataUrl.split(',')[1], 'base64'));
fs.writeFileSync(path.join(ROOT, 'models', 'kishan_meta.json'), JSON.stringify(res.meta, null, 2));
fs.writeFileSync(path.join(SCRATCH, 'kishan_headtex.png'), Buffer.from(res.faceDataUrl.split(',')[1], 'base64'));
console.log('Sampled skin:', res.skinHex, 'GLB bytes:', fs.statSync(path.join(ROOT, 'models', 'kishan.glb')).size);

ch.kill(); server.close();
try { fs.rmSync(dir, { recursive: true, force: true }); } catch {}
