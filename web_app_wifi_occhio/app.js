// OCCHIO - Rete di Sorveglianza (versione elaborata)
// Ispirato alle immagini di riferimento: occhio, sorveglianza, 1984, Grande Fratello.

const base = "";
let timer = null;
let radarAnimationId = null;
let radarAngle = 0;

// DOM
const pupil = document.getElementById("pupil");
const eyeWrap = document.getElementById("eyeWrap");
const clockEl = document.getElementById("clock");
const btnScan = document.getElementById("btnScan");
const chipCount = document.getElementById("chipCount");
const devicesGrid = document.getElementById("devicesGrid");
const emptyState = document.getElementById("emptyState");
const tbody = document.getElementById("tbody");
const toggleTable = document.getElementById("toggleTable");
const tableWrapper = document.getElementById("tableWrapper");
const radarCanvas = document.getElementById("radar");
const radarSweep = document.getElementById("radarSweep");
const radarHint = document.getElementById("radarHint");
const btnScanRadar = document.getElementById("btnScanRadar");

let tableHidden = false;
let devices = [];
let scanCtx = null;

// ---------- Orologio ----------
function updateClock() {
  const now = new Date();
  clockEl.textContent = now.toLocaleTimeString("it-IT", { hour12: false });
}
setInterval(updateClock, 1000);
updateClock();

// ---------- Occhio che segue il mouse ----------
document.addEventListener("mousemove", (e) => {
  if (!eyeWrap || !pupil) return;
  const rect = eyeWrap.getBoundingClientRect();
  const cx = rect.left + rect.width / 2;
  const cy = rect.top + rect.height / 2;
  const dx = e.clientX - cx;
  const dy = e.clientY - cy;
  const angle = Math.atan2(dy, dx);
  const maxDist = rect.width / 2 - 16;
  const dist = Math.min(Math.hypot(dx, dy), maxDist);
  const tx = Math.cos(angle) * dist;
  const ty = Math.sin(angle) * dist;
  pupil.style.transform = `translate(calc(-50% + ${tx}px), calc(-50% + ${ty}px))`;
});

// ---------- Toast ----------
function toast(msg, kind = "info") {
  const t = document.getElementById("toast");
  t.textContent = msg;
  if (kind === "scan") t.style.borderColor = "var(--cyan)";
  else t.style.borderColor = "var(--accent)";
  t.classList.add("show");
  setTimeout(() => t.classList.remove("show"), 2200);
}

// ---------- Util ----------
function escapeHtml(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[c]));
}

function fmtUptime(seconds) {
  const h = Math.floor(seconds / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  const s = seconds % 60;
  return [h, m, s].map(x => x.toString().padStart(2, "0")).join(":");
}

function vendorClass(vendor) {
  if (vendor === "Sconosciuto") return "unknown";
  if (vendor === "Apple" || vendor === "Samsung") return vendor.toLowerCase();
  return "other";
}

function deviceIcon(vendor) {
  const v = (vendor || "").toLowerCase();
  if (v.includes("apple")) return "&#128187;";
  if (v.includes("samsung")) return "&#128187;";
  if (v === "sconosciuto") return "&#128169;";
  return "&#128247;";
}

// ---------- Caricamento ----------
async function load() {
  try {
    const res = await fetch(base + "/api/status");
    const data = await res.json();
    render(data);
  } catch (err) {
    console.error("Errore caricamento:", err);
    toast("Impossibile contattare il server OCCHIO", "error");
  }
}

function render(data) {
  devices = data.devices ?? [];

  // Statistiche
  document.getElementById("statTotal").textContent = data.count ?? 0;
  document.getElementById("statUnknown").textContent = data.unknown ?? 0;
  document.getElementById("statSubnet").textContent = data.subnet ?? "—";
  document.getElementById("statServer").textContent = data.server_ip ? `Server: ${data.server_ip}` : "—";
  document.getElementById("statUptime").textContent = fmtUptime(data.uptime ?? 0);
  document.getElementById("statScanTs").textContent = data.scan_ts ?? "—";
  chipCount.textContent = `${data.count ?? 0} bersagli`;
  const countBadge = document.getElementById("deviceCountBadge");
  if (countBadge) countBadge.textContent = data.count ?? 0;

  // Filtro attivo
  const activeFilter = document.querySelector(".filter-chip.active")?.dataset.filter || "all";
  renderDevices(devices, activeFilter);
  renderTable(devices);

  // Radar hint
  if (radarHint) {
    if (data.scanning) {
      radarHint.textContent = "Scansione attiva…";
    } else if (data.error) {
      radarHint.textContent = "Scansione: " + data.error;
    } else if (devices.length > 0) {
      radarHint.textContent = `${devices.length} bersaglio/i rilevato/i`;
    } else {
      radarHint.textContent = "Nessun bersaglio rilevato";
    }
  }
}

function renderDevices(list, filter) {
  const filtered = list.filter(d => {
    if (filter === "all") return true;
    if (filter === "unknown") return d.vendor === "Sconosciuto";
    if (filter === "Apple") return d.vendor === "Apple";
    if (filter === "Samsung") return d.vendor === "Samsung";
    return d.vendor !== "Apple" && d.vendor !== "Samsung" && d.vendor !== "Sconosciuto";
  });

  devicesGrid.innerHTML = "";
  if (filtered.length === 0) {
    emptyState.classList.add("show");
    return;
  }
  emptyState.classList.remove("show");

  // Disegna punti radar (simbolici, distribuiti per angolo)
  drawRadarDots(filtered.length);

  for (const d of filtered) {
    const card = document.createElement("div");
    card.className = `device-card ${vendorClass(d.vendor)}`;
    card.innerHTML = `
      <div class="device-avatar">${deviceIcon(d.vendor)}</div>
      <div class="device-meta">
        <div class="device-ip">${escapeHtml(d.ip)}</div>
        <div class="device-mac">${escapeHtml(d.mac)}</div>
        <div class="device-vendor">${escapeHtml(d.vendor)}</div>
      </div>
      <div class="device-footer">
        <span>${escapeHtml(d.first_seen)}</span>
        <span class="status-tag"><span class="dot"></span>Online</span>
      </div>
    `;
    devicesGrid.appendChild(card);
  }
}

function renderTable(list) {
  tbody.innerHTML = "";
  for (const d of list) {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${escapeHtml(d.ip)}</td>
      <td><span class="mac">${escapeHtml(d.mac)}</span></td>
      <td class="${vendorClass(d.vendor)}">${escapeHtml(d.vendor)}</td>
      <td>${escapeHtml(d.first_seen)}</td>
      <td>${escapeHtml(d.last_seen)}</td>
      <td>${d.times_seen ?? 1}</td>
      <td><span class="status"><span class="dot"></span>${escapeHtml(d.status)}</span></td>
      <td><button class="btn-action" onclick="copyMac('${escapeHtml(d.mac)}')">Copia MAC</button></td>
    `;
    tbody.appendChild(tr);
  }
}

window.copyMac = function(mac) {
  navigator.clipboard.writeText(mac).then(() => toast(`MAC copiato: ${mac}`));
};

// ---------- Scansione ----------
function setScanning(state) {
  if (state) {
    btnScan.disabled = true;
    btnScan.classList.add("scanning");
    btnScan.textContent = "Scansione in corso…";
    btnScanRadar.disabled = true;
    btnScanRadar.textContent = "Scansione…";
    if (radarHint) radarHint.textContent = "Scansione attiva…";
    toast("Scansione ARP avviata", "scan");
    startRadar();
  } else {
    btnScan.disabled = false;
    btnScan.classList.remove("scanning");
    btnScan.textContent = "■ Avvia scansione";
    btnScanRadar.disabled = false;
    btnScanRadar.textContent = "Attiva scansione";
    stopRadar();
  }
}

function startRadar() {
  if (radarAnimationId) return;
  const ctx = radarCanvas.getContext("2d");
  scanCtx = ctx;
  const size = 300;
  radarCanvas.width = size;
  radarCanvas.height = size;

  function frame() {
    radarAngle = (radarAngle + 4) % 360;
    if (radarSweep) radarSweep.style.transform = `rotate(${radarAngle}deg)`;

    // Pulisci e ridisegna griglia radar
    ctx.clearRect(0, 0, size, size);
    ctx.strokeStyle = "rgba(0,217,255,0.12)";
    ctx.lineWidth = 1;
    const cx = size / 2, cy = size / 2, r = size / 2 - 10;
    for (let i = 1; i <= 3; i++) {
      ctx.beginPath();
      ctx.arc(cx, cy, (r / 3) * i, 0, Math.PI * 2);
      ctx.stroke();
    }
    // Assi
    ctx.beginPath();
    ctx.moveTo(cx - r, cy); ctx.lineTo(cx + r, cy);
    ctx.moveTo(cx, cy - r); ctx.lineTo(cx, cy + r);
    ctx.stroke();

    // Sweep line
    ctx.save();
    ctx.translate(cx, cy);
    ctx.rotate((radarAngle * Math.PI) / 180);
    ctx.strokeStyle = "rgba(0,217,255,0.8)";
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(0, 0);
    ctx.lineTo(0, -r);
    ctx.stroke();
    ctx.restore();

    radarAnimationId = requestAnimationFrame(frame);
  }
  frame();
}

function stopRadar() {
  if (radarAnimationId) {
    cancelAnimationFrame(radarAnimationId);
    radarAnimationId = null;
  }
  if (scanCtx) {
    const size = 300;
    scanCtx.clearRect(0, 0, size, size);
    scanCtx = null;
  }
}

function drawRadarDots(count) {
  if (!scanCtx) return;
  const size = 300;
  const cx = size / 2, cy = size / 2, r = size / 2 - 30;
  const ctx = scanCtx;
  ctx.fillStyle = "rgba(211, 47, 47, 0.55)";
  for (let i = 0; i < count; i++) {
    const angle = (i / Math.max(count, 1)) * Math.PI * 2;
    const x = cx + Math.cos(angle) * r;
    const y = cy + Math.sin(angle) * r;
    ctx.beginPath();
    ctx.arc(x, y, 4, 0, Math.PI * 2);
    ctx.fill();
  }
}

async function startScan() {
  setScanning(true);
  try {
    await fetch(base + "/api/scan", { method: "POST" });
    for (let i = 0; i < 20; i++) {
      await new Promise(r => setTimeout(r, 800));
      const res = await fetch(base + "/api/status");
      const data = await res.json();
      render(data);
      if (!data.scanning) break;
    }
    toast("Scansione completata", "scan");
  } catch (err) {
    console.error("Errore scansione:", err);
    toast("Errore durante la scansione", "error");
  } finally {
    setScanning(false);
  }
}

// ---------- Filtri ----------
document.querySelectorAll(".filter-chip").forEach(chip => {
  chip.addEventListener("click", () => {
    document.querySelectorAll(".filter-chip").forEach(c => c.classList.remove("active"));
    chip.classList.add("active");
    renderDevices(devices, chip.dataset.filter);
  });
});

// ---------- Toggle tabella ----------
toggleTable.addEventListener("click", () => {
  tableHidden = !tableHidden;
  tableWrapper.style.display = tableHidden ? "none" : "block";
  toggleTable.textContent = tableHidden ? "Mostra tabella" : "Nascondi tabella";
});

// ---------- Avvio ----------
btnScan.addEventListener("click", startScan);
btnScanRadar.addEventListener("click", startScan);

load();
timer = setInterval(load, 10000);
