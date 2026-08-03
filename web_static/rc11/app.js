const $ = (id) => document.getElementById(id);
const PARAMS = new URLSearchParams(location.search);
const LITE_MODE = PARAMS.get("lite") === "1";
const FRAME_REFRESH_MS = Math.max(500, 1000 / Math.max(0.2, Number(PARAMS.get("fps") || 2)));
let lastFrameRefresh = 0;
const fmt = (v, fallback = "n/a") => (v === undefined || v === null || v === "" ? fallback : v);

async function getJson(url) {
  const res = await fetch(url, { cache: "no-store" });
  if (!res.ok) throw new Error(`${url} ${res.status}`);
  return await res.json();
}

function setChipList(el, values) {
  el.innerHTML = "";
  (values || []).slice(0, 10).forEach((v) => {
    const s = document.createElement("span");
    s.textContent = String(v);
    el.appendChild(s);
  });
}

function kv(el, obj) {
  el.innerHTML = "";
  Object.entries(obj || {}).forEach(([k, v]) => {
    const row = document.createElement("div");
    row.innerHTML = `<span>${k}</span><b>${Array.isArray(v) ? v.join(", ") : fmt(v)}</b>`;
    el.appendChild(row);
  });
}

function updateState(s) {
  $("clock").textContent = new Date().toLocaleTimeString();
  $("modePill").textContent = String(s.mode || "LIVE").toUpperCase();
  const final = s.final_risk || {};
  const base = s.base_risk || {};
  const lidar = s.lidar || {};
  const h30 = s.h30 || {};
  const g60 = s.g60 || {};
  const yolo = s.yolo || {};
  $("finalRisk").textContent = final.status || "UNKNOWN";
  $("finalScore").textContent = `score ${fmt(final.score, "0.00")}`;
  $("baseRisk").textContent = base.status || "UNKNOWN";
  $("baseScore").textContent = `score ${fmt(base.score, "0.00")}`;
  setChipList($("riskSources"), s.risk_sources || ["ALERTS_OFF"]);
  $("lidarNearest").textContent = `${fmt(lidar.nearest_mm)} mm`;
  $("lidarStatus").textContent = lidar.status || "OFF";
  $("poseMetric").textContent = `${fmt(h30.pitch_deg)} / ${fmt(h30.roll_deg)}`;
  $("gnssStatus").textContent = g60.status || "G60_NO_FIX";
  $("yoloDevice").textContent = yolo.device || "AUTO";
  $("yoloPerf").textContent = `fps ${fmt(yolo.fps)} · latency ${fmt(yolo.latency_ms)} ms`;
  $("yoloLine").textContent = `${(yolo.mode || "off").toUpperCase()} · device=${fmt(yolo.device)} · det=${fmt(yolo.detections_count, 0)}`;
  $("lidarLine").textContent = `nearest=${fmt(lidar.nearest_mm)}mm front=${fmt(lidar.front_mm)} left=${fmt(lidar.left_mm)} right=${fmt(lidar.right_mm)} back=${fmt(lidar.back_mm)}`;
  $("poseLine").textContent = `pitch=${fmt(h30.pitch_deg)} roll=${fmt(h30.roll_deg)} yaw=${fmt(h30.yaw_deg)} DISPLAY ONLY`;
  $("gnssLine").textContent = `${g60.status || "G60_NO_FIX"} · antenna=${fmt(g60.antenna_status, "OK")} · sats=${fmt(g60.num_satellites, 0)} · no risk contribution`;
  $("frontMeta").textContent = cameraMeta(s, "front_main");
  $("leftMeta").textContent = cameraMeta(s, "rear_left");
  $("rightMeta").textContent = cameraMeta(s, "rear_right");
  kv($("yoloDetails"), {
    mode: yolo.mode || "off",
    device: yolo.device || "AUTO",
    fps: fmt(yolo.fps),
    latency_ms: fmt(yolo.latency_ms),
    detections: fmt(yolo.detections_count, 0),
    accuracy: "NOT VERIFIED",
  });
  kv($("healthGrid"), {
    "Camera Front": cameraMeta(s, "front_main"),
    "Camera Left": cameraMeta(s, "rear_left"),
    "Camera Right": cameraMeta(s, "rear_right"),
    LiDAR: lidar.status || "OFF",
    H30: h30.status || "OFF",
    G60: `${g60.status || "NO_FIX"} / INFO indoor`,
    YOLO: yolo.device || "AUTO",
    Voice: `${fmt((s.voice || {}).status, "UNKNOWN")} / no commands`,
  });
  drawRadar(lidar);
  drawAttitude(h30);
  drawGnss(g60);
  refreshFrames();
}

function cameraMeta(s, key) {
  const c = (s.cameras || {})[key] || {};
  return `fps ${fmt(c.fps)} · age ${fmt(c.age_ms)}ms · ${fmt(c.opened, false)}`;
}

function updateReadiness(r) {
  const field = r.field || {};
  const dataset = r.dataset || {};
  const ml = r.ml || {};
  kv($("readinessGrid"), {
    "Outdoor G60 first fix": field.outdoor_g60_first_fix_verified ? "VERIFIED" : "NOT VERIFIED",
    "Outdoor LiDAR open-field": field.outdoor_lidar_open_field_verified ? "VERIFIED" : "NOT VERIFIED",
    "Real sessions": dataset.real_dataset_sessions_count || 0,
    "Manual ground truth": dataset.manual_ground_truth_available ? "YES" : "NO",
    "Accepted labels": dataset.accepted_labels_count || 0,
    "Training ready": ml.TRAINING_READY ? "YES" : "False",
    "Custom model": ml.custom_model_trained ? "YES" : "NO",
    "mAP/precision/recall": ml.MAP_AVAILABLE ? "AVAILABLE" : "NOT VERIFIED",
  });
}

function updateVoice(v) {
  kv($("voiceGrid"), {
    "USB candidate present": !!v.candidate_present,
    "by-id path": v.candidate_port || "n/a",
    "readable baud": (v.readable_baud || []).join(", ") || "none",
    "protocol confirmed": !!v.protocol_confirmed,
    "read only": v.read_only !== false,
    "commands sent": !!v.commands_sent,
    "integration": "READ_ONLY_PROBE",
  });
}

function drawRadar(lidar) {
  const cv = $("radarCanvas");
  const ctx = cv.getContext("2d");
  ctx.clearRect(0, 0, cv.width, cv.height);
  ctx.strokeStyle = "#23324a";
  ctx.fillStyle = "#020617";
  ctx.fillRect(0, 0, cv.width, cv.height);
  const cx = cv.width / 2, cy = cv.height / 2, r = 118;
  [0.33, 0.66, 1].forEach((f) => { ctx.beginPath(); ctx.arc(cx, cy, r * f, 0, Math.PI * 2); ctx.stroke(); });
  ctx.strokeStyle = "#22d3ee"; ctx.beginPath(); ctx.moveTo(cx, cy); ctx.lineTo(cx, cy - r); ctx.stroke();
  ctx.fillStyle = "#ef4444"; ctx.beginPath(); ctx.arc(cx, cy - Math.max(20, Math.min(r, Number(lidar.nearest_mm || 900) / 5000 * r)), 10, 0, Math.PI * 2); ctx.fill();
}

function drawAttitude(h30) {
  const cv = $("attitudeCanvas");
  const ctx = cv.getContext("2d");
  ctx.clearRect(0, 0, cv.width, cv.height);
  ctx.fillStyle = "#020617"; ctx.fillRect(0, 0, cv.width, cv.height);
  const cx = cv.width / 2, cy = cv.height / 2;
  ctx.strokeStyle = "#38bdf8"; ctx.lineWidth = 5;
  const roll = (Number(h30.roll_deg || 0) * Math.PI) / 180;
  const off = Math.max(-70, Math.min(70, Number(h30.pitch_deg || 0) * 3));
  ctx.beginPath(); ctx.moveTo(cx - Math.cos(roll) * 130, cy + off - Math.sin(roll) * 130); ctx.lineTo(cx + Math.cos(roll) * 130, cy + off + Math.sin(roll) * 130); ctx.stroke();
  ctx.strokeStyle = "#e5f2ff"; ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(cx, cy, 110, 0, Math.PI * 2); ctx.stroke();
}

function drawGnss(g60) {
  const cv = $("gnssCanvas");
  const ctx = cv.getContext("2d");
  ctx.clearRect(0, 0, cv.width, cv.height);
  ctx.fillStyle = "#020617"; ctx.fillRect(0, 0, cv.width, cv.height);
  ctx.strokeStyle = "#10233a";
  for (let x = 0; x < cv.width; x += 36) { ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, cv.height); ctx.stroke(); }
  for (let y = 0; y < cv.height; y += 36) { ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(cv.width, y); ctx.stroke(); }
  ctx.fillStyle = "#60a5fa"; ctx.font = "bold 22px system-ui"; ctx.textAlign = "center";
  ctx.fillText(g60.fix_valid ? "LOCAL TRACK READY" : "WAITING FOR OPEN SKY", cv.width / 2, cv.height / 2);
  ctx.font = "14px system-ui"; ctx.fillText("NO FIX · NO RISK CONTRIBUTION", cv.width / 2, cv.height / 2 + 34);
}

function refreshFrames() {
  if (LITE_MODE) return;
  const now = Date.now();
  if (now - lastFrameRefresh < FRAME_REFRESH_MS) return;
  lastFrameRefresh = now;
  [["frontFrame", "front"], ["leftFrame", "rear_left"], ["rightFrame", "rear_right"]].forEach(([id, cam]) => {
    const img = $(id);
    img.src = `/api/frame/${cam}?t=${Date.now()}`;
    img.onload = () => { img.style.display = "block"; img.nextElementSibling.style.display = "none"; };
    img.onerror = () => { img.style.display = "none"; img.nextElementSibling.style.display = "grid"; };
  });
}

async function tick() {
  try {
    const [state, readiness, voice] = await Promise.all([getJson("/api/state"), getJson("/api/readiness"), getJson("/api/voice")]);
    updateState(state);
    updateReadiness(readiness);
    updateVoice(voice);
  } catch (err) {
    console.warn(err);
  }
}

tick();
setInterval(tick, 1000);
