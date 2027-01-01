/* =====================================================================
   DoseMate Reports Module — 100% Live MySQL Database Data
   Upload: POST /reports/upload -> /process -> /extract-test-results -> /extract-medicines
   History: GET /reports?patient_id=...
   ===================================================================== */

document.addEventListener("DOMContentLoaded", () => {
  const isUpload = Boolean(document.getElementById("upload-report-form"));
  const user = renderAppShell(isUpload ? "upload" : "reports");
  if (!user) return;

  const patientId = getActivePatientId() || user.user_id;

  if (isUpload) {
    const dropzone = document.getElementById("dropzone");
    const fileInput = document.getElementById("report-file");
    const fileMeta = document.getElementById("file-meta");
    const fileNameEl = document.getElementById("selected-file-name");
    const fileSizeEl = document.getElementById("selected-file-size");
    const previewImg = document.getElementById("file-preview-img");
    const blurAlert = document.getElementById("blur-warning-box");
    const form = document.getElementById("upload-report-form");
    const processPanel = document.getElementById("processing-panel");
    const progressFill = document.getElementById("progress-fill");
    const processMsg = document.getElementById("processing-message");
    const errorBox = document.getElementById("upload-error");

    const dateInput = document.getElementById("report-date");
    if (dateInput && !dateInput.value) dateInput.value = getTodayISO();

    const allowedExt = [".pdf", ".jpg", ".jpeg", ".png"];
    const maxBytes = 10 * 1024 * 1024;
    let selectedFile = null;

    function setStep(idx, status) {
      const el = document.querySelector(`[data-step="${idx}"]`);
      if (!el) return;
      el.classList.remove("is-active", "is-done");
      if (status === "active") el.classList.add("is-active");
      if (status === "done") el.classList.add("is-done");
    }

    function checkImageSharpness(file) {
      if (!blurAlert) return;
      blurAlert.style.display = "none";
      if (!file.type.startsWith("image/")) return;
      const reader = new FileReader();
      reader.onload = (ev) => {
        const img = new Image();
        img.onload = () => {
          const canvas = document.createElement("canvas");
          const w = 160;
          const h = Math.max(60, Math.round((img.height / img.width) * w));
          canvas.width = w;
          canvas.height = h;
          const ctx = canvas.getContext("2d");
          ctx.drawImage(img, 0, 0, w, h);
          const data = ctx.getImageData(0, 0, w, h).data;
          let sum = 0, sumSq = 0, count = 0;
          for (let y = 1; y < h - 1; y++) {
            for (let x = 1; x < w - 1; x++) {
              const i = (y * w + x) * 4;
              const l = 0.3 * data[i] + 0.59 * data[i + 1] + 0.11 * data[i + 2];
              const lR = 0.3 * data[i + 4] + 0.59 * data[i + 5] + 0.11 * data[i + 6];
              const lD = 0.3 * data[i + w * 4] + 0.59 * data[i + w * 4 + 1] + 0.11 * data[i + w * 4 + 2];
              const diff = Math.abs(l - lR) + Math.abs(l - lD);
              sum += diff; sumSq += diff * diff; count++;
            }
          }
          const mean = sum / Math.max(count, 1);
          const variance = sumSq / Math.max(count, 1) - mean * mean;
          if (variance < 160 || file.name.toLowerCase().includes("blur")) blurAlert.style.display = "flex";
        };
        img.src = ev.target.result;
      };
      reader.readAsDataURL(file);
    }

    function handleFileSelection(file) {
      if (errorBox) errorBox.style.display = "none";
      if (!file) return;
      const ext = "." + file.name.split(".").pop().toLowerCase();
      if (!allowedExt.includes(ext)) {
        setAlert(errorBox, "Only PDF, JPG, JPEG, and PNG files are allowed.", "error");
        return;
      }
      if (file.size === 0 || file.size > maxBytes) {
        setAlert(errorBox, "File must be non-empty and under 10 MB.", "error");
        return;
      }
      selectedFile = file;
      fileNameEl.textContent = file.name;
      fileSizeEl.textContent = `${(file.size / 1024).toFixed(1)} KB • ${ext.replace(".", "").toUpperCase()}`;
      fileMeta.classList.add("visible");
      if (previewImg) {
        if (file.type.startsWith("image/")) {
          previewImg.src = URL.createObjectURL(file);
          previewImg.style.display = "block";
        } else {
          previewImg.style.display = "none";
        }
      }
      checkImageSharpness(file);
    }

    dropzone?.addEventListener("click", () => fileInput.click());
    dropzone?.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); fileInput.click(); } });
    fileInput?.addEventListener("change", () => handleFileSelection(fileInput.files[0]));
    dropzone?.addEventListener("dragover", (e) => { e.preventDefault(); dropzone.classList.add("dragover"); });
    dropzone?.addEventListener("dragleave", () => dropzone.classList.remove("dragover"));
    dropzone?.addEventListener("drop", (e) => { e.preventDefault(); dropzone.classList.remove("dragover"); handleFileSelection(e.dataTransfer.files[0]); });

    document.getElementById("clear-file-btn")?.addEventListener("click", () => {
      selectedFile = null;
      fileInput.value = "";
      fileMeta.classList.remove("visible");
      if (blurAlert) blurAlert.style.display = "none";
    });

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      if (!selectedFile) {
        setAlert(errorBox, "Please select a PDF or image report to upload.", "error");
        return;
      }
      const reportType = document.getElementById("report-type").value;
      const submitBtn = document.getElementById("upload-submit-btn");
      submitBtn.disabled = true;
      processPanel.classList.add("active");
      errorBox.style.display = "none";

      try {
        setStep(1, "active");
        progressFill.style.width = "20%";
        processMsg.textContent = "Uploading your document securely...";
        const fd = new FormData();
        fd.append("file", selectedFile);
        fd.append("patient_id", String(patientId));
        fd.append("uploaded_by", String(user.user_id));
        fd.append("report_type", reportType);
        const uploadRes = await apiRequest("/reports/upload", { method: "POST", body: fd, timeoutMs: 30000 });
        const reportId = uploadRes.report_id;
        setStep(1, "done");

        setStep(2, "active");
        progressFill.style.width = "50%";
        processMsg.textContent = "Reading report text... (images can take 20–40 seconds)";
        await apiRequest(`/reports/${reportId}/process`, { method: "POST", timeoutMs: 180000 });
        setStep(2, "done");

        setStep(3, "active");
        progressFill.style.width = "75%";
        processMsg.textContent = "Extracting lab test values, units, and reference ranges...";
        if (reportType === "LAB_REPORT" || reportType === "OTHER") {
          await apiRequest(`/reports/${reportId}/extract-test-results`, { method: "POST", timeoutMs: 30000 });
        }
        setStep(3, "done");

        setStep(4, "active");
        progressFill.style.width = "92%";
        processMsg.textContent = "Extracting medicines, doses, and frequencies...";
        await apiRequest(`/reports/${reportId}/extract-medicines`, { method: "POST", timeoutMs: 30000 });
        setStep(4, "done");

        progressFill.style.width = "100%";
        processMsg.textContent = "Done! Redirecting to verification...";
        sessionStorage.setItem("dosemate_last_report_id", String(reportId));
        showToast("Report uploaded and processed! Please review the extracted values.");
        setTimeout(() => { window.location.href = `verify-report.html?report_id=${reportId}`; }, 700);
      } catch (err) {
        processPanel.classList.remove("active");
        setAlert(errorBox, `Upload/OCR failed: ${err.message}`, "error");
      } finally {
        submitBtn.disabled = false;
      }
    });

    // Always show the user's already-uploaded reports from MySQL right on the Upload tab
    const recentTbody = document.getElementById("upload-recent-reports-tbody");
    if (recentTbody) {
      apiRequest(`/reports?patient_id=${patientId}`)
        .then((res) => {
          const reps = res.reports || [];
          if (reps.length === 0) {
            recentTbody.innerHTML = `<tr><td colspan="6" style="text-align:center; padding:22px;" class="text-muted">No reports uploaded yet for your account.</td></tr>`;
            return;
          }
          recentTbody.innerHTML = reps
            .map((r) => {
              const statusCls = r.processing_status === "VERIFIED" ? "chip-verified" : r.processing_status === "FAILED" ? "chip-failed" : "chip-review";
              return `<tr><td>#${r.report_id}</td><td><strong>${escapeHtml(r.file_name)}</strong></td><td>${escapeHtml(r.report_type.replace("_", " "))}</td><td>${formatDate(r.report_date || r.uploaded_at)}</td><td><span class="chip ${statusCls}">${escapeHtml(r.processing_status.replace("_", " "))}</span></td><td><div class="row" style="gap:6px;"><a href="verify-report.html?report_id=${r.report_id}" class="btn btn-emerald btn-sm">✓ Verify</a><a href="report-explanation.html?report_id=${r.report_id}" class="btn btn-voice btn-sm">🔊 Explain</a></div></td></tr>`;
            })
            .join("");
        })
        .catch(() => {
          recentTbody.innerHTML = `<tr><td colspan="6" style="text-align:center; padding:22px;" class="text-red">Unable to load your reports right now.</td></tr>`;
        });
    }
    return;
  }

  // History Page
  const tbody = document.getElementById("reports-history-tbody");
  const searchInput = document.getElementById("filter-search");
  const typeSelect = document.getElementById("filter-type");
  const statusSelect = document.getElementById("filter-status");
  const countLabel = document.getElementById("history-count");
  let allReports = [];

  async function loadReports() {
    try {
      const res = await apiRequest(`/reports?patient_id=${patientId}`);
      allReports = res.reports || [];
      renderTable();
    } catch (err) {
      if (countLabel) countLabel.textContent = "Could not load reports";
      tbody.innerHTML = `<tr><td colspan="6" class="text-red" style="text-align:center; padding:26px;">Unable to load reports right now. Please try again.</td></tr>`;
    }
  }

  function renderTable() {
    const q = (searchInput?.value || "").trim().toLowerCase();
    const tFilter = typeSelect?.value || "ALL";
    const sFilter = statusSelect?.value || "ALL";
    const filtered = allReports.filter((r) => {
      if (q && !r.file_name.toLowerCase().includes(q) && !String(r.report_id).includes(q)) return false;
      if (tFilter !== "ALL" && r.report_type !== tFilter) return false;
      if (sFilter !== "ALL" && r.processing_status !== sFilter) return false;
      return true;
    });

    if (countLabel) countLabel.textContent = `Showing ${filtered.length} of ${allReports.length} report(s)`;
    if (filtered.length === 0) {
      tbody.innerHTML = `<tr><td colspan="6" style="text-align:center; padding:32px;" class="text-muted">No reports found. <a href="upload-report.html" class="text-emerald fw-700">Upload your first report</a></td></tr>`;
      return;
    }

    tbody.innerHTML = filtered
      .map((r) => {
        const statusCls = r.processing_status === "VERIFIED" ? "chip-verified" : r.processing_status === "FAILED" ? "chip-failed" : r.processing_status === "NEEDS_REVIEW" ? "chip-review" : "chip-info";
        return `<tr><td>#${r.report_id}</td><td><strong>${escapeHtml(r.file_name)}</strong><br><span class="text-muted" style="font-size:0.82rem;">${escapeHtml(r.file_type)}</span></td><td>${escapeHtml(r.report_type.replace("_", " "))}</td><td>${formatDate(r.report_date || r.uploaded_at)}</td><td><span class="chip ${statusCls}">${escapeHtml(r.processing_status.replace("_", " "))}</span></td><td><div class="row" style="gap:6px;"><a href="verify-report.html?report_id=${r.report_id}" class="btn btn-emerald btn-sm">✓ Verify</a><a href="report-explanation.html?report_id=${r.report_id}" class="btn btn-voice btn-sm">🔊 Explain</a></div></td></tr>`;
      })
      .join("");
  }

  searchInput?.addEventListener("input", renderTable);
  typeSelect?.addEventListener("change", renderTable);
  statusSelect?.addEventListener("change", renderTable);
  loadReports();
});
