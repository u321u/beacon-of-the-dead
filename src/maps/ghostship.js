// The Mourning Star: a ghost ship that sails the southern horizon off Saltmarrow on round 25 and every 10th round after
// (35, 45, ...). Pure atmosphere: no lights, no collision, nothing to shoot. A pale, see-through three-master with
// tattered sails, glowing faintly through the storm; it rises out of the sea when the round starts, glides across
// (turning back at either end), and sinks away when the round is over.
import * as THREE from 'three';

export const ghostRound = (r) => r >= 25 && (r - 25) % 10 === 0;

function sailTexture() { // ragged sail: torn bottom edge, holes, streaks
  const c = document.createElement('canvas'); c.width = 128; c.height = 128; const x = c.getContext('2d');
  const gr = x.createLinearGradient(0, 0, 0, 128); gr.addColorStop(0, 'rgba(255,255,255,0.95)'); gr.addColorStop(1, 'rgba(255,255,255,0.55)'); x.fillStyle = gr;
  x.beginPath(); x.moveTo(0, 0); x.lineTo(128, 0); for (let i = 8; i >= 0; i--) x.lineTo(i * 16, 96 + Math.sin(i * 2.3) * 14 + (i % 3) * 8); x.closePath(); x.fill();
  x.globalCompositeOperation = 'destination-out';
  for (let i = 0; i < 9; i++) { x.beginPath(); x.ellipse(15 + ((i * 47) % 100), 20 + ((i * 31) % 70), 4 + (i % 4) * 3, 3 + (i % 3) * 4, i, 0, Math.PI * 2); x.fill(); }
  x.globalCompositeOperation = 'source-over'; x.strokeStyle = 'rgba(255,255,255,0.4)'; for (let i = 0; i < 6; i++) { x.beginPath(); x.moveTo(10 + i * 20, 0); x.lineTo(14 + i * 20, 90); x.stroke(); }
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
}

function buildShip() {
  const ghost = new THREE.MeshStandardMaterial({ color: '#a8f0e0', emissive: '#58e0c8', emissiveIntensity: 0.85, roughness: 0.9, transparent: true, opacity: 0.42, depthWrite: false, side: THREE.DoubleSide });
  const sail = new THREE.MeshStandardMaterial({ color: '#d8fff4', emissive: '#80f0d8', emissiveIntensity: 0.7, map: sailTexture(), transparent: true, opacity: 0.5, depthWrite: false, side: THREE.DoubleSide, alphaTest: 0.02 });
  const g = new THREE.Group(); const add = (geo, m, x, y, z, rx = 0, ry = 0, rz = 0) => { const o = new THREE.Mesh(geo, m); o.position.set(x, y, z); o.rotation.set(rx, ry, rz); g.add(o); return o; };
  // hull: a side profile (bow at +x) extruded across the beam, with a raised quarterdeck and a forecastle
  const s = new THREE.Shape(); s.moveTo(-17, 8.5); s.lineTo(-17.5, 4); s.quadraticCurveTo(-15, 0.2, -10, 0); s.lineTo(11, 0); s.quadraticCurveTo(17, 1.5, 19.5, 7.5); s.lineTo(14, 6.4); s.lineTo(-11, 6.2); s.lineTo(-12, 8.5); s.closePath();
  const hull = new THREE.ExtrudeGeometry(s, { depth: 7.4, bevelEnabled: true, bevelSize: 1.2, bevelThickness: 1.4, bevelSegments: 3, curveSegments: 10 }); hull.translate(0, 0, -3.7); add(hull, ghost, 0, 0, 0);
  for (let i = 0; i < 7; i++) add(new THREE.BoxGeometry(0.9, 0.7, 0.2), ghost, -9 + i * 3, 4.5, 4.9);                                  // gun ports
  add(new THREE.CylinderGeometry(0.25, 0.4, 9, 6), ghost, 22.5, 8.5, 0, 0, 0, -1.15);                                               // bowsprit
  const masts = [[-8, 20, 9], [1, 26, 12], [10, 21, 10]];
  for (const [x, h, w] of masts) {
    add(new THREE.CylinderGeometry(0.28, 0.42, h, 7), ghost, x, 6 + h / 2, 0);
    for (const [k, f] of [[0.42, 1], [0.72, 0.78], [0.92, 0.55]]) {
      const y = 6 + h * k; add(new THREE.CylinderGeometry(0.14, 0.14, w * f, 6), ghost, x, y, 0, Math.PI / 2, 0, 0);            // yard
      const sg = new THREE.PlaneGeometry(w * f * 0.95, h * 0.26, 8, 4); const p = sg.attributes.position;
      for (let i = 0; i < p.count; i++) p.setX(i, p.getX(i)), p.setZ(i, Math.sin((p.getY(i) / (h * 0.26) + 0.5) * Math.PI) * 1.4);   // billow
      sg.computeVertexNormals(); const sl = add(sg, sail, x + 0.3, y - h * 0.13, 0, 0, Math.PI / 2, 0); sl.userData.sail = true;
    }
  }
  // rigging lines bow to stern over the mast tops
  const pts = []; const top = (m) => new THREE.Vector3(m[0], 6 + m[1], 0);
  pts.push(new THREE.Vector3(26, 10.5, 0), top(masts[2]), top(masts[2]), top(masts[1]), top(masts[1]), top(masts[0]), top(masts[0]), new THREE.Vector3(-17, 9, 0));
  for (const m of masts) for (const sz of [-1, 1]) pts.push(top(m), new THREE.Vector3(m[0], 6.4, sz * 4.4));
  g.add(new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(pts), new THREE.LineBasicMaterial({ color: '#9ff8e8', transparent: true, opacity: 0.45 })));
  // a tattered pennant and the stern lantern (emissive only: no light)
  const pen = add(new THREE.PlaneGeometry(4, 1, 6, 1), sail, 1 + 2, 6 + 26 + 0.8, 0); pen.userData.pennant = true;
  add(new THREE.SphereGeometry(0.45, 10, 8), new THREE.MeshBasicMaterial({ color: '#c8fff0', transparent: true, opacity: 0.85 }), -17.8, 9.6, 0);
  g.traverse((o) => { o.castShadow = false; o.receiveShadow = false; if (o.isMesh) o.renderOrder = 5; });
  return { g, mats: [ghost, sail] };
}

export class GhostShip {
  constructor(game) {
    this.game = game; const { g, mats } = buildShip(); this.g = g; this.mats = mats; this.base = mats.map((m) => m.opacity);
    this.t = 0; this.dir = 1; this.x = -70; this.z = 145;   // rises left of centre as seen from the beach, then sails across this.fade = 0; this.leaving = false; this.gone = false; this.hornT = 0;
    g.scale.setScalar(1.15); g.position.set(this.x, -12, this.z); game.scene.add(g);
  }
  depart() { this.leaving = true; }
  update(dt) {
    if (this.gone) return; this.t += dt; const a = this.game.audio;
    this.fade = this.leaving ? Math.max(0, this.fade - dt / 6) : Math.min(1, this.fade + dt / 8);
    if (this.leaving && this.fade <= 0) { this.dispose(); return; }
    // glide across the horizon; at either end, turn about slowly and come back
    this.x += this.dir * 2.4 * dt; if (Math.abs(this.x) > 155) { this.dir *= -1; this.x = Math.sign(this.x) * 155; }
    const yaw = this.dir > 0 ? 0 : Math.PI; let dy = yaw - this.g.rotation.y; while (dy > Math.PI) dy -= Math.PI * 2; while (dy < -Math.PI) dy += Math.PI * 2;
    this.g.rotation.y += dy * Math.min(1, dt * 0.25);
    this.g.position.set(this.x, -12 + this.fade * 11.4 + Math.sin(this.t * 0.5) * 0.4, this.z);   // rises out of the sea, sinks back
    this.g.rotation.z = Math.sin(this.t * 0.4) * 0.05; this.g.rotation.x = Math.sin(this.t * 0.31) * 0.03;
    const flick = 0.85 + 0.15 * Math.sin(this.t * 7.3) * Math.sin(this.t * 2.1);                  // a cold flicker
    this.mats.forEach((m, i) => { m.opacity = this.base[i] * this.fade * flick; });
    this.g.traverse((o) => { if (o.userData.pennant) o.rotation.y = Math.sin(this.t * 3) * 0.3; });
    this.hornT -= dt; if (this.hornT <= 0 && !this.leaving) { this.hornT = 22 + Math.random() * 12; a.play('ghost_horn', { bus: 'ui', vol: 0.55, rev: 0 }); }
  }
  dispose() { this.gone = true; this.game.scene.remove(this.g); this.g.traverse((o) => { if (o.geometry) o.geometry.dispose(); }); for (const m of this.mats) { if (m.map) m.map.dispose(); m.dispose(); } }
}
