const API = 'https://ai-based-speed-tracker-and-e-challan.onrender.com/';

/* ── Clock ─────────────────────────────────────────────── */
function startClock() {
  const el = document.getElementById('clock');
  if (!el) return;
  const tick = () => { el.textContent = new Date().toLocaleTimeString(); };
  tick(); setInterval(tick, 1000);
}

/* ── API status check ──────────────────────────────────── */
async function checkApi() {
  const dot = document.getElementById('api-status-dot');
  const text = document.getElementById('api-status-text');
  try {
    await fetch(`${API}/api/analytics`, { signal: AbortSignal.timeout(3000) });
    if (dot) dot.style.background = 'var(--clr-success)';
    if (text) text.textContent = 'API Online';
  } catch {
    if (dot) dot.style.background = 'var(--clr-danger)';
    if (text) text.textContent = 'API Offline';
  }
}

/* ── Stats ─────────────────────────────────────────────── */
async function loadStats() {
  try {
    const r = await fetch(`${API}/api/analytics`);
    const d = await r.json();
    document.getElementById('stat-vehicles').textContent = '—';            // not separately tracked
    document.getElementById('stat-challans').textContent = d.total_challans;
    document.getElementById('stat-avg-speed').textContent = d.avg_speed ? `${d.avg_speed.toFixed(1)} km/h` : '— km/h';
    document.getElementById('stat-fine').textContent = `₹${d.total_fine_collected.toLocaleString('en-IN')}`;
    renderRecentTable(d.recent_challans);
  } catch (e) {
    console.warn('Stats load failed', e);
  }
}

/* ── Recent table ──────────────────────────────────────── */
function renderRecentTable(challans) {
  const tbody = document.getElementById('recent-tbody');
  if (!challans || challans.length === 0) {
    tbody.innerHTML = `<tr><td colspan="6"><div class="empty-state"><div class="empty-icon">📋</div><p>No challans yet. <a href="upload.html" style="color:var(--clr-accent)">Upload a video</a> to generate them.</p></div></td></tr>`;
    return;
  }
  tbody.innerHTML = challans.map(c => `
    <tr>
      <td class="mono text-accent">${c.challan_id}</td>
      <td>${c.vehicle_type}</td>
      <td class="text-danger">${c.detected_speed} km/h</td>
      <td>₹${c.fine_amount.toLocaleString('en-IN')}</td>
      <td><span class="badge badge-${c.status}">${cap(c.status)}</span></td>
      <td style="font-size:12px;color:var(--clr-muted)">${fmtDate(c.timestamp)}</td>
    </tr>
  `).join('');
}

/* ── Jobs list ─────────────────────────────────────────── */
async function loadJobs() {
  const container = document.getElementById('jobs-list');
  if (!container) return;
  try {
    const r = await fetch(`${API}/api/jobs`);
    const jobs = await r.json();
    if (!jobs.length) {
      container.innerHTML = `<div class="empty-state"><div class="empty-icon">🎬</div><p>No jobs yet. <a href="upload.html" style="color:var(--clr-accent)">Upload a video</a> to get started.</p></div>`;
      return;
    }
    container.innerHTML = jobs.map(j => `
      <div style="display:flex;align-items:center;justify-content:space-between;padding:12px 0;border-bottom:1px solid var(--clr-border)">
        <div>
          <div style="font-size:13px;font-weight:600">${j.filename}</div>
          <div style="font-size:11px;color:var(--clr-muted);margin-top:2px">
            ${j.vehicles_detected} vehicles · ${j.challans_issued} challans
          </div>
        </div>
        <div style="display:flex;align-items:center;gap:12px">
          <div class="progress-bar-wrap" style="width:120px">
            <div class="progress-bar-fill" style="width:${j.progress}%"></div>
          </div>
          <span class="badge badge-${statusBadge(j.status)}">${cap(j.status)}</span>
        </div>
      </div>
    `).join('');
  } catch (e) {
    container.innerHTML = `<div class="alert alert-danger">⚠ Could not load jobs. Is the server running?</div>`;
  }
}

/* ── Helpers ───────────────────────────────────────────── */
function cap(s) { return s ? s[0].toUpperCase() + s.slice(1) : ''; }
function fmtDate(iso) {
  try { return new Date(iso + 'Z').toLocaleString(); } catch { return iso; }
}
function statusBadge(s) {
  return { queued: 'issued', processing: 'issued', completed: 'paid', failed: 'danger' }[s] ?? 'pending';
}

/* ── Init ───────────────────────────────────────────────── */
startClock();
checkApi();
loadStats();
loadJobs();
document.getElementById('btn-refresh-jobs')?.addEventListener('click', loadJobs);
setInterval(loadStats, 15000);
setInterval(loadJobs, 10000);
