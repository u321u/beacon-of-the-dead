// Post-build asset compression for the shipped game (run after `vite build`, works on dist/ only; sources untouched).
// Quality first (no visible change, checked with before/after screenshots of every map):
//   GLBs     geometry -> EXT_meshopt_compression, FILTER mode (decodes back to plain float attributes, so game code
//            that reads geometry or merges meshes sees what it saw before);
//            embedded textures -> WebP: normal maps near-lossless, colour / data maps quality 92 (visually identical,
//            far smaller than the PNGs the exporters wrote). --ktx2: colour / data maps as KTX2 ETC1S instead (smaller
//            in GPU memory, but ETC1S blocking can show: off by default).
//   PBR sets tiling JPGs stay as they are (already compact; decoded off the main thread). --ktx2-pbr converts them.
//   manifest dist/compressed.json tells the game what exists (the dev server has none: plain files are used)
// usage: node tools/compress_assets.mjs [distDir] [--only substring] [--ktx2] [--ktx2-pbr] [--skip-glb]
import fs from 'node:fs'; import path from 'node:path'; import os from 'node:os';
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS, EXTMeshoptCompression } from '@gltf-transform/extensions';
import { dedup, prune, textureCompress } from '@gltf-transform/functions';
import { MeshoptEncoder, MeshoptDecoder } from 'meshoptimizer';
import { ktx2 } from 'ktx2-encoder/gltf-transform';
import { encodeToKTX2 } from 'ktx2-encoder';
import sharp from 'sharp';

const DIST = path.resolve(process.argv[2] && !process.argv[2].startsWith('--') ? process.argv[2] : 'dist');
const only = process.argv.includes('--only') ? process.argv[process.argv.indexOf('--only') + 1] : null;
const imageDecoder = async (buf) => { const { data, info } = await sharp(buf).ensureAlpha().raw().toBuffer({ resolveWithObject: true }); return { data: new Uint8Array(data), width: info.width, height: info.height }; };
const COLOR = { isUASTC: false, qualityLevel: 180, compressionLevel: 2, generateMipmap: true, isPerceptual: true, isSetKTX2SRGBTransferFunc: true, imageDecoder };
const DATA = { isUASTC: false, qualityLevel: 200, compressionLevel: 2, generateMipmap: true, isPerceptual: false, isSetKTX2SRGBTransferFunc: false, imageDecoder };
const NORMAL = { isUASTC: true, isNormalMap: true, uastcLDRQualityLevel: 1, needSupercompression: true, generateMipmap: true, isPerceptual: false, imageDecoder };

await MeshoptEncoder.ready; await MeshoptDecoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.encoder': MeshoptEncoder, 'meshopt.decoder': MeshoptDecoder });
const walk = (d) => fs.readdirSync(d, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? walk(path.join(d, e.name)) : [path.join(d, e.name)]));
const kb = (n) => Math.round(n / 1024);
let before = 0, after = 0; const t0 = Date.now();

// ---- GLBs (one at a time: memory stays low) ----
for (const f of process.argv.includes('--skip-glb') ? [] : walk(path.join(DIST, 'models')).filter((f) => f.endsWith('.glb') && (!only || f.includes(only)))) {
  const s0 = fs.statSync(f).size; before += s0;
  try {
    const doc = await io.read(f);
    // the game picks materials by name and gives these meshes its own textures: keep same-looking materials apart, and keep UVs and empty anchor nodes
    const T = [dedup({ keepUniqueNames: true }), prune({ keepAttributes: true, keepLeaves: true }), textureCompress({ encoder: sharp, targetFormat: 'webp', slots: /normalTexture/, nearLossless: true, effort: 80 })];
    if (process.argv.includes('--ktx2')) T.push(ktx2({ ...COLOR, slots: /baseColorTexture|emissiveTexture|diffuseTexture/ }), ktx2({ ...DATA, slots: /metallicRoughnessTexture|occlusionTexture|specular/ }));
    T.push(textureCompress({ encoder: sharp, targetFormat: 'webp', quality: 92, effort: 80 }));   // everything not yet converted
    await doc.transform(...T);
    doc.createExtension(EXTMeshoptCompression).setRequired(true).setEncoderOptions({ method: EXTMeshoptCompression.EncoderMethod.FILTER });
    fs.writeFileSync(f, await io.writeBinary(doc));
  } catch (e) { console.warn('  kept as is:', path.relative(DIST, f), e.message); }
  const s1 = fs.statSync(f).size; after += s1;
  console.log(`${path.relative(DIST, f).padEnd(44)} ${String(kb(s0)).padStart(6)} KB -> ${String(kb(s1)).padStart(6)} KB`);
}
// ---- tiling PBR sets ----
const pbr = [];
const pbrDir = path.join(DIST, 'textures', 'pbr');
if (fs.existsSync(pbrDir) && process.argv.includes('--ktx2-pbr')) for (const f of walk(pbrDir).filter((f) => /\.(jpg|png)$/.test(f))) {
  const kind = path.basename(f).replace(/\.\w+$/, ''); const opt = kind === 'col' || kind === 'grey' ? COLOR : kind === 'nrm' ? NORMAL : DATA;
  const out = f.replace(/\.\w+$/, '.ktx2'); const s0 = fs.statSync(f).size; before += s0;
  const data = await encodeToKTX2(new Uint8Array(fs.readFileSync(f)), opt); fs.writeFileSync(out, data); after += data.byteLength;
  pbr.push(path.relative(pbrDir, out).split(path.sep).join('/'));
  console.log(`${path.relative(DIST, f).padEnd(44)} ${String(kb(s0)).padStart(6)} KB -> ${String(kb(data.byteLength)).padStart(6)} KB ktx2`);
}
// ---- transcoder + manifest ----
const BASIS = path.join('node_modules', 'three', 'examples', 'jsm', 'libs', 'basis');
fs.mkdirSync(path.join(DIST, 'basis'), { recursive: true });
for (const n of ['basis_transcoder.js', 'basis_transcoder.wasm']) fs.copyFileSync(path.join(BASIS, n), path.join(DIST, 'basis', n));
const manifestPath = path.join(DIST, 'compressed.json');
const prev = fs.existsSync(manifestPath) ? JSON.parse(fs.readFileSync(manifestPath, 'utf8')) : {};
fs.writeFileSync(manifestPath, JSON.stringify({ ...prev, meshopt: true, ktx2: process.argv.includes('--ktx2') || !!prev.ktx2, pbr: [...new Set([...(prev.pbr || []), ...pbr])] }));
console.log(`\ntotal ${kb(before)} KB -> ${kb(after)} KB in ${((Date.now() - t0) / 1000).toFixed(0)} s (${os.cpus().length} cores)`);
