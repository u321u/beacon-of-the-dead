// Builds the Recast nav mesh off the main thread (see navmesh.js): geometry in, serialised mesh out.
import { init, exportNavMesh } from 'recast-navigation';
import { generateSoloNavMesh } from 'recast-navigation/generators';
const ready = init();
onmessage = async (e) => {
  const { id, positions, indices, config } = e.data;
  try {
    await ready; const t0 = performance.now();
    const r = generateSoloNavMesh(positions, indices, config);
    if (!r.success) { postMessage({ id, ok: false, error: String(r.error) }); return; }
    const data = exportNavMesh(r.navMesh).slice();   // a copy: the export may be a view of the WASM heap
    r.navMesh.destroy();
    postMessage({ id, ok: true, data, ms: performance.now() - t0 }, [data.buffer]);
  } catch (err) { postMessage({ id, ok: false, error: String(err && err.message || err) }); }
};
