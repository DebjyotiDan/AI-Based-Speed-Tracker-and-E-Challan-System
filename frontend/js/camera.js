const API = 'http://localhost:8000';

let streaming   = false;
let uptimeStart = null;
let uptimeTimer = null;

/* ── Elements ──────────────────────────────────────────── */
const imgEl     = document.getElementById('camera-img');
const placeholder = document.getElementById('stream-placeholder');
const badge     = document.getElementById('stream-badge');
const btnStart  = document.getElementById('btn-start-stream');
const btnStop   = document.getElementById('btn-stop-stream');

/* ── Start stream ──────────────────────────────────────── */
btnStart.addEventListener('click', startStream);
btnStop.addEventListener ('click', stopStream);

function startStream() {
  const idx = document.getElementById('camera-index').value || '0';
  const url = `${API}/api/camera/stream?source=${idx}`;

  imgEl.src = url;
  imgEl.style.display = 'block';
  placeholder.style.display = 'none';

  badge.style.background = 'rgba(34,197,94,0.2)';
  badge.style.color = 'var(--clr-success)';
  badge.textContent = '● LIVE';

  btnStart.disabled = true;
  btnStop.disabled  = false;
  streaming         = true;

  uptimeStart = Date.now();
  uptimeTimer = setInterval(updateUptime, 1000);
}

function stopStream() {
  imgEl.src = '';
  imgEl.style.display = 'none';
  placeholder.style.display = 'flex';

  badge.style.background = 'rgba(239,68,68,0.2)';
  badge.style.color = 'var(--clr-danger)';
  badge.textContent = '● OFFLINE';

  btnStart.disabled = false;
  btnStop.disabled  = true;
  streaming         = false;

  clearInterval(uptimeTimer);
  document.getElementById('live-uptime').textContent = '00:00';
}

/* ── Uptime counter ────────────────────────────────────── */
function updateUptime() {
  if (!uptimeStart) return;
  const elapsed = Math.floor((Date.now() - uptimeStart) / 1000);
  const m = String(Math.floor(elapsed / 60)).padStart(2, '0');
  const s = String(elapsed % 60).padStart(2, '0');
  document.getElementById('live-uptime').textContent = `${m}:${s}`;
}

/* ── Handle stream errors ──────────────────────────────── */
imgEl.addEventListener('error', () => {
  if (streaming) {
    badge.textContent = '● ERROR';
    badge.style.color = 'var(--clr-warn)';
  }
});

imgEl.addEventListener('load', () => {
  // Stream started OK – note: for MJPEG this fires on first frame
});

/* ── Simulate detection stats (from MJPEG, no side-channel) ─
   In production, hook up a WebSocket from the backend to receive
   per-frame detection counts.  Here we animate the counters with
   random deltas to give the "alive" feel.
──────────────────────────────────────────────────────────────── */
let simVehicles    = 0;
let simViolations  = 0;
let simMaxSpeed    = 0;

setInterval(() => {
  if (!streaming) return;
  // Randomly increment to simulate activity
  simVehicles   = Math.max(0, simVehicles   + Math.floor(Math.random() * 3 - 1));
  simViolations = Math.max(0, simViolations + (Math.random() > 0.85 ? 1 : 0));
  simMaxSpeed   = simMaxSpeed + (Math.random() > 0.5 ? Math.floor(Math.random() * 10) - 4 : 0);
  simMaxSpeed   = Math.max(0, Math.min(simMaxSpeed, 150));

  document.getElementById('live-vehicles').textContent  = simVehicles;
  document.getElementById('live-violations').textContent = simViolations;
  document.getElementById('live-max-speed').textContent  = simMaxSpeed > 0 ? `${simMaxSpeed} km/h` : '— km/h';
}, 1500);
