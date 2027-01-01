/* =====================================================================
   DoseMate Human-in-the-Loop Verification — 100% Live MySQL Database
   NO static fallback data.
   ===================================================================== */

document.addEventListener("DOMContentLoaded", () => {
  const user = renderAppShell("reports");
  if (!user) return;

  const patientId = getActivePatientId() || user.user_id;
  const params = new URLSearchParams(window.location.search);
  let reportId = Number(params.get("report_id")) || Number(sessionStorage.getItem("dosemate_last_report_id")) || null;

  const reportSelect = document.getElementById("verify-report-select");
  const rawTextBox = document.getElementById("ocr-raw-text");
  const engineBadge = document.getElementById("extraction-engine-badge");
  const confBadge = document.getElementById("overall-conf-badge");
  const lowConfBanner = document.getElementById("low-conf-banner");
  const testTbody = document.getElementById("test-results-tbody");
  const medTbody = document.getElementById("extracted-meds-tbody");
  const explainLink = document.getElementById("goto-explanation-btn");
  const reExtractBtn = document.getElementById("re-extract-btn");
  const addManualBtn = document.getElementById("add-manual-test-row");
  if (addManualBtn) addManualBtn.style.display = "none";

  reExtractBtn?.addEventListener("click", async () => {
    if (!reportId) return;
    reExtractBtn.disabled = true;
    reExtractBtn.textContent = "Re-Extracting...";
    try {
      await apiRequest(`/reports/${reportId}/process`, { method: "POST", timeoutMs: 180000 });
      await apiRequest(`/reports/${reportId}/extract-test-results`, { method: "POST", timeoutMs: 30000 });
      await apiRequest(`/reports/${reportId}/extract-medicines`, { method: "POST", timeoutMs: 30000 });
      showToast("Re-extracted lab results & medicines cleanly!");
      await loadReportData();
    } catch (err) {
      showToast(`Re-extraction failed: ${err.message}`, "error");
    } finally {
      reExtractBtn.disabled = false;
      reExtractBtn.textContent = "↻ Re-Extract Report";
    }
  });

  function confClass(score) {
    if (score === null || score === undefined || score === "") return "conf-mid";
    const n = Number(score);
    return n >= 85 ? "conf-high" : n >= 65 ? "conf-mid" : "conf-low";
  }

  async function populateReportSelector() {
    try {
      const res = await apiRequest(`/reports?patient_id=${patientId}`);
      const reports = res.reports || [];
      if (reports.length === 0) {
        if (reportSelect) reportSelect.innerHTML = `<option value="">No reports uploaded yet</option>`;
        if (rawTextBox) rawTextBox.textContent = "Upload a report first to run OCR extraction and verify values.";
        if (testTbody) testTbody.innerHTML = `<tr><td colspan="7" style="text-align:center; padding:26px;" class="text-muted">No reports uploaded yet. <a href="upload-report.html" class="text-emerald fw-700">Upload a report</a></td></tr>`;
        if (medTbody) medTbody.innerHTML = `<tr><td colspan="7" style="text-align:center; padding:26px;" class="text-muted">No reports uploaded yet.</td></tr>`;
        return;
      }

      if (!reportId || !reports.some((r) => r.report_id === reportId)) reportId = reports[0].report_id;
      sessionStorage.setItem("dosemate_last_report_id", String(reportId));
      reportSelect.innerHTML = reports
        .map((r) => `<option value="${r.report_id}" ${r.report_id === reportId ? "selected" : ""}>#${r.report_id} — ${escapeHtml(r.file_name)} (${escapeHtml(r.report_type.replace("_", " "))})</option>`)
        .join("");
      reportSelect.onchange = () => {
        reportId = Number(reportSelect.value);
        sessionStorage.setItem("dosemate_last_report_id", String(reportId));
        const url = new URL(window.location.href);
        url.searchParams.set("report_id", reportId);
        window.history.replaceState({}, "", url);
        loadReportData();
      };
      loadReportData();
    } catch (err) {
      if (rawTextBox) rawTextBox.textContent = `Unable to load your report right now. Please try again.`;
    }
  }

  async function loadReportData() {
    if (!reportId) return;
    if (explainLink) explainLink.href = `report-explanation.html?report_id=${reportId}`;

    const [extRes, trRes, medRes] = await Promise.all([
      apiRequest(`/reports/${reportId}/extracted-data`).catch(() => null),
      apiRequest(`/reports/${reportId}/test-results`).catch(() => ({ test_results: [] })),
      apiRequest(`/reports/${reportId}/extracted-medicines`).catch(() => ({ medicines: [] })),
    ]);

    const testResults = trRes.test_results || [];
    const medicines = medRes.medicines || [];

    rawTextBox.textContent = extRes?.extracted_text || "No OCR extraction record found for this report yet.";
    engineBadge.textContent = extRes?.extraction_engine || "PyMuPDF + EasyOCR";
    const sc = extRes?.confidence_score;
    confBadge.className = `conf-badge ${confClass(sc)}`;
    confBadge.textContent = sc != null ? `Confidence: ${Number(sc).toFixed(1)}%` : "Manual Review Required";

    const flaggedTests = testResults.filter((r) => !r.test_value || r.confidence_score == null || Number(r.confidence_score) < 75 || String(r.test_value).includes("?"));
    const flaggedMeds = medicines.filter((m) => !m.dosage || !m.medicine_name || m.confidence_score == null || Number(m.confidence_score) < 75 || String(m.medicine_name).includes("?"));
    const totalFlagged = flaggedTests.length + flaggedMeds.length;

    if (lowConfBanner) {
      if (totalFlagged > 0 || (sc != null && Number(sc) < 75)) {
        lowConfBanner.style.display = "flex";
        const msgEl = lowConfBanner.querySelector("[data-flag-msg]");
        if (msgEl) {
          if (sc != null && Number(sc) < 75 && totalFlagged === 0) {
            msgEl.textContent = `This image appears blurry or hard to read (confidence ${Number(sc).toFixed(1)}%). DoseMate safely avoided guessing any numbers or medicine doses — please upload a clearer photo.`;
          } else {
            msgEl.textContent = `${totalFlagged} item(s) need manual check. DoseMate never guesses missing numbers or doses.`;
          }
        }
      } else {
        lowConfBanner.style.display = "none";
      }
    }

    renderTestResults(testResults);
    renderExtractedMedicines(medicines);
  }

  function renderTestResults(rows) {
    if (rows.length === 0) {
      testTbody.innerHTML = `<tr><td colspan="7" style="text-align:center; padding:26px;" class="text-muted">No structured lab test results extracted for this report.</td></tr>`;
      return;
    }
    testTbody.innerHTML = rows
      .map((r) => {
        const isLow = !r.test_value || r.confidence_score == null || Number(r.confidence_score) < 75;
        const chipCls = r.verification_status === "CONFIRMED" ? "chip-confirmed" : r.verification_status === "NEEDS_REVIEW" ? "chip-review" : "chip-pending";
        return `
          <tr class="${isLow ? "row-flagged" : ""}" data-result-row="${r.result_id}">
            <td><input class="editable-input" data-f="test_name" value="${escapeHtml(r.test_name || "")}"></td>
            <td><input class="editable-input ${!r.test_value ? "needs-attention" : ""}" data-f="test_value" value="${escapeHtml(r.test_value || "")}"></td>
            <td><input class="editable-input" data-f="unit" value="${escapeHtml(r.unit || "")}" style="max-width:100px;"></td>
            <td><input class="editable-input" data-f="reference_range" value="${escapeHtml(r.reference_range || "")}" style="max-width:130px;"></td>
            <td><span class="conf-badge ${confClass(r.confidence_score)}">${r.confidence_score != null ? `${Number(r.confidence_score).toFixed(0)}%` : "Review"}</span></td>
            <td><span class="chip ${chipCls}" data-status-chip>${escapeHtml(r.verification_status)}</span></td>
            <td>
              <div class="row" style="gap:6px;">
                <button type="button" class="btn btn-emerald btn-sm" data-verify-result="${r.result_id}" data-status="CONFIRMED">✓ Confirm</button>
                <button type="button" class="btn btn-amber btn-sm" data-verify-result="${r.result_id}" data-status="NEEDS_REVIEW">Flag</button>
              </div>
            </td>
          </tr>`;
      })
      .join("");

    testTbody.querySelectorAll("[data-verify-result]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const resultId = Number(btn.dataset.verifyResult);
        const status = btn.dataset.status;
        const row = testTbody.querySelector(`[data-result-row="${resultId}"]`);
        const test_name = row.querySelector('[data-f="test_name"]').value.trim();
        const test_value = row.querySelector('[data-f="test_value"]').value.trim();
        const unit = row.querySelector('[data-f="unit"]').value.trim() || null;
        const reference_range = row.querySelector('[data-f="reference_range"]').value.trim() || null;
        const numeric_value = test_value !== "" && !Number.isNaN(Number(test_value)) ? Number(test_value) : null;

        if (status === "CONFIRMED" && !test_value) {
          showToast("Please enter the exact test value before confirming.", "error");
          return;
        }
        try {
          await apiRequest(`/reports/test-results/${resultId}/verify`, {
            method: "PUT",
            body: JSON.stringify({ verified_by: user.user_id, test_name, test_value, numeric_value, unit, reference_range, verification_status: status }),
          });
          showToast(`"${test_name}" saved as ${status}.`);
          const chip = row.querySelector("[data-status-chip]");
          chip.textContent = status;
          chip.className = `chip ${status === "CONFIRMED" ? "chip-confirmed" : "chip-review"}`;
          if (status === "CONFIRMED") row.classList.remove("row-flagged");
        } catch (err) {
          showToast(err.message || "Verification failed.", "error");
        }
      });
    });
  }

  function renderExtractedMedicines(rows) {
    if (rows.length === 0) {
      medTbody.innerHTML = `<tr><td colspan="7" style="text-align:center; padding:26px;" class="text-muted">No medicines extracted for this report.</td></tr>`;
      return;
    }
    medTbody.innerHTML = rows
      .map((m) => {
        const isPending = m.verification_status === "PENDING";
        const isLow = !m.dosage || !m.medicine_name || m.confidence_score == null || Number(m.confidence_score) < 75;
        const chipCls = m.verification_status === "CONFIRMED" ? "chip-confirmed" : m.verification_status === "REJECTED" ? "chip-rejected" : m.verification_status === "NEEDS_REVIEW" ? "chip-review" : "chip-pending";
        return `
          <tr class="${isLow && isPending ? "row-flagged" : ""}" data-med-row="${m.extracted_medicine_id}">
            <td><input class="editable-input" data-f="medicine_name" value="${escapeHtml(m.medicine_name || "")}" ${!isPending ? "disabled" : ""}></td>
            <td><input class="editable-input ${!m.dosage ? "needs-attention" : ""}" data-f="dosage" value="${escapeHtml(m.dosage || "")}" ${!isPending ? "disabled" : ""}></td>
            <td><input class="editable-input" data-f="frequency" value="${escapeHtml(m.frequency || "")}" ${!isPending ? "disabled" : ""}></td>
            <td><input class="editable-input" data-f="instructions" value="${escapeHtml(m.instructions || "")}" ${!isPending ? "disabled" : ""}></td>
            <td><span class="conf-badge ${confClass(m.confidence_score)}">${m.confidence_score != null ? `${Number(m.confidence_score).toFixed(0)}%` : "Review"}</span></td>
            <td><span class="chip ${chipCls}">${escapeHtml(m.verification_status)}</span></td>
            <td>
              <div class="row" style="gap:6px;">
                ${
                  isPending
                    ? `<button type="button" class="btn btn-emerald btn-sm" data-verify-med="${m.extracted_medicine_id}" data-status="CONFIRMED">✓ Confirm</button>
                       <button type="button" class="btn btn-danger btn-sm" data-verify-med="${m.extracted_medicine_id}" data-status="REJECTED">Reject</button>`
                    : m.verification_status === "CONFIRMED"
                      ? `<button type="button" class="btn btn-emerald btn-sm" data-promote-med="${m.extracted_medicine_id}">+ Add to Medicines</button>`
                      : `<span class="text-muted" style="font-size:0.84rem;">Reviewed</span>`
                }
              </div>
            </td>
          </tr>`;
      })
      .join("");

    medTbody.querySelectorAll("[data-verify-med]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const medId = Number(btn.dataset.verifyMed);
        const status = btn.dataset.status;
        const row = medTbody.querySelector(`[data-med-row="${medId}"]`);
        const medicine_name = row.querySelector('[data-f="medicine_name"]').value.trim();
        const dosage = row.querySelector('[data-f="dosage"]').value.trim();
        const frequency = row.querySelector('[data-f="frequency"]').value.trim();
        const instructions = row.querySelector('[data-f="instructions"]').value.trim();
        if (status === "CONFIRMED" && (!medicine_name || !dosage)) {
          showToast("Both medicine name and dosage are required.", "error");
          return;
        }
        try {
          await apiRequest(`/reports/extracted-medicines/${medId}/verify`, {
            method: "PUT",
            body: JSON.stringify({ confirmed_by: user.user_id, medicine_name, dosage, frequency, instructions, verification_status: status }),
          });
          showToast(`Medicine marked as ${status}.`);
          loadReportData();
        } catch (err) {
          showToast(err.message || "Update failed.", "error");
        }
      });
    });

    medTbody.querySelectorAll("[data-promote-med]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          await apiRequest(`/medicines/from-extracted/${Number(btn.dataset.promoteMed)}`, { method: "POST" });
          showToast("Added to My Medicines!");
          setTimeout(() => { window.location.href = "medicines.html"; }, 600);
        } catch (err) {
          showToast(err.message || "Could not add medicine.", "error");
        }
      });
    });
  }

  populateReportSelector();
});
