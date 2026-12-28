/* =====================================================================
   DoseMate Health Trends — 100% Live MySQL Database
   Fetches ONLY CONFIRMED test results for the logged-in patient.
   ===================================================================== */

document.addEventListener("DOMContentLoaded", () => {
  const user = renderAppShell("trends");
  if (!user) return;

  const patientId = getActivePatientId() || user.user_id;
  const listEl = document.getElementById("metric-selector-list");
  const titleEl = document.getElementById("chart-metric-title");
  const subEl = document.getElementById("chart-metric-sub");
  const chartHost = document.getElementById("svg-chart-host");
  const tooltip = document.getElementById("chart-tooltip");
  const tbody = document.getElementById("trend-history-tbody");
  const countBadge = document.getElementById("metrics-count-badge");

  let metrics = {};
  let metricNames = [];
  let activeMetric = "";

  async function init() {
    try {
      const res = await apiRequest(`/trends/metrics?patient_id=${patientId}`);
      metrics = res.metrics || {};
      metricNames = Object.keys(metrics);
      if (countBadge) countBadge.textContent = `${metricNames.length} Confirmed Metric(s)`;

      if (metricNames.length === 0) {
        listEl.innerHTML = `<div class="empty-state" style="padding:20px;"><span class="empty-icon">📈</span><p>No confirmed lab metrics yet.</p></div>`;
        titleEl.textContent = "No Confirmed Data Yet";
        subEl.textContent = "Upload a lab report and confirm test results on the Verification page to plot health trends.";
        chartHost.innerHTML = `<div class="empty-state"><span class="empty-icon">📊</span><h3>Upload &amp; Confirm Lab Results</h3><p>Only human-verified numeric test results appear in your Health Trends chart.</p><a href="upload-report.html" class="btn btn-emerald mt-2">+ Upload Report</a></div>`;
        tbody.innerHTML = `<tr><td colspan="6" style="text-align:center; padding:24px;" class="text-muted">No confirmed readings yet.</td></tr>`;
        return;
      }

      activeMetric = metricNames[0];
      renderMetricList();
      renderChart();
    } catch (err) {
      chartHost.innerHTML = `<div class="banner-alert danger"><strong>Could not load trends</strong><span>${escapeHtml(err.message)}</span></div>`;
    }
  }

  function getStatus(val, low, high) {
    if (val > high) return { label: "Above Range", cls: "chip-pending" };
    if (val < low) return { label: "Below Range", cls: "chip-pending" };
    return { label: "In Range", cls: "chip-taken" };
  }

  function renderMetricList() {
    listEl.innerHTML = metricNames
      .map((name) => {
        const m = metrics[name];
        const last = m.points[m.points.length - 1];
        const st = getStatus(last.value, m.low, m.high);
        return `
          <button type="button" class="metric-btn ${name === activeMetric ? "is-active" : ""}" data-metric="${escapeHtml(name)}">
            <div><div class="metric-name">${escapeHtml(name)}</div><div class="metric-meta">${m.points.length} confirmed report(s)</div></div>
            <div style="text-align:right;">
              <div class="metric-val">${last.value} <span style="font-size:0.75rem;">${escapeHtml(m.unit)}</span></div>
              ${name === activeMetric ? "" : `<span class="chip ${st.cls}" style="font-size:0.68rem; padding:2px 7px;">${st.label}</span>`}
            </div>
          </button>`;
      })
      .join("");
    listEl.querySelectorAll("[data-metric]").forEach((btn) => {
      btn.addEventListener("click", () => { activeMetric = btn.dataset.metric; renderMetricList(); renderChart(); });
    });
  }

  function renderChart() {
    const m = metrics[activeMetric];
    if (!m || !m.points.length) return;
    const points = [...m.points].sort((a, b) => a.date.localeCompare(b.date));
    const latest = points[points.length - 1];
    const prev = points.length > 1 ? points[points.length - 2] : latest;
    const delta = Number((latest.value - prev.value).toFixed(2));
    const st = getStatus(latest.value, m.low, m.high);

    titleEl.textContent = activeMetric;
    subEl.textContent = `Reference Range: ${m.low}–${m.high} ${m.unit} • Confirmed readings only`;
    document.getElementById("cs-latest").textContent = `${latest.value} ${m.unit}`;
    document.getElementById("cs-previous").textContent = `${prev.value} ${m.unit}`;
    document.getElementById("cs-change").textContent = `${delta > 0 ? "+" : ""}${delta} ${m.unit}`;
    document.getElementById("cs-status").innerHTML = `<span class="chip ${st.cls}">${st.label}</span>`;

    const W = 740, H = 300, padL = 62, padR = 30, padT = 26, padB = 46;
    const innerW = W - padL - padR, innerH = H - padT - padB;
    const allVals = [...points.map((p) => p.value), m.low, m.high];
    const rawMin = Math.min(...allVals), rawMax = Math.max(...allVals);
    const margin = Math.max((rawMax - rawMin) * 0.18, 0.5);
    const minY = rawMin - margin, maxY = rawMax + margin;
    const xOf = (i) => padL + (points.length === 1 ? innerW / 2 : (i / (points.length - 1)) * innerW);
    const yOf = (v) => padT + innerH - ((v - minY) / (maxY - minY)) * innerH;

    let gridSvg = "";
    for (let i = 0; i <= 4; i++) {
      const val = minY + ((maxY - minY) * i) / 4;
      const y = yOf(val);
      gridSvg += `<line x1="${padL}" y1="${y}" x2="${W - padR}" y2="${y}" stroke="#dbe7e1" stroke-dasharray="4 4"/><text x="${padL - 10}" y="${y + 4}" text-anchor="end" fill="#4b6159" font-size="12" font-weight="600">${val.toFixed(1)}</text>`;
    }
    const bandTop = yOf(m.high), bandBot = yOf(m.low);
    const bandSvg = `<rect x="${padL}" y="${Math.min(bandTop, bandBot)}" width="${innerW}" height="${Math.max(Math.abs(bandBot - bandTop), 2)}" fill="rgba(15,104,83,0.12)" stroke="rgba(15,104,83,0.35)" stroke-dasharray="6 4" rx="4"/>`;
    const pathD = points.map((p, i) => `${i === 0 ? "M" : "L"} ${xOf(i).toFixed(1)} ${yOf(p.value).toFixed(1)}`).join(" ");
    const areaD = `${pathD} L ${xOf(points.length - 1).toFixed(1)} ${(padT + innerH).toFixed(1)} L ${xOf(0).toFixed(1)} ${(padT + innerH).toFixed(1)} Z`;
    const dotsSvg = points.map((p, i) => {
      const cx = xOf(i), cy = yOf(p.value);
      const color = p.value < m.low || p.value > m.high ? "#d97706" : "#0f765c";
      return `<g class="chart-point" data-idx="${i}" style="cursor:pointer;"><circle cx="${cx}" cy="${cy}" r="15" fill="transparent"/><circle cx="${cx}" cy="${cy}" r="7" fill="${color}" stroke="#fff" stroke-width="2.5"/><text x="${cx}" y="${cy - 14}" text-anchor="middle" fill="#0d221c" font-size="12" font-weight="800">${p.value}</text><text x="${cx}" y="${H - 16}" text-anchor="middle" fill="#4b6159" font-size="12" font-weight="700">${formatDate(p.date)}</text></g>`;
    }).join("");

    chartHost.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${escapeHtml(activeMetric)} trend"><defs><linearGradient id="dmAreaGrad" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#0f765c" stop-opacity="0.22"/><stop offset="100%" stop-color="#0f765c" stop-opacity="0.01"/></linearGradient></defs>${gridSvg}${bandSvg}<path d="${areaD}" fill="url(#dmAreaGrad)"/><path d="${pathD}" fill="none" stroke="#0f765c" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round"/>${dotsSvg}</svg>`;
    chartHost.querySelectorAll(".chart-point").forEach((g) => {
      g.addEventListener("mouseenter", () => {
        const p = points[Number(g.dataset.idx)];
        tooltip.style.display = "block";
        tooltip.innerHTML = `<strong>${escapeHtml(activeMetric)}</strong>: ${p.value} ${escapeHtml(m.unit)}<br>${formatDate(p.date)} &bull; Report #${p.report_id}`;
      });
      g.addEventListener("mousemove", (ev) => {
        const rect = chartHost.parentElement.getBoundingClientRect();
        tooltip.style.left = `${Math.min(ev.clientX - rect.left + 12, rect.width - 190)}px`;
        tooltip.style.top = `${Math.max(ev.clientY - rect.top - 72, 6)}px`;
      });
      g.addEventListener("mouseleave", () => { tooltip.style.display = "none"; });
    });

    tbody.innerHTML = [...points].reverse().map((p) => {
      const s = getStatus(p.value, m.low, m.high);
      return `<tr><td><strong>${formatDate(p.date)}</strong></td><td>#${p.report_id}</td><td><strong>${p.value} ${escapeHtml(m.unit)}</strong></td><td>${m.low} – ${m.high} ${escapeHtml(m.unit)}</td><td><span class="chip ${s.cls}">${s.label}</span></td><td><span class="chip chip-confirmed">✓ Confirmed</span></td></tr>`;
    }).join("");
  }

  init();
});
