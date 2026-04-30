const API = 'https://ai-based-speed-tracker-and-e-challan.onrender.com';

let currentPage = 1;
const perPage = 20;
let allChallans = [];   // for CSV export

/* ── Init ───────────────────────────────────────────────── */
loadChallans();

document.getElementById('btn-refresh')?.addEventListener('click', () => loadChallans());
document.getElementById('btn-apply-filter')?.addEventListener('click', () => { currentPage = 1; loadChallans(); });
document.getElementById('btn-export-csv')?.addEventListener('click', exportCSV);

/* ── Load challans ─────────────────────────────────────── */
async function loadChallans() {
  const status = document.getElementById('filter-status')?.value || '';
  const vehicle = document.getElementById('filter-vehicle')?.value || '';

  let url = `${API}/api/challans?page=${currentPage}&per_page=${perPage}`;
  if (status) url += `&status=${status}`;

  const tbody = document.getElementById('challans-tbody');
  tbody.innerHTML = `<tr><td colspan="11" style="text-align:center;padding:40px"><div class="spinner" style="margin:auto"></div></td></tr>`;

  try {
    const r = await fetch(url);
    if (!r.ok) throw new Error(r.statusText);
    const d = await r.json();

    // Client-side vehicle filter
    let challans = d.challans;
    if (vehicle) challans = challans.filter(c => c.vehicle_type === vehicle);

    allChallans = challans;

    document.getElementById('table-summary').textContent =
      `Showing ${challans.length} of ${d.total} records`;

    renderTable(challans);
    renderPagination(d.total, d.page, d.per_page);
  } catch (e) {
    tbody.innerHTML = `<tr><td colspan="11"><div class="alert alert-danger">⚠ Failed to load challans. Is the backend running?</div></td></tr>`;
  }
}

/* ── Render table ──────────────────────────────────────── */
function renderTable(challans) {
  const tbody = document.getElementById('challans-tbody');
  if (!challans.length) {
    tbody.innerHTML = `<tr><td colspan="11"><div class="empty-state"><div class="empty-icon">📋</div><p>No challans found. Try changing filters.</p></div></td></tr>`;
    return;
  }
  tbody.innerHTML = challans.map(c => `
    <tr>
      <td class="mono text-accent" style="font-size:11px">${c.challan_id}</td>
      <td style="font-size:12px">#${c.track_id}</td>
      <td>${c.vehicle_type}</td>
      <td class="mono" style="font-size:11px">${c.license_plate}</td>
      <td class="text-danger" style="font-weight:700">${c.detected_speed} km/h</td>
      <td style="color:var(--clr-muted)">${c.speed_limit} km/h</td>
      <td class="text-warn" style="font-weight:600">₹${Number(c.fine_amount).toLocaleString('en-IN')}</td>
      <td style="font-size:11px;color:var(--clr-muted)">${c.location}</td>
      <td>
        <select class="form-control" style="padding:4px 8px;font-size:11px;width:90px"
                onchange="updateStatus('${c.challan_id}', this.value)">
          ${['issued', 'paid', 'pending'].map(s =>
            `<option value="${s}" ${c.status === s ? 'selected' : ''}>${cap(s)}</option>`
          ).join('')}
        </select>
      </td>
      <td style="font-size:11px;color:var(--clr-muted)">${fmtDate(c.timestamp)}</td>
      <td>
        <button class="btn btn-outline btn-sm" onclick="showDetail('${c.challan_id}')">Detail</button>
      </td>
    </tr>
  `).join('');
}

/* ── Pagination ────────────────────────────────────────── */
function renderPagination(total, page, pp) {
  const pages = Math.ceil(total / pp);
  const el = document.getElementById('pagination');
  if (!el || pages <= 1) { if (el) el.innerHTML = ''; return; }

  let html = `<button class="page-btn" onclick="goPage(${page - 1})" ${page <= 1 ? 'disabled' : ''}>‹</button>`;
  for (let p = Math.max(1, page - 2); p <= Math.min(pages, page + 2); p++) {
    html += `<button class="page-btn ${p === page ? 'active' : ''}" onclick="goPage(${p})">${p}</button>`;
  }
  html += `<button class="page-btn" onclick="goPage(${page + 1})" ${page >= pages ? 'disabled' : ''}>›</button>`;
  el.innerHTML = html;
}

function goPage(p) {
  currentPage = p;
  loadChallans();
  window.scrollTo({ top: 0, behavior: 'smooth' });
}

/* ── Update status ─────────────────────────────────────── */
async function updateStatus(challanId, status) {
  try {
    await fetch(`${API}/api/challans/${challanId}/status?status=${status}`, { method: 'PATCH' });
  } catch (e) {
    alert('Failed to update status');
  }
}

/* ── Detail modal ──────────────────────────────────────── */
async function showDetail(challanId) {
  try {
    const r = await fetch(`${API}/api/challans/${challanId}`);
    const c = await r.json();

    document.getElementById('modal-challan-id').textContent = c.challan_id;
    document.getElementById('modal-body').innerHTML = `
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;font-size:13px">
        ${row('Vehicle Type', c.vehicle_type)}
        ${row('Plate', `<span class="mono">${c.license_plate}</span>`)}
        ${row('Detected Speed', `<span class="text-danger">${c.detected_speed} km/h</span>`)}
        ${row('Speed Limit', `${c.speed_limit} km/h`)}
        ${row('Fine Amount', `<strong>₹${Number(c.fine_amount).toLocaleString('en-IN')}</strong>`)}
        ${row('Status', `<span class="badge badge-${c.status}">${cap(c.status)}</span>`)}
        ${row('Location', c.location)}
        ${row('Timestamp', fmtDate(c.timestamp))}
        ${row('Video Source', c.video_source || '—')}
      </div>
      ${c.snapshot_path ? `
        <div style="margin-top:16px">
          <div style="font-size:11px;color:var(--clr-muted);margin-bottom:6px">Snapshot</div>
          <img src="${API}/snapshots/${c.snapshot_path}" style="width:100%;border-radius:8px" loading="lazy"/>
        </div>` : ''}
    `;
    document.getElementById('modal-overlay').style.display = 'flex';
  } catch (e) {
    alert('Could not load challan detail');
  }
}

function row(label, value) {
  return `<div><div style="font-size:11px;color:var(--clr-muted);margin-bottom:3px">${label}</div><div>${value}</div></div>`;
}

/* ── CSV export ────────────────────────────────────────── */
function exportCSV() {
  if (!allChallans.length) { alert('No data to export'); return; }
  const headers = ['Challan ID', 'Vehicle Type', 'Plate', 'Speed (km/h)', 'Speed Limit', 'Fine (₹)', 'Status', 'Location', 'Timestamp'];
  const rows = allChallans.map(c => [
    c.challan_id, c.vehicle_type, c.license_plate,
    c.detected_speed, c.speed_limit, c.fine_amount,
    c.status, c.location, c.timestamp
  ].map(v => `"${v}"`).join(','));
  const csv = [headers.join(','), ...rows].join('\n');
  const blob = new Blob([csv], { type: 'text/csv' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = `challans_${new Date().toISOString().slice(0, 10)}.csv`;
  a.click();
}

/* ── Helpers ───────────────────────────────────────────── */
function cap(s) { return s ? s[0].toUpperCase() + s.slice(1) : ''; }
function fmtDate(iso) {
  try { return new Date(iso + 'Z').toLocaleString(); } catch { return iso; }
}

/* Close modal on overlay click */
document.getElementById('modal-overlay')?.addEventListener('click', e => {
  if (e.target === document.getElementById('modal-overlay'))
    document.getElementById('modal-overlay').style.display = 'none';
});
