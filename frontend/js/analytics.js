const API = 'https://ai-based-speed-tracker-and-e-challan.onrender.com/';

let speedChart = null, vehicleChart = null, hourlyChart = null;

/* ── Chart defaults ─────────────────────────────────────── */
Chart.defaults.color = '#64748b';
Chart.defaults.borderColor = 'rgba(255,255,255,0.06)';
Chart.defaults.font.family = 'Inter, sans-serif';

/* ── Load analytics ─────────────────────────────────────── */
async function loadAnalytics() {
  try {
    const r = await fetch(`${API}/api/analytics`);
    if (!r.ok) throw new Error(r.statusText);
    const d = await r.json();
    renderKPIs(d);
    renderSpeedChart(d.speed_distribution);
    renderVehicleChart(d.vehicle_type_breakdown);
    renderHourlyChart(d.hourly_violations);
  } catch (e) {
    console.error('Analytics failed:', e);
  }
}

/* ── KPI cards ──────────────────────────────────────────── */
function renderKPIs(d) {
  document.getElementById('a-total-challans').textContent = d.total_challans;
  document.getElementById('a-total-fine').textContent = `₹${Number(d.total_fine_collected).toLocaleString('en-IN')}`;
  document.getElementById('a-avg-speed').textContent = `${d.avg_speed.toFixed(1)} km/h`;
  document.getElementById('a-max-speed').textContent = `${d.max_speed.toFixed(1)} km/h`;
}

/* ── Speed distribution bar chart ───────────────────────── */
function renderSpeedChart(dist) {
  const ctx = document.getElementById('chart-speed').getContext('2d');
  const labels = Object.keys(dist);
  const values = Object.values(dist);

  if (speedChart) speedChart.destroy();
  speedChart = new Chart(ctx, {
    type: 'bar',
    data: {
      labels,
      datasets: [{
        label: 'Challans',
        data: values,
        backgroundColor: [
          'rgba(34,197,94,0.7)',
          'rgba(245,158,11,0.7)',
          'rgba(239,68,68,0.7)',
          'rgba(220,38,38,0.9)',
        ],
        borderRadius: 6,
        borderSkipped: false,
      }]
    },
    options: {
      responsive: true,
      plugins: { legend: { display: false } },
      scales: {
        x: { grid: { display: false } },
        y: { beginAtZero: true, ticks: { precision: 0 } }
      }
    }
  });
}

/* ── Vehicle type doughnut ──────────────────────────────── */
function renderVehicleChart(breakdown) {
  const ctx = document.getElementById('chart-vehicle').getContext('2d');
  const labels = Object.keys(breakdown);
  const values = Object.values(breakdown);

  if (vehicleChart) vehicleChart.destroy();
  vehicleChart = new Chart(ctx, {
    type: 'doughnut',
    data: {
      labels,
      datasets: [{
        data: values,
        backgroundColor: ['#3b82f6', '#f59e0b', '#22c55e', '#6366f1', '#ef4444'],
        borderWidth: 0,
        hoverOffset: 8,
      }]
    },
    options: {
      responsive: true,
      plugins: {
        legend: {
          position: 'bottom',
          labels: { padding: 16, usePointStyle: true }
        }
      },
      cutout: '65%'
    }
  });
}

/* ── Hourly violations line chart ───────────────────────── */
function renderHourlyChart(hourly) {
  const ctx = document.getElementById('chart-hourly').getContext('2d');
  const labels = Array.from({ length: 24 }, (_, i) => `${i}:00`);
  const values = labels.map((_, i) => hourly[String(i)] || 0);

  if (hourlyChart) hourlyChart.destroy();
  hourlyChart = new Chart(ctx, {
    type: 'bar',
    data: {
      labels,
      datasets: [{
        label: 'Violations',
        data: values,
        backgroundColor: 'rgba(99,102,241,0.6)',
        borderRadius: 4,
        borderSkipped: false,
      }]
    },
    options: {
      responsive: true,
      plugins: { legend: { display: false } },
      scales: {
        x: { grid: { display: false } },
        y: { beginAtZero: true, ticks: { precision: 0 } }
      }
    }
  });
}

/* ── Init ───────────────────────────────────────────────── */
loadAnalytics();
document.getElementById('btn-refresh-analytics')?.addEventListener('click', loadAnalytics);
setInterval(loadAnalytics, 30000);
