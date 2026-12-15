/* EROSIONE // OCCHIO — audio della pietra (WebAudio, senza campioni esterni). */

window.StoneAudio = (function () {
  "use strict";

  let ctx = null;
  let master = null;
  let noiseGain = null;
  let bandpass = null;
  let droneGain = null;
  let drone = null;
  let enabled = false;
  let started = false;

  function init() {
    if (ctx) return true;
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return false;
    try {
      ctx = new AC();
    } catch (err) {
      console.warn("WebAudio non disponibile:", err);
      return false;
    }

    master = ctx.createGain();
    master.gain.value = 0;
    master.connect(ctx.destination);

    // rumore marrone filtrato = respiro della pietra
    const len = Math.floor(ctx.sampleRate * 4);
    const buf = ctx.createBuffer(1, len, ctx.sampleRate);
    const data = buf.getChannelData(0);
    let last = 0;
    for (let i = 0; i < len; i++) {
      const white = Math.random() * 2 - 1;
      last = (last + 0.02 * white) / 1.02;
      data[i] = last * 3.2;
    }
    const src = ctx.createBufferSource();
    src.buffer = buf;
    src.loop = true;

    bandpass = ctx.createBiquadFilter();
    bandpass.type = "bandpass";
    bandpass.frequency.value = 380;
    bandpass.Q.value = 0.8;

    noiseGain = ctx.createGain();
    noiseGain.gain.value = 0.55;

    src.connect(bandpass);
    bandpass.connect(noiseGain);
    noiseGain.connect(master);
    src.start();

    // drone profondo
    drone = ctx.createOscillator();
    drone.type = "sine";
    drone.frequency.value = 48;
    droneGain = ctx.createGain();
    droneGain.gain.value = 0.16;
    drone.connect(droneGain);
    droneGain.connect(master);
    drone.start();

    started = true;
    return true;
  }

  function fade(to, seconds) {
    if (!ctx) return;
    const now = ctx.currentTime;
    master.gain.cancelScheduledValues(now);
    master.gain.setValueAtTime(master.gain.value, now);
    master.gain.linearRampToValueAtTime(to, now + (seconds || 0.4));
  }

  function setEnabled(on) {
    if (on && !init()) return false;
    if (!ctx) return false;
    enabled = on;
    if (ctx.state === "suspended") ctx.resume().catch(function () {});
    fade(on ? 0.5 : 0, on ? 0.8 : 0.5);
    return enabled;
  }

  function toggle() {
    return setEnabled(!enabled);
  }

  function isOn() {
    return enabled;
  }

  // colpo secco: la pietra si incrina
  function crack(power) {
    if (!ctx || !enabled) return;
    const p = power || 1;
    const dur = 0.18 + Math.random() * 0.22;
    const len = Math.floor(ctx.sampleRate * dur);
    const buf = ctx.createBuffer(1, len, ctx.sampleRate);
    const d = buf.getChannelData(0);
    for (let i = 0; i < len; i++) {
      const env = Math.pow(1 - i / len, 2.4);
      d[i] = (Math.random() * 2 - 1) * env * (0.5 + p * 0.4);
    }
    const src = ctx.createBufferSource();
    src.buffer = buf;

    const lp = ctx.createBiquadFilter();
    lp.type = "lowpass";
    lp.frequency.value = 1400 + Math.random() * 2600;

    const g = ctx.createGain();
    g.gain.value = 0.5;

    src.connect(lp);
    lp.connect(g);
    g.connect(master);
    src.start();
  }

  // onda d'urto: sub profondo + detriti
  function boom() {
    if (!ctx || !enabled) return;
    const now = ctx.currentTime;
    const osc = ctx.createOscillator();
    osc.type = "sine";
    osc.frequency.setValueAtTime(96, now);
    osc.frequency.exponentialRampToValueAtTime(28, now + 0.8);
    const g = ctx.createGain();
    g.gain.setValueAtTime(0.0001, now);
    g.gain.exponentialRampToValueAtTime(0.55, now + 0.02);
    g.gain.exponentialRampToValueAtTime(0.0001, now + 1.1);
    osc.connect(g);
    g.connect(master);
    osc.start(now);
    osc.stop(now + 1.15);
    crack(2.2);
    window.setTimeout(function () { crack(1.3); }, 120);
  }

  // intensifica il respiro in base alle presenze
  function setIntensity(value) {
    if (!ctx || !bandpass) return;
    const v = Math.max(0, Math.min(1, value));
    bandpass.frequency.setTargetAtTime(340 + v * 420, ctx.currentTime, 0.6);
    droneGain.gain.setTargetAtTime(0.12 + v * 0.16, ctx.currentTime, 0.6);
    noiseGain.gain.setTargetAtTime(0.35 + v * 0.3, ctx.currentTime, 0.6);
  }

  return { toggle, setEnabled, isOn, crack, boom, setIntensity };
})();
