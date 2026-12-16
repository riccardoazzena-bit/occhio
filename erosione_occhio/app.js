/* EROSIONE // OCCHIO — regia dell'installazione.
   Collega le API Wi-Fi del server alla scultura WebGL che si sgretola. */

(function () {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
  const hhmmss = () => new Date().toTimeString().slice(0, 8);

  /* ---------------- stato ---------------- */
  const state = {
    sculpture: "camera",
    sensor: "wifi",
    trigger: "presence",
    cycle: "auto",
    devices: [],
    count: 0,
    virtual: 0,
    lastScanId: -1,
    quiet: 0,
    rebuilding: false,
    loading: false,
    pollError: false,
    webcamOn: false,
    webcamStream: null,
    motion: 0,
    motionHit: 0
  };

  const pointer = { x: 0, y: 0 };

  /* ---------------- scena three.js ---------------- */
  const canvas = $("stage");
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: "high-performance" });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.75));
  renderer.setSize(window.innerWidth, window.innerHeight, false);
  if ("outputEncoding" in renderer) renderer.outputEncoding = THREE.sRGBEncoding;

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x06070a);
  scene.fog = new THREE.FogExp2(0x06070a, 0.07);

  const camera = new THREE.PerspectiveCamera(42, window.innerWidth / window.innerHeight, 0.1, 120);
  const orbit = { theta: 0.5, phi: 1.3, dist: 6.05, auto: true };
  const target = new THREE.Vector3(0.62, 0.1, 0);

  // luci
  scene.add(new THREE.HemisphereLight(0x24333f, 0x04060a, 0.42));

  const key = new THREE.DirectionalLight(0xffe8d6, 0.95);
  key.position.set(3.4, 4.6, 3.2);
  scene.add(key);

  const rimRed = new THREE.PointLight(0xff2f22, 1.7, 14, 2);
  rimRed.position.set(-3.2, 1.3, -2.4);
  scene.add(rimRed);

  const rimCyan = new THREE.PointLight(0x2fd8ff, 1.1, 14, 2);
  rimCyan.position.set(3.0, 0.5, 2.6);
  scene.add(rimCyan);

  // piano d'appoggio
  const ground = new THREE.Mesh(
    new THREE.CircleGeometry(12, 64),
    new THREE.MeshStandardMaterial({ color: 0x090b0e, roughness: 1, metalness: 0 })
  );
  ground.rotation.x = -Math.PI / 2;
  ground.position.y = -1.06;
  scene.add(ground);

  const grid = new THREE.GridHelper(22, 44, 0x1b232a, 0x11171d);
  grid.position.y = -1.05;
  if (grid.material) {
    grid.material.transparent = true;
    grid.material.opacity = 0.55;
  }
  scene.add(grid);

  // fascia rossa all'orizzonte
  const halo = new THREE.Mesh(
    new THREE.RingGeometry(6.2, 8.4, 96),
    new THREE.MeshBasicMaterial({ color: 0x3a0d0b, transparent: true, opacity: 0.35, side: THREE.DoubleSide })
  );
  halo.rotation.x = -Math.PI / 2;
  halo.position.y = -1.03;
  scene.add(halo);

  const stoneMat = new THREE.MeshStandardMaterial({
    color: 0xc6bdae,
    roughness: 0.74,
    metalness: 0.08,
    flatShading: true
  });

  let shatter = null;

  /* ---------------- HUD / registro ---------------- */
  function setStatus(text, live) {
    const el = $("hudStatusText");
    if (!el) return;
    el.textContent = text;
    el.classList.toggle("live", !!live);
  }

  function log(text, cls) {
    const ul = $("eventLog");
    if (!ul) return;
    const li = document.createElement("li");
    if (cls) li.className = cls;
    const t = document.createElement("span");
    t.className = "t";
    t.textContent = hhmmss();
    li.appendChild(t);
    li.appendChild(document.createTextNode(text));
    ul.insertBefore(li, ul.firstChild);
    while (ul.children.length > 60) ul.removeChild(ul.lastChild);
  }

  function refreshHud() {
    const people = state.count + state.virtual;
    const total = shatter ? shatter.total : 0;
    const broken = shatter ? shatter.brokenCount : 0;
    const integrity = shatter ? shatter.integrity : 1;

    $("hudPeople").textContent = String(people);
    $("hudChunks").textContent = broken + " / " + total;
    $("hudIntegrity").textContent = Math.round(integrity * 100) + "%";

    const brand = document.querySelector(".hud-brand");
    if (brand) brand.classList.toggle("alert", people > 0);
    $("eyePupil").style.transform = "scale(" + (people > 0 ? 0.72 : 1) + ")";

    if (StoneAudio.isOn()) StoneAudio.setIntensity(clamp(people / 4, 0, 1));
  }

  function flash() {
    let el = document.querySelector(".flash");
    if (!el) {
      el = document.createElement("div");
      el.className = "flash";
      document.body.appendChild(el);
    }
    el.classList.remove("fire");
    void el.offsetWidth;
    el.classList.add("fire");
  }

  /* ---------------- scultura ---------------- */
  const NAMES = {
    camera: "Telecamera",
    proserpina: "Ratto di Proserpina",
    monolith: "Monolite",
    custom: "STL personale"
  };

  function setSculptureActive(kind) {
    document.querySelectorAll("#sculptureSelector .seg").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.sculpture === kind);
    });
  }

  function applyGeometry(geo, label) {
    const tris = geo.index ? geo.index.count / 3 : geo.attributes.position.count / 3;
    // modelli molto densi (es. la scansione) vanno in moiré con lo shading piatto
    stoneMat.flatShading = tris < 12000;
    stoneMat.needsUpdate = true;
    if (shatter) shatter.dispose();
    shatter = new Shatter(geo, stoneMat, { chunks: 260, floorY: -1.02 });
    scene.add(shatter.group);
    refreshHud();
    setStatus(label, true);
    window.setTimeout(() => setStatus("IN ASCOLTO PRESENZE WI-FI", state.count > 0), 1800);
  }

  async function loadSculpture(kind) {
    if (state.loading) return;
    state.loading = true;
    setSculptureActive(kind);
    setStatus("CARICO " + (NAMES[kind] || kind).toUpperCase() + "…");
    try {
      const geo = await Sculptures.build(kind);
      applyGeometry(geo, "SCULTURA: " + (NAMES[kind] || kind).toUpperCase());
      log("Scultura: " + (NAMES[kind] || kind), "");
    } catch (err) {
      console.error(err);
      log("Errore scultura: " + err.message, "hit");
      setStatus("ERRORE CARICAMENTO MODELLO");
    } finally {
      state.loading = false;
    }
  }

  async function loadFile(file) {
    if (!file) return;
    if (!/\.stl$/i.test(file.name)) {
      log("Formato non supportato: " + file.name, "hit");
      return;
    }
    setStatus("CARICO " + file.name.toUpperCase() + "…");
    try {
      const geo = Sculptures.parseSTL(await file.arrayBuffer());
      setSculptureActive(null);
      applyGeometry(Sculptures.normalize(geo, 2.4), "STL: " + file.name.toUpperCase());
      log("STL caricato: " + file.name, "");
    } catch (err) {
      console.error(err);
      log("STL illeggibile: " + err.message, "hit");
      setStatus("STL ILLEGGIBILE");
    }
  }

  /* ---------------- erosione ---------------- */
  function impact(power, reason) {
    if (!shatter) return;
    // erosione lenta: pochi blocchi per volta, spinta contenuta
    const ratio = clamp(0.06 * power, 0.025, 0.3);
    shatter.breakByRatio(ratio, new THREE.Vector3(0, 0.15, 0), 0.7 + power * 0.15, 1.2);
    if (StoneAudio.isOn()) StoneAudio.crack(power);
    log("Erosione — " + reason, "hit");
  }

  function shockwave() {
    if (!shatter) return;
    // anche l'onda d'urto ora fa crollare piano, senza esplosione
    shatter.breakByRatio(0.28, new THREE.Vector3(0, 0.1, 0), 1.2, 1.0);
    if (StoneAudio.isOn()) StoneAudio.boom();
    flash();
    log("Onda d'urto", "hit");
  }

  function rebuildSculpture() {
    if (!shatter) return;
    shatter.rebuild(0.6);
    state.rebuilding = true;
    state.quiet = 0;
    log("Ricostruzione della scultura", "new");
  }

  function simulatePerson() {
    state.virtual += 1;
    log("Persona simulata (" + state.virtual + ")", "new");
    impact(1.3, "presenza locale");
  }

  /* ---------------- rilevamento Wi-Fi ---------------- */
  async function poll() {
    try {
      const res = await fetch("/api/status", { cache: "no-store" });
      if (!res.ok) throw new Error("HTTP " + res.status);
      const data = await res.json();
      state.pollError = false;
      applyScan(data);
    } catch (err) {
      if (!state.pollError) {
        state.pollError = true;
        setStatus("SERVER NON RAGGIUNGIBILE");
        log("API /api/status non raggiungibile", "hit");
      }
    }
  }

  function applyScan(data) {
    const first = state.lastScanId === -1;
    const scanId = data.scan_id != null ? data.scan_id : 0;
    const freshScan = scanId !== state.lastScanId;
    const prevCount = state.count;
    state.count = data.count || 0;
    state.devices = data.devices || [];
    if (data.subnet) $("subnetLabel").textContent = data.subnet;

    if (!state.pollError) {
      setStatus("IN ASCOLTO WI-FI — " + state.count, state.count > 0);
    }

    if (!first && freshScan) {
      const newCount = data.new_count || 0;
      if (state.sensor !== "manual") {
        if (newCount > 0) impact(1 + newCount * 0.6, newCount + " nuovi arrivi");
        else if (state.count > prevCount) impact(1, "presenza rilevata");
      }
      if (newCount > 0) {
        state.devices
          .filter((d) => d.is_new)
          .slice(0, 4)
          .forEach((d) => log("Nuovo: " + d.ip + " · " + d.vendor, "new"));
      }
      if (data.departed_count > 0) log(data.departed_count + " dispositivi usciti", "");
    }

    state.lastScanId = scanId;
    refreshHud();
  }

  /* ---------------- webcam ---------------- */
  async function startWebcam() {
    if (state.webcamStream) return true;
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      log("Webcam non supportata dal browser", "hit");
      return false;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: { width: 320, height: 240 }, audio: false });
      state.webcamStream = stream;
      const video = $("camVideo");
      video.srcObject = stream;
      await video.play();
      $("camPreviewWrap").classList.add("visible");
      state.webcamOn = true;
      log("Telecamera attiva", "");
      return true;
    } catch (err) {
      log("Webcam non disponibile: " + (err && err.message ? err.message : err), "hit");
      return false;
    }
  }

  function stopWebcam() {
    if (state.webcamStream) {
      state.webcamStream.getTracks().forEach((t) => t.stop());
      state.webcamStream = null;
    }
    state.webcamOn = false;
    $("camPreviewWrap").classList.remove("visible");
    $("camBadge").textContent = "MOVIMENTO: 0%";
  }

  const prevFrame = new Uint8ClampedArray(64 * 48);

  function detectMotion() {
    if (!state.webcamOn) return;
    const video = $("camVideo");
    if (!video.videoWidth) return;

    const small = $("camCanvas");
    const ctx = small.getContext("2d", { willReadFrequently: true });
    ctx.drawImage(video, 0, 0, small.width, small.height);
    const data = ctx.getImageData(0, 0, small.width, small.height).data;

    let diff = 0;
    for (let i = 0, j = 0; i < data.length; i += 4, j++) {
      const g = (data[i] + data[i + 1] + data[i + 2]) / 3;
      diff += Math.abs(g - prevFrame[j]);
      prevFrame[j] = g;
    }
    const motion = clamp((diff / (small.width * small.height)) * 7, 0, 100);
    state.motion = state.motion * 0.72 + motion * 0.28;
    $("camBadge").textContent = "MOVIMENTO: " + Math.round(state.motion) + "%";

    const preview = $("camPreview");
    preview.getContext("2d").drawImage(video, 0, 0, preview.width, preview.height);

    const now = performance.now();
    if (state.motion > 9 && now - state.motionHit > 1400 &&
        (state.sensor === "webcam" || state.sensor === "hybrid")) {
      state.motionHit = now;
      impact(0.8, "movimento in scena");
    }
  }

  function setSensor(sensor) {
    state.sensor = sensor;
    if (sensor === "webcam" || sensor === "hybrid") startWebcam();
    else stopWebcam();
    if (sensor === "manual") {
      setStatus("MODALITÀ TEST — AZIONI MANUALI", false);
    } else {
      setStatus("IN ASCOLTO PRESENZE WI-FI", state.count > 0);
    }
  }

  /* ---------------- interazione camera ---------------- */
  let dragging = false;
  let lastX = 0;
  let lastY = 0;

  canvas.addEventListener("pointerdown", (e) => {
    dragging = true;
    lastX = e.clientX;
    lastY = e.clientY;
    orbit.auto = false;
    $("stageWrap").classList.add("dragging");
    if (canvas.setPointerCapture) canvas.setPointerCapture(e.pointerId);
  });

  canvas.addEventListener("pointermove", (e) => {
    pointer.x = (e.clientX / window.innerWidth) * 2 - 1;
    pointer.y = (e.clientY / window.innerHeight) * 2 - 1;
    $("eyeIris").style.transform = "translate(" + (pointer.x * 4).toFixed(1) + "px," + (pointer.y * 3).toFixed(1) + "px)";
    if (!dragging) return;
    orbit.theta -= (e.clientX - lastX) * 0.007;
    orbit.phi = clamp(orbit.phi - (e.clientY - lastY) * 0.005, 0.55, 2.3);
    lastX = e.clientX;
    lastY = e.clientY;
  });

  window.addEventListener("pointerup", () => {
    dragging = false;
    $("stageWrap").classList.remove("dragging");
  });

  canvas.addEventListener("wheel", (e) => {
    e.preventDefault();
    orbit.dist = clamp(orbit.dist + e.deltaY * 0.0022, 2.4, 9);
  }, { passive: false });

  window.addEventListener("resize", () => {
    camera.aspect = window.innerWidth / window.innerHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(window.innerWidth, window.innerHeight, false);
  });

  function updateCamera(dt) {
    if (orbit.auto) orbit.theta += dt * 0.055;
    const th = orbit.theta + pointer.x * 0.06;
    const ph = clamp(orbit.phi + pointer.y * 0.05, 0.5, 2.4);
    const r = orbit.dist;
    camera.position.set(
      target.x + Math.sin(th) * Math.sin(ph) * r,
      target.y + Math.cos(ph) * r + 0.4,
      target.z + Math.cos(th) * Math.sin(ph) * r
    );
    camera.lookAt(target);
  }

  /* ---------------- drag & drop STL ---------------- */
  const drop = $("dropOverlay");
  let dragDepth = 0;

  window.addEventListener("dragenter", (e) => {
    e.preventDefault();
    dragDepth += 1;
    drop.classList.add("active");
  });
  window.addEventListener("dragover", (e) => e.preventDefault());
  window.addEventListener("dragleave", () => {
    dragDepth = Math.max(0, dragDepth - 1);
    if (!dragDepth) drop.classList.remove("active");
  });
  window.addEventListener("drop", (e) => {
    e.preventDefault();
    dragDepth = 0;
    drop.classList.remove("active");
    const file = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
    loadFile(file);
  });

  /* ---------------- comandi pannello ---------------- */
  document.querySelectorAll("#sculptureSelector .seg").forEach((btn) => {
    btn.addEventListener("click", () => loadSculpture(btn.dataset.sculpture));
  });

  document.querySelectorAll("#sensorSelector .seg").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("#sensorSelector .seg").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      setSensor(btn.dataset.sensor);
    });
  });

  $("stlInput").addEventListener("change", (e) => {
    loadFile(e.target.files && e.target.files[0]);
    e.target.value = "";
  });

  $("triggerRule").addEventListener("change", (e) => (state.trigger = e.target.value));
  $("cycleRule").addEventListener("change", (e) => (state.cycle = e.target.value));

  $("btnDetectPerson").addEventListener("click", simulatePerson);
  $("btnShockwave").addEventListener("click", () => {
    shockwave();
    if (!StoneAudio.isOn()) flash();
  });
  $("btnRebuild").addEventListener("click", rebuildSculpture);

  $("btnScanNow").addEventListener("click", async () => {
    try {
      await fetch("/api/scan", { method: "POST" });
      log("Scansione Wi-Fi richiesta", "");
    } catch (err) {
      log("Scansione non disponibile", "hit");
    }
  });

  $("btnAudio").addEventListener("click", () => {
    const on = StoneAudio.toggle();
    $("btnAudio").textContent = "Audio " + (on ? "ON" : "OFF");
    $("btnAudio").classList.toggle("on", on);
    log(on ? "Audio pietra attivo" : "Audio disattivato", "");
  });

  $("btnTogglePanel").addEventListener("click", togglePanel);

  $("btnFullscreen").addEventListener("click", () => {
    if (!document.fullscreenElement) document.documentElement.requestFullscreen().catch(() => {});
    else document.exitFullscreen();
  });

  function togglePanel() {
    // modalità mostra: solo l'opera, senza HUD, pannello e suggerimenti
    const mostra = document.body.classList.toggle("mostra");
    $("controlPanel").classList.toggle("hidden", mostra);
    $("btnTogglePanel").textContent = mostra ? "Mostra (H)" : "Nascondi (H)";
  }

  window.addEventListener("keydown", (e) => {
    if (e.target && /input|select|textarea/i.test(e.target.tagName)) return;
    const k = e.key.toLowerCase();
    if (k === " " || k === "spacebar") {
      e.preventDefault();
      simulatePerson();
    } else if (k === "r") {
      rebuildSculpture();
    } else if (k === "h") {
      togglePanel();
    } else if (k === "escape" && document.body.classList.contains("mostra")) {
      togglePanel();
    }
  });

  /* ---------------- ciclo di rendering ---------------- */
  let last = performance.now();
  let hudAcc = 0;
  let pollAcc = 0;
  let motionAcc = 0;

  function frame(now) {
    const dt = clamp((now - last) / 1000, 0, 0.05);
    last = now;

    updateCamera(dt);
    if (shatter) shatter.update(dt);

    hudAcc += dt;
    pollAcc += dt;
    motionAcc += dt;

    if (hudAcc > 0.14) {
      hudAcc = 0;
      refreshHud();
    }
    if (pollAcc > 2.5) {
      pollAcc = 0;
      poll();
    }
    if (motionAcc > 0.12) {
      motionAcc = 0;
      detectMotion();
    }

    // rigenerazione nel silenzio
    if (state.cycle === "auto") {
      if (state.count + state.virtual === 0) {
        state.quiet += dt;
        if (state.quiet > 5 && shatter && shatter.integrity < 0.999 && !state.rebuilding) rebuildSculpture();
      } else {
        state.quiet = 0;
      }
    }
    if (state.rebuilding && shatter && shatter.integrity > 0.998) state.rebuilding = false;

    renderer.render(scene, camera);
    requestAnimationFrame(frame);
  }

  /* ---------------- avvio ---------------- */
  $("btnTogglePanel").textContent = "Nascondi (H)";
  refreshHud();
  loadSculpture("camera");
  poll();
  requestAnimationFrame(frame);

  log("Installazione avviata", "new");
})();
