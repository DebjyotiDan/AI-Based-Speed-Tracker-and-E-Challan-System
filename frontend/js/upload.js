const API = 'https://ai-based-speed-tracker-and-e-challan.onrender.com/';

let currentJobId = null;
let pollTimer = null;
let violationCount = 0;

/* ── Clock ─────────────────────────────────────────────── */
(function startClock() {
  const el = document.getElementById('clock');
  if (!el) return;
  const tick = () => { el.textContent = new Date().toLocaleTimeString(); };
  tick(); setInterval(tick, 1000);
})();

/* ── Upload zone ───────────────────────────────────────── */
const zone = document.getElementById('upload-zone');
const fileInput = document.getElementById('file-input');
const btnUpload = document.getElementById('btn-upload');

zone.addEventListener('click', () => fileInput.click());

zone.addEventListener('dragover', e => { e.preventDefault(); zone.classList.add('drag-over'); });
zone.addEventListener('dragleave', () => zone.classList.remove('drag-over'));
zone.addEventListener('drop', e => {
  e.preventDefault();
  zone.classList.remove('drag-over');
  if (e.dataTransfer.files[0]) handleFile(e.dataTransfer.files[0]);
});

fileInput.addEventListener('change', () => {
  if (fileInput.files[0]) handleFile(fileInput.files[0]);
});

function handleFile(file) {
  document.getElementById('file-info').classList.remove('hidden');
  document.getElementById('file-name').textContent = file.name;
  document.getElementById('file-size').textContent = formatBytes(file.size);
  btnUpload.disabled = false;
  btnUpload._file = file;
}

/* ── Upload & process ──────────────────────────────────── */
btnUpload.addEventListener('click', async () => {
  const file = btnUpload._file;
  if (!file) return;

  btnUpload.disabled = true;
  btnUpload.textContent = '⏳ Uploading…';
  violationCount = 0;
  document.getElementById('live-count').textContent = '0 violations';

  clearFeed();

  const form = new FormData();
  form.append('file', file);

  try {
    const r = await fetch(`${API}/api/upload`, { method: 'POST', body: form });
    if (!r.ok) throw new Error(await r.text());
    const job = await r.json();
    currentJobId = job.job_id;

    showProgressCard();
    startPolling();
  } catch (e) {
    btnUpload.disabled = false;
    btnUpload.textContent = '▶ Start Analysis';
    alert(`Upload failed: ${e.message}`);
  }
});

/* ── Progress polling ──────────────────────────────────── */
function showProgressCard() {
  document.getElementById('progress-card').style.display = 'block';
  btnUpload.textContent = '▶ Start Analysis';
}

function startPolling() {
  if (pollTimer) clearInterval(pollTimer);
  pollTimer = setInterval(pollJob, 2000);
}

async function pollJob() {
  if (!currentJobId) return;
  try {
    const r = await fetch(`${API}/api/jobs/${currentJobId}`);
    const job = await r.json();
    updateProgress(job);

    if (job.status === 'completed' || job.status === 'failed') {
      clearInterval(pollTimer);
      pollTimer = null;
      if (job.status === 'completed') loadNewChallans();
    }
  } catch (e) {
    console.warn('Poll error', e);
  }
}

function updateProgress(job) {
  const pct = Math.round(job.progress || 0);
  document.getElementById('progress-pct').textContent = `${pct}%`;
  document.getElementById('progress-bar').style.width = `${pct}%`;
  document.getElementById('proc-vehicles').textContent = job.vehicles_detected;
  document.getElementById('proc-challans').textContent = job.challans_issued;

  const badge = document.getElementById('job-status-badge');
  const map = { queued: 'badge-issued', processing: 'badge-issued', completed: 'badge-paid', failed: 'badge-danger' };
  badge.className = `badge ${map[job.status] ?? 'badge-pending'}`;
  badge.textContent = cap(job.status);

  if (job.status === 'completed' || job.status === 'failed') {
    document.getElementById('proc-spinner').style.display = 'none';
    btnUpload.disabled = false;
  }
}

/* ── Load challans after job completes ─────────────────── */
async function loadNewChallans() {
  try {
    const r = await fetch(`${API}/api/challans?per_page=50`);
    const d = await r.json();
    d.challans.forEach(addViolationCard);
  } catch (e) {
    console.warn('Challan load error', e);
  }
}

/* ── Live feed ─────────────────────────────────────────── */
function addViolationCard(c) {
  violationCount++;
  document.getElementById('live-count').textContent = `${violationCount} violations`;

  const feed = document.getElementById('live-feed');
  const card = document.createElement('div');
  card.style.cssText = 'padding:12px;border-radius:10px;background:rgba(239,68,68,0.08);border:1px solid rgba(239,68,68,0.2);margin-bottom:8px;animation:fadeIn .3s ease';
  card.innerHTML = `
    <div style="display:flex;justify-content:space-between;margin-bottom:4px">
      <span class="mono text-accent" style="font-size:11px">${c.challan_id}</span>
      <span class="text-danger" style="font-size:12px;font-weight:700">${c.detected_speed} km/h</span>
    </div>
    <div style="display:flex;gap:8px;font-size:11px;color:var(--clr-muted)">
      <span>${c.vehicle_type}</span>
      <span>·</span>
      <span>₹${c.fine_amount.toLocaleString('en-IN')}</span>
      <span>·</span>
      <span>${fmtDate(c.timestamp)}</span>
    </div>
  `;

  // Replace empty-state if present
  const empty = feed.querySelector('.empty-state');
  if (empty) empty.remove();

  feed.prepend(card);
}

function clearFeed() {
  const feed = document.getElementById('live-feed');
  feed.innerHTML = `<div class="empty-state"><div class="empty-icon">🔍</div><p>Violations will appear here during processing</p></div>`;
}

/* ── Helpers ───────────────────────────────────────────── */
function formatBytes(b) {
  if (b < 1024) return `${b} B`;
  if (b < 1048576) return `${(b / 1024).toFixed(1)} KB`;
  return `${(b / 1048576).toFixed(1)} MB`;
}
function cap(s) { return s ? s[0].toUpperCase() + s.slice(1) : ''; }
function fmtDate(iso) {
  try { return new Date(iso + 'Z').toLocaleString(); } catch { return iso; }
}

/* Fade-in animation */
const style = document.createElement('style');
style.textContent = '@keyframes fadeIn{from{opacity:0;transform:translateY(-6px)}to{opacity:1;transform:none}}';
document.head.appendChild(style);
