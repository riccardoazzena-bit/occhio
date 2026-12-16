/* EROSIONE // OCCHIO — sgretolamento della scultura.
   Divide la geometria in blocchi spaziali e li anima come detriti.
   Espone window.Shatter. */

const IDENTITY = new THREE.Quaternion();

window.Shatter = class Shatter {
  constructor(geometry, material, opts) {
    opts = opts || {};
    const src = geometry.index ? geometry.toNonIndexed() : geometry;
    this.material = material;
    this.floorY = opts.floorY != null ? opts.floorY : -1.1;
    // gravità più morbida: i blocchi cadono lentamente invece di schizzare
    this.gravity = opts.gravity != null ? opts.gravity : 4.0;
    this.group = new THREE.Group();
    this.chunks = [];
    this.targetChunks = opts.chunks || 90;

    const pos = src.attributes.position.array;
    src.computeBoundingBox();
    const bb = src.boundingBox;
    const size = new THREE.Vector3();
    bb.getSize(size);
    const volume = Math.max(size.x * size.y * size.z, 1e-4);
    const cell = Math.cbrt(volume / this.targetChunks);
    const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
    this.nx = clamp(Math.round(size.x / cell), 2, 12);
    this.ny = clamp(Math.round(size.y / cell), 2, 14);
    this.nz = clamp(Math.round(size.z / cell), 2, 12);

    const bins = new Map();
    const triCount = Math.floor(pos.length / 9);
    const key = (a, b, c) => a + b * 16 + c * 256;

    // normali lisce calcolate sull'intera mesh: se le calcolassimo per blocco
    // comparirebbero le cuciture fra i frammenti
    const normals = new Float32Array(pos.length);
    {
      const acc = new Map();
      const weld = (x, y, z) =>
        Math.round(x * 2000) + "|" + Math.round(y * 2000) + "|" + Math.round(z * 2000);
      const ab = new THREE.Vector3();
      const ac = new THREE.Vector3();
      const nrm = new THREE.Vector3();
      for (let t = 0; t < triCount; t++) {
        const o = t * 9;
        ab.set(pos[o + 3] - pos[o], pos[o + 4] - pos[o + 1], pos[o + 5] - pos[o + 2]);
        ac.set(pos[o + 6] - pos[o], pos[o + 7] - pos[o + 1], pos[o + 8] - pos[o + 2]);
        nrm.crossVectors(ab, ac);
        for (let v = 0; v < 3; v++) {
          const k = weld(pos[o + v * 3], pos[o + v * 3 + 1], pos[o + v * 3 + 2]);
          let a = acc.get(k);
          if (!a) acc.set(k, (a = [0, 0, 0]));
          a[0] += nrm.x;
          a[1] += nrm.y;
          a[2] += nrm.z;
        }
      }
      for (let t = 0; t < triCount; t++) {
        const o = t * 9;
        for (let v = 0; v < 3; v++) {
          const a = acc.get(weld(pos[o + v * 3], pos[o + v * 3 + 1], pos[o + v * 3 + 2]));
          nrm.set(a[0], a[1], a[2]);
          if (nrm.lengthSq() < 1e-12) nrm.set(0, 1, 0);
          else nrm.normalize();
          normals[o + v * 3] = nrm.x;
          normals[o + v * 3 + 1] = nrm.y;
          normals[o + v * 3 + 2] = nrm.z;
        }
      }
    }

    for (let t = 0; t < triCount; t++) {
      const o = t * 9;
      const cx = (pos[o] + pos[o + 3] + pos[o + 6]) / 3;
      const cy = (pos[o + 1] + pos[o + 4] + pos[o + 7]) / 3;
      const cz = (pos[o + 2] + pos[o + 5] + pos[o + 8]) / 3;
      const ix = clamp(Math.floor(((cx - bb.min.x) / Math.max(size.x, 1e-6)) * this.nx), 0, this.nx - 1);
      const iy = clamp(Math.floor(((cy - bb.min.y) / Math.max(size.y, 1e-6)) * this.ny), 0, this.ny - 1);
      const iz = clamp(Math.floor(((cz - bb.min.z) / Math.max(size.z, 1e-6)) * this.nz), 0, this.nz - 1);
      const k = key(ix, iy, iz);
      let arr = bins.get(k);
      if (!arr) bins.set(k, (arr = []));
      arr.push(o);
    }

    bins.forEach((offsets) => {
      const verts = new Float32Array(offsets.length * 9);
      const nrms = new Float32Array(offsets.length * 9);
      let w = 0;
      const center = new THREE.Vector3();
      for (let i = 0; i < offsets.length; i++) {
        const o = offsets[i];
        for (let v = 0; v < 9; v++) {
          verts[w] = pos[o + v];
          nrms[w] = normals[o + v];
          w++;
        }
        center.x += (pos[o] + pos[o + 3] + pos[o + 6]) / 3;
        center.y += (pos[o + 1] + pos[o + 4] + pos[o + 7]) / 3;
        center.z += (pos[o + 2] + pos[o + 5] + pos[o + 8]) / 3;
      }
      center.multiplyScalar(1 / offsets.length);

      // vertici relativi al centro del blocco: la rotazione ruota attorno al baricentro
      for (let i = 0; i < verts.length; i += 3) {
        verts[i] -= center.x;
        verts[i + 1] -= center.y;
        verts[i + 2] -= center.z;
      }

      const g = new THREE.BufferGeometry();
      g.setAttribute("position", new THREE.BufferAttribute(verts, 3));
      g.setAttribute("normal", new THREE.BufferAttribute(nrms, 3));

      const mesh = new THREE.Mesh(g, this.material);
      mesh.position.copy(center);
      mesh.castShadow = true;
      mesh.receiveShadow = false;
      mesh.userData.home = center.clone();
      this.group.add(mesh);

      this.chunks.push({
        mesh,
        home: center.clone(),
        vel: new THREE.Vector3(),
        spin: new THREE.Vector3(),
        broken: false,
        resting: false,
        returnT: 0,
        delay: 0,
        breakDelay: 0,
        started: false
      });
    });
  }

  get total() {
    return this.chunks.length;
  }

  get brokenCount() {
    let n = 0;
    for (let i = 0; i < this.chunks.length; i++) {
      const c = this.chunks[i];
      if (c.broken && c.started) n++;
    }
    return n;
  }

  get intactCount() {
    return this.total - this.brokenCount;
  }

  get integrity() {
    return this.total ? this.intactCount / this.total : 1;
  }

  /* Rompe fino a n blocchi, partendo da quelli più vicini all'origine.
     spread (secondi): i blocchi partono in ordine di distanza, come sabbia
     che si sgretola piano invece di esplodere tutti insieme. */
  breakChunks(n, origin, power, spread) {
    power = power || 1;
    spread = spread != null ? spread : 1.0;
    const src = origin || new THREE.Vector3(0, 0.2, 0);
    const candidates = this.chunks
      .filter((c) => !c.broken)
      .map((c) => ({ c, d: c.mesh.position.distanceTo(src) + Math.random() * 0.35 }))
      .sort((a, b) => a.d - b.d);

    let broken = 0;
    for (let i = 0; i < candidates.length && broken < n; i++) {
      const group = candidates[i].c;
      group.broken = true;
      group.started = false;
      group.resting = false;
      group.returnT = 0;
      group.breakDelay = (broken / Math.max(1, n)) * spread + Math.random() * 0.12;
      const dir = group.mesh.position.clone().sub(src);
      if (dir.lengthSq() < 1e-5) dir.set(Math.random() - 0.5, Math.random(), Math.random() - 0.5);
      dir.normalize();
      // spinta minima: il crollo è guidato dalla gravità, non dallo scoppio
      const speed = (0.22 + Math.random() * 0.38) * power;
      group.vel.copy(dir).multiplyScalar(speed);
      group.vel.y += 0.12 + Math.random() * 0.3;
      group.spin.set(
        (Math.random() - 0.5) * 1.4,
        (Math.random() - 0.5) * 1.4,
        (Math.random() - 0.5) * 1.4
      );
      broken++;
    }
    return broken;
  }

  breakByRatio(ratio, origin, power, spread) {
    // rapportato ai blocchi ancora interi (non a quelli in attesa di staccarsi)
    const liberi = this.chunks.filter((c) => !c.broken).length;
    const n = Math.max(1, Math.round(liberi * ratio));
    return this.breakChunks(n, origin, power, spread);
  }

  rebuild(stagger) {
    const s = stagger != null ? stagger : 0.55;
    for (let i = 0; i < this.chunks.length; i++) {
      const c = this.chunks[i];
      if (!c.broken) {
        c.mesh.position.copy(c.home);
        c.mesh.quaternion.identity();
        continue;
      }
      c.vel.set(0, 0, 0);
      c.spin.set(0, 0, 0);
      c.resting = false;
      c.breakDelay = 0;
      c.started = true;
      c.returnT = 0.0001;
      c.delay = Math.random() * s;
    }
  }

  update(dt) {
    if (dt > 0.05) dt = 0.05;
    for (let i = 0; i < this.chunks.length; i++) {
      const c = this.chunks[i];
      const m = c.mesh;

      if (c.returnT > 0) {
        // ricostruzione: ogni blocco risale verso la propria sede
        if (c.delay > 0) {
          c.delay -= dt;
          continue;
        }
        c.returnT += dt;
        const k = Math.min(1, dt * 8);
        m.position.lerp(c.home, k);
        m.quaternion.slerp(IDENTITY, k);
        if (c.returnT > 0.35 && (m.position.distanceToSquared(c.home) < 1e-4 ||
            m.quaternion.angleTo(IDENTITY) < 0.02)) {
          m.position.copy(c.home);
          m.quaternion.copy(IDENTITY);
          c.returnT = 0;
          c.broken = false;
          c.resting = false;
        }
        continue;
      }

      if (!c.broken || c.resting) continue;

      // i blocchi non partono tutti insieme: lo sgretolamento è progressivo
      if (!c.started) {
        c.breakDelay -= dt;
        if (c.breakDelay > 0) continue;
        c.started = true;
      }

      // attrito: il crollo rallenta e si posa, senza schizzare via
      const attrito = Math.max(0, 1 - 1.1 * dt);
      c.vel.x *= attrito;
      c.vel.z *= attrito;
      c.vel.y -= this.gravity * dt;
      m.position.addScaledVector(c.vel, dt);
      m.rotation.x += c.spin.x * dt;
      m.rotation.y += c.spin.y * dt;
      m.rotation.z += c.spin.z * dt;

      if (m.position.y <= this.floorY && c.vel.y < 0) {
        m.position.y = this.floorY + Math.random() * 0.03;
        c.resting = true;
        c.vel.set(0, 0, 0);
      }
    }
  }

  dispose() {
    this.chunks.forEach((c) => c.mesh.geometry.dispose());
    this.chunks.length = 0;
    if (this.group.parent) this.group.parent.remove(this.group);
  }
};
