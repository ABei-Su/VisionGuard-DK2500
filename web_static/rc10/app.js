async function fetchState() {
  const r = await fetch('/api/state', { cache: 'no-store' });
  if (!r.ok) throw new Error(`state ${r.status}`);
  return await r.json();
}
async function fetchReadiness() { const r = await fetch('/api/readiness', { cache: 'no-store' }); return r.ok ? await r.json() : {}; }
async function fetchVoice() { const r = await fetch('/api/voice', { cache: 'no-store' }); return r.ok ? await r.json() : {}; }
function byId(id) { return document.getElementById(id); }
function setText(id, value) { const el = byId(id); if (el) el.textContent = value; }
function colorFor(status) {
  const s = String(status || '').toUpperCase();
  if (s.includes('DANGER') || s.includes('FAIL') || s.includes('ERROR')) return '#f05268';
  if (s.includes('WARN')) return '#f7b84f';
  if (s.includes('NO_FIX') || s.includes('STALE')) return '#55c7ff';
  if (s.includes('OK') || s.includes('FIX') || s.includes('PASS')) return '#29d391';
  if (s.includes('DEMO')) return '#9a7cff';
  return '#96abc2';
}
function fmt(v, unit = '') {
  if (v === null || v === undefined || v === '') return 'n/a';
  if (typeof v === 'number') return `${Number(v).toFixed(Number.isInteger(v) ? 0 : 2)}${unit}`;
  return `${v}${unit}`;
}
function chip(text) {
  const el = document.createElement('span');
  el.className = 'chip';
  el.textContent = text;
  return el;
}
function drawRadar(state) {
  const canvas = byId('lidarCanvas');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  const cx = canvas.width / 2, cy = canvas.height / 2, r = Math.min(canvas.width, canvas.height) * 0.38;
  ctx.strokeStyle = 'rgba(120,170,220,.28)';
  ctx.lineWidth = 1;
  [0.25, 0.5, 0.75, 1].forEach((f) => { ctx.beginPath(); ctx.arc(cx, cy, r * f, 0, Math.PI * 2); ctx.stroke(); });
  ctx.fillStyle = '#96abc2'; ctx.font = '700 13px sans-serif'; ctx.textAlign = 'center';
  ctx.fillText('FRONT', cx, cy - r - 10); ctx.fillText('BACK', cx, cy + r + 22); ctx.fillText('LEFT', cx - r - 28, cy + 4); ctx.fillText('RIGHT', cx + r + 34, cy + 4);
  const vals = [['front_mm', -90], ['right_mm', 0], ['back_mm', 90], ['left_mm', 180]];
  vals.forEach(([k, deg]) => {
    const raw = state.lidar?.[k];
    const v = Number(raw ?? 5000);
    const rr = Math.min(5000, Math.max(0, v)) / 5000 * r;
    const a = deg * Math.PI / 180;
    ctx.fillStyle = v < 600 ? '#f05268' : (v < 1200 ? '#f7b84f' : '#29d391');
    ctx.beginPath(); ctx.arc(cx + Math.cos(a) * rr, cy + Math.sin(a) * rr, 9, 0, Math.PI * 2); ctx.fill();
  });
  ctx.fillStyle = colorFor(state.lidar?.status); ctx.font = '900 18px sans-serif';
  ctx.fillText(`nearest ${fmt(state.lidar?.nearest_mm)} mm`, cx, canvas.height - 16);
}
function drawH30(state) {
  const canvas = byId('h30Canvas');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  const cx = canvas.width / 2, cy = canvas.height / 2, r = Math.min(canvas.width, canvas.height) * 0.36;
  ctx.strokeStyle = 'rgba(120,170,220,.35)'; ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); ctx.stroke();
  const pitch = Number(state.h30?.pitch_deg ?? 0);
  const roll = Number(state.h30?.roll_deg ?? 0) * Math.PI / 180;
  const y = cy + Math.max(-r * .45, Math.min(r * .45, pitch * 2.4));
  ctx.strokeStyle = '#f7b84f'; ctx.lineWidth = 5; ctx.beginPath();
  ctx.moveTo(cx - Math.cos(roll) * r * .85, y - Math.sin(roll) * r * .85);
  ctx.lineTo(cx + Math.cos(roll) * r * .85, y + Math.sin(roll) * r * .85); ctx.stroke();
  ctx.fillStyle = '#eef6ff'; ctx.font = '800 16px sans-serif'; ctx.textAlign = 'center';
  ctx.fillText(`pitch ${fmt(state.h30?.pitch_deg)}°`, cx, 24);
  ctx.fillText(`yaw ${fmt(state.h30?.yaw_deg)}° DISPLAY ONLY`, cx, canvas.height - 18);
}
function drawGnss(state) {
  const canvas = byId('gnssCanvas');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  ctx.strokeStyle = 'rgba(120,170,220,.18)'; ctx.lineWidth = 1;
  for (let x = 0; x < canvas.width; x += 42) { ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, canvas.height); ctx.stroke(); }
  for (let y = 0; y < canvas.height; y += 42) { ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(canvas.width, y); ctx.stroke(); }
  ctx.strokeStyle = 'rgba(85,199,255,.5)'; ctx.beginPath(); ctx.moveTo(canvas.width / 2, 18); ctx.lineTo(canvas.width / 2, canvas.height - 18); ctx.stroke(); ctx.beginPath(); ctx.moveTo(18, canvas.height / 2); ctx.lineTo(canvas.width - 18, canvas.height / 2); ctx.stroke();
  ctx.fillStyle = state.g60?.fix_valid ? '#29d391' : '#55c7ff'; ctx.font = '900 22px sans-serif'; ctx.textAlign = 'center';
  ctx.fillText(state.g60?.fix_valid ? 'LOCAL TRACK READY' : 'WAITING FOR OPEN SKY', canvas.width / 2, canvas.height / 2 - 8);
  ctx.font = '700 14px sans-serif'; ctx.fillStyle = '#96abc2';
  ctx.fillText(state.g60?.fix_valid ? 'course display only' : 'G60_NO_FIX · no risk contribution', canvas.width / 2, canvas.height / 2 + 24);
}
function updateFrames() {
  const ts = Date.now();
  [['frontFrame', 'front'], ['leftFrame', 'rear_left'], ['rightFrame', 'rear_right']].forEach(([id, name]) => {
    const img = byId(id); if (img) img.src = `/api/frame/${name}?t=${ts}`;
  });
}

function updateReadiness(r) {
  const root = byId('readinessGrid'); if (!root) return;
  const f = r.field || {}, d = r.dataset || {}, m = r.ml || {};
  const items = [
    ['Outdoor G60', f.outdoor_g60_first_fix_verified ? 'VERIFIED' : 'NOT VERIFIED'],
    ['Outdoor LiDAR', f.outdoor_lidar_open_field_verified ? 'VERIFIED' : 'NOT VERIFIED'],
    ['Real sessions', fmt(d.real_dataset_sessions_count)],
    ['Manual GT', d.manual_ground_truth_available ? 'YES' : 'NO'],
    ['Training ready', m.TRAINING_READY ? 'YES' : 'NO'],
    ['mAP / P / R', m.MAP_AVAILABLE ? 'AVAILABLE' : 'NOT VERIFIED'],
  ];
  root.innerHTML = '';
  items.forEach(([k, v]) => { const el = document.createElement('div'); el.innerHTML = `<strong>${k}</strong><br>${v}`; root.appendChild(el); });
}
function updateVoice(v) {
  setText('voiceStatus', v.candidate_present || v.usb_present ? 'USB PRESENT · READ ONLY' : 'USB UNKNOWN');
  setText('voiceDetails', `baud ${(v.readable_baud || []).join(',') || 'none'} · protocol ${v.protocol_confirmed ? 'confirmed' : 'unknown'} · commands_sent=${v.commands_sent}`);
}

function updateTruth(s) {
  const t = s.truthfulness || {};
  const items = [
    ['Outdoor G60 first fix', t.outdoor_g60_first_fix_verified ? 'VERIFIED' : 'NOT VERIFIED'],
    ['Outdoor LiDAR', t.outdoor_lidar_verified ? 'VERIFIED' : 'NOT VERIFIED'],
    ['Manual GT', t.manual_ground_truth ? 'YES' : 'NO'],
    ['Custom model', t.custom_model_trained ? 'YES' : 'NO'],
    ['mAP / P / R', t.map_precision_recall_verified ? 'VERIFIED' : 'NOT VERIFIED'],
    ['STM32', t.stm32_connected_to_dk2500 ? 'CONNECTED' : 'NOT CONNECTED'],
    ['Voice protocol', t.voice_protocol_confirmed ? 'CONFIRMED' : 'UNKNOWN'],
    ['Alerts', 'OFF'],
  ];
  const root = byId('truthFlags'); if (!root) return;
  root.innerHTML = '';
  items.forEach(([k, v]) => { const d = document.createElement('div'); d.innerHTML = `<strong>${k}</strong><br>${v}`; root.appendChild(d); });
}
function updateHealth(s) {
  const root = byId('healthGrid'); if (!root) return;
  const cams = s.cameras || {};
  const items = [
    ['Front Cam', cams.front_main?.opened ? `OK · ${fmt(cams.front_main.fps)} fps` : 'OFF'],
    ['Left Cam', cams.rear_left?.opened ? `OK · ${fmt(cams.rear_left.fps)} fps` : 'OFF'],
    ['Right Cam', cams.rear_right?.opened ? `OK · ${fmt(cams.rear_right.fps)} fps` : 'OFF'],
    ['LiDAR', `${s.lidar?.status || 'OFF'} · ${fmt(s.lidar?.packets)} pkts`],
    ['H30', `${s.h30?.status || 'OFF'} · valid ${fmt(s.h30?.valid_rate)}`],
    ['G60', `${s.g60?.status || 'OFF'} · sats ${fmt(s.g60?.num_satellites)}`],
    ['YOLO', `${s.yolo?.mode || 'off'} · ${s.yolo?.device || 'AUTO'}`],
    ['Voice USB', `${s.voice?.usb_present ? 'USB PRESENT' : 'USB UNKNOWN'} · READ ONLY`],
  ];
  root.innerHTML = '';
  items.forEach(([k, v]) => { const d = document.createElement('div'); d.innerHTML = `<strong>${k}</strong><br>${v}`; root.appendChild(d); });
}
async function tick() {
  try {
    const s = await fetchState();
    const readiness = await fetchReadiness().catch(() => ({}));
    const voice = await fetchVoice().catch(() => (s.voice || {}));
    byId('offlineBanner')?.classList.add('hidden');
    const final = s.final_risk?.status || 'UNKNOWN';
    setText('modePill', s.demo_mode ? 'DEMO MODE' : (s.mode || 'LIVE'));
    setText('finalRisk', `FINAL ${final}`);
    setText('riskBig', final);
    setText('riskScore', `score ${fmt(s.final_risk?.score)}`);
    if (byId('riskBig')) byId('riskBig').style.color = colorFor(final);
    if (byId('finalRisk')) byId('finalRisk').style.borderColor = colorFor(final);
    const chips = byId('riskSources'); if (chips) { chips.innerHTML = ''; (s.risk_sources || []).slice(0, 10).forEach(x => chips.appendChild(chip(x))); }
    setText('lidarNearest', fmt(s.lidar?.nearest_mm));
    setText('h30Pitch', `${fmt(s.h30?.pitch_deg)}°`);
    setText('h30Roll', `roll ${fmt(s.h30?.roll_deg)}° · yaw ${fmt(s.h30?.yaw_deg)}° display only`);
    setText('g60Status', s.g60?.status || 'OFF');
    setText('g60Sats', `sats ${fmt(s.g60?.num_satellites)} / in view ${fmt(s.g60?.satellites_in_view)} · antenna ${s.g60?.antenna_status || 'n/a'}`);
    setText('yoloDevice', s.yolo?.device || 'OFF');
    setText('yoloFps', `fps ${fmt(s.yolo?.fps)}`);
    setText('yoloLatency', `lat ${fmt(s.yolo?.latency_ms)} ms`);
    setText('yoloDetections', `det ${fmt(s.yolo?.detections_count)}`);
    drawRadar(s); drawH30(s); drawGnss(s); updateHealth(s); updateReadiness(readiness); updateVoice(voice); updateTruth(s); updateFrames();
  } catch (e) {
    console.log(e);
    byId('offlineBanner')?.classList.remove('hidden');
  }
}
setInterval(tick, 800);
tick();
