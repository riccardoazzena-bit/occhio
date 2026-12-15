/* EROSIONE // OCCHIO — generazione e caricamento delle sculture.
   Espone window.Sculptures: build(kind) -> Promise<BufferGeometry> normalizzata. */

window.Sculptures = (function () {
  "use strict";

  /* ---------- parsing STL (binario + ASCII) ---------- */

  function parseBinarySTL(buffer) {
    const dv = new DataView(buffer);
    const faces = dv.getUint32(80, true);
    const total = faces * 9;
    const pos = new Float32Array(total);
    let p = 84;
    let o = 0;
    for (let f = 0; f < faces; f++) {
      p += 12; // normale
      for (let v = 0; v < 3; v++) {
        pos[o++] = dv.getFloat32(p, true);
        pos[o++] = dv.getFloat32(p + 4, true);
        pos[o++] = dv.getFloat32(p + 8, true);
        p += 12;
      }
      p += 2; // attributo
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
    geo.computeVertexNormals();
    return geo;
  }

  function parseAsciiSTL(text) {
    const verts = [];
    const re = /vertex\s+(-?[\d.eE+]+)\s+(-?[\d.eE+]+)\s+(-?[\d.eE+]+)/g;
    let m;
    while ((m = re.exec(text)) !== null) {
      verts.push(parseFloat(m[1]), parseFloat(m[2]), parseFloat(m[3]));
    }
    if (!verts.length) throw new Error("STL ASCII senza vertici");
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.BufferAttribute(new Float32Array(verts), 3));
    geo.computeVertexNormals();
    return geo;
  }

  function parseSTL(buffer) {
    const dv = new DataView(buffer);
    let geo;
    if (buffer.byteLength > 84) {
      const faces = dv.getUint32(80, true);
      if (84 + faces * 50 === buffer.byteLength) geo = parseBinarySTL(buffer);
    }
    if (!geo) {
      const head = new TextDecoder().decode(new Uint8Array(buffer, 0, Math.min(512, buffer.byteLength)));
      geo = /facet|vertex/i.test(head)
        ? parseAsciiSTL(new TextDecoder().decode(new Uint8Array(buffer)))
        : parseBinarySTL(buffer);
    }
    // I modelli del progetto sono esportati da Blender (Z verso l'alto):
    // li riporto in convenzione three.js (Y verso l'alto).
    geo.rotateX(-Math.PI / 2);
    geo.computeVertexNormals();
    return geo;
  }

  async function loadSTL(url) {
    const res = await fetch(url, { cache: "no-store" });
    if (!res.ok) throw new Error("STL non disponibile: " + url);
    return parseSTL(await res.arrayBuffer());
  }

  /* ---------- utility geometriche ---------- */

  function mergeNonIndexed(list) {
    let total = 0;
    list.forEach((g) => (total += g.attributes.position.array.length));
    const pos = new Float32Array(total);
    let off = 0;
    list.forEach((g) => {
      pos.set(g.attributes.position.array, off);
      off += g.attributes.position.array.length;
    });
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
    geo.computeVertexNormals();
    return geo;
  }

  function noise3(x, y, z) {
    const s = Math.sin(x * 12.9898 + y * 78.233 + z * 37.719) * 43758.5453;
    return s - Math.floor(s);
  }

  // Erosione procedurale: sposta i vertici lungo la direzione radiale.
  function erode(geo, amp, freq) {
    const p = geo.attributes.position;
    for (let i = 0; i < p.count; i++) {
      const x = p.getX(i), y = p.getY(i), z = p.getZ(i);
      const len = Math.hypot(x, y, z) || 1;
      const n = noise3(x * freq, y * freq, z * freq) - 0.5;
      const k = 1 + (n * amp) / len;
      p.setXYZ(i, x * k, y * k, z * k);
    }
    p.needsUpdate = true;
    geo.computeVertexNormals();
    return geo;
  }

  function normalize(geo, target) {
    const size = target || 2.4;
    geo.computeBoundingBox();
    const bb = geo.boundingBox;
    const dim = new THREE.Vector3();
    bb.getSize(dim);
    const maxDim = Math.max(dim.x, dim.y, dim.z) || 1;
    const s = size / maxDim;
    geo.scale(s, s, s);
    geo.computeBoundingBox();
    const c = new THREE.Vector3();
    geo.boundingBox.getCenter(c);
    geo.translate(-c.x, 0, -c.z);
    geo.computeBoundingBox();
    geo.translate(0, -geo.boundingBox.min.y - 1.0, 0);
    geo.computeBoundingBox();
    geo.computeVertexNormals();
    return geo;
  }

  /* ---------- sculture procedurali ---------- */

  // Fallback "Telecamera": bulbo oculare con obiettivo e ghiera.
  // (la scultura vera è lo STL Surveillance Camera and Plinth)
  function eyeGeometry() {
    const parts = [];

    const ball = new THREE.SphereGeometry(1, 72, 48);
    ball.scale(1.0, 0.8, 0.74);
    parts.push(ball.toNonIndexed());

    const lens = new THREE.CylinderGeometry(0.3, 0.44, 0.6, 48, 1, true);
    lens.rotateX(Math.PI / 2);
    lens.translate(0, 0.05, 0.62);
    parts.push(lens.toNonIndexed());

    const ring = new THREE.TorusGeometry(0.52, 0.06, 10, 48);
    ring.translate(0, 0.05, 0.78);
    parts.push(ring.toNonIndexed());

    const ring2 = new THREE.TorusGeometry(0.33, 0.035, 8, 40);
    ring2.translate(0, 0.05, 0.93);
    parts.push(ring2.toNonIndexed());

    const cap = new THREE.CylinderGeometry(0.33, 0.33, 0.05, 48);
    cap.rotateX(Math.PI / 2);
    cap.translate(0, 0.05, 0.95);
    parts.push(cap.toNonIndexed());

    return erode(mergeNonIndexed(parts), 0.02, 5.5);
  }

  // "Monolite": parallelepipedo consumato dal vento.
  function monolithGeometry() {
    const box = new THREE.BoxGeometry(0.78, 2.1, 0.78, 18, 48, 18);
    const geo = box.toNonIndexed();
    geo.translate(0, 1.0, 0);
    return erode(geo, 0.16, 3.2);
  }

  // "Ratto di Proserpina": fallback procedurale (busto) se lo STL manca.
  // Il modello servito è la scansione reale dell'opera (vedi modello_3d/prepara_ratto.py).
  function bustGeometry() {
    const pts = [
      new THREE.Vector2(0.0, -1.0),
      new THREE.Vector2(0.72, -0.97),
      new THREE.Vector2(0.6, -0.8),
      new THREE.Vector2(0.34, -0.62),
      new THREE.Vector2(0.24, -0.46),
      new THREE.Vector2(0.24, -0.3),
      new THREE.Vector2(0.4, -0.14),
      new THREE.Vector2(0.5, 0.08),
      new THREE.Vector2(0.5, 0.32),
      new THREE.Vector2(0.43, 0.54),
      new THREE.Vector2(0.3, 0.7),
      new THREE.Vector2(0.14, 0.8),
      new THREE.Vector2(0.0, 0.84)
    ];
    const lathe = new THREE.LatheGeometry(pts, 72);
    lathe.scale(1, 1.1, 1);
    const geo = lathe.toNonIndexed();
    // fronte più pronunciata
    const p = geo.attributes.position;
    for (let i = 0; i < p.count; i++) {
      const z = p.getZ(i);
      if (z > 0) p.setZ(i, z * 1.28);
    }
    p.needsUpdate = true;
    return erode(geo, 0.05, 4.0);
  }

  /* ---------- API ---------- */

  async function build(kind, customUrl) {
    let geo;
    if (kind === "custom" && customUrl) {
      geo = await loadSTL(customUrl);
    } else if (kind === "camera") {
      // "Surveillance Camera and Plinth": STL esportato da genera_scultura.py
      try {
        geo = await loadSTL("/scultura_occhio.stl");
      } catch (err) {
        console.warn("STL telecamera assente, uso la scultura procedurale.");
        geo = eyeGeometry();
      }
    } else if (kind === "proserpina") {
      try {
        geo = await loadSTL("/ratto_di_proserpina.stl");
      } catch (err) {
        console.warn("Proserpina STL assente, uso il busto procedurale.");
        geo = bustGeometry();
      }
    } else if (kind === "monolith") {
      geo = monolithGeometry();
    } else {
      geo = eyeGeometry();
    }
    return normalize(geo, kind === "monolith" ? 2.6 : 2.4);
  }

  return { build, loadSTL, parseSTL, normalize };
})();
