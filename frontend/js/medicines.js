/* =====================================================================
   DoseMate Medicines & Schedules — 100% Live MySQL Database
   NO static fallback data.
   ===================================================================== */

document.addEventListener("DOMContentLoaded", () => {
  const isAddPage = Boolean(document.getElementById("add-medicine-form"));
  const user = renderAppShell("medicines");
  if (!user) return;

  const patientId = getActivePatientId() || user.user_id;

  function addDaysISO(dateStr, days) {
    const dt = new Date(`${dateStr}T00:00:00`);
    dt.setDate(dt.getDate() + days);
    return `${dt.getFullYear()}-${String(dt.getMonth() + 1).padStart(2, "0")}-${String(dt.getDate()).padStart(2, "0")}`;
  }

  function bindSlotSelectors(root = document) {
    root.querySelectorAll(".slot-option").forEach((opt) => {
      const radio = opt.querySelector('input[type="radio"]');
      if (!radio) return;
      opt.addEventListener("click", () => {
        root.querySelectorAll(`input[name="${radio.name}"]`).forEach((r) => {
          r.closest(".slot-option")?.classList.remove("is-selected");
        });
        opt.classList.add("is-selected");
        radio.checked = true;
        const timeInput = document.getElementById("sch-time") || document.getElementById("med-time");
        if (timeInput) {
          if (radio.value === "MORNING") timeInput.value = "08:00";
          if (radio.value === "AFTERNOON") timeInput.value = "14:00";
          if (radio.value === "NIGHT") timeInput.value = "21:00";
        }
      });
    });
  }

  if (isAddPage) {
    bindSlotSelectors();
    const form = document.getElementById("add-medicine-form");
    const startInput = document.getElementById("med-start-date");
    if (startInput && !startInput.value) startInput.value = getTodayISO();

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      if (!document.getElementById("med-confirm-check")?.checked) {
        showToast("Please confirm the medicine name, dose, and timing before saving.", "error");
        return;
      }
      const medicine_name = document.getElementById("med-name").value.trim();
      const medicine_form = document.getElementById("med-form").value;
      const instructions = document.getElementById("med-instructions").value.trim();
      const dosage = document.getElementById("med-dosage").value.trim();
      const frequency = document.getElementById("med-frequency").value;
      const time_of_day = document.querySelector('input[name="time_of_day"]:checked')?.value || "MORNING";
      const timeVal = document.getElementById("med-time").value || "08:00";
      const scheduled_time = timeVal.length === 5 ? `${timeVal}:00` : timeVal;
      const start_date = document.getElementById("med-start-date").value || getTodayISO();
      const end_date = document.getElementById("med-end-date").value || null;
      const generate_days = document.getElementById("med-auto-reminders")?.checked ? 7 : 0;

      try {
        const res = await apiRequest("/medicines", {
          method: "POST",
          body: JSON.stringify({
            patient_id: patientId,
            medicine_name,
            medicine_form,
            instructions: instructions || `${dosage} • ${frequency}`,
            confirmed_by: user.user_id,
            dosage,
            frequency,
            time_of_day,
            scheduled_time,
            start_date,
            end_date,
            generate_days,
          }),
        });
        showToast(`"${medicine_name}" added! (${res.reminders_created || 0} reminder(s) scheduled)`);
        setTimeout(() => { window.location.href = "medicines.html"; }, 600);
      } catch (err) {
        showToast(err.message || "Could not save medicine.", "error");
      }
    });
    return;
  }

  const grid = document.getElementById("medicines-grid");
  const extractedPanel = document.getElementById("extracted-meds-panel");
  const extractedGrid = document.getElementById("extracted-medicines-grid");
  const filterStatus = document.getElementById("med-status-filter");
  const modal = document.getElementById("schedule-modal");
  const schForm = document.getElementById("schedule-form");
  const closeModalBtn = document.getElementById("close-schedule-modal");

  async function renderExtractedMedicines() {
    if (!extractedPanel || !extractedGrid) return;
    try {
      const res = await apiRequest(`/extracted-medicines?patient_id=${patientId}`);
      const pendingOrUnadded = (res.medicines || []).filter(
        (m) => !m.already_added && m.verification_status !== "REJECTED"
      );
      if (pendingOrUnadded.length === 0) {
        extractedPanel.style.display = "none";
        return;
      }
      extractedPanel.style.display = "block";
      extractedGrid.innerHTML = pendingOrUnadded
        .map((m) => {
          const isLow = !m.dosage || m.confidence_score == null || Number(m.confidence_score) < 75;
          const chipCls = m.verification_status === "CONFIRMED" ? "chip-confirmed" : isLow ? "chip-urgent" : "chip-pending";
          return `
            <article class="med-card" style="border-color:${isLow ? "var(--red-border)" : "var(--amber-border)"};">
              <div class="med-card-head">
                <div class="row" style="align-items:flex-start;">
                  <span class="med-icon" style="background:var(--amber-soft); color:var(--amber-text);" aria-hidden="true">📋</span>
                  <div>
                    <div class="med-name">${escapeHtml(m.medicine_name || "Unknown Medicine")}</div>
                    <div class="med-form">From Report #${m.report_id} (${escapeHtml(m.file_name)})</div>
                  </div>
                </div>
                <span class="chip ${chipCls}">${escapeHtml(m.verification_status)}</span>
              </div>
              <div class="med-instructions">
                <strong>Dosage:</strong> ${escapeHtml(m.dosage || "Missing — review required")}<br>
                <strong>Frequency:</strong> ${escapeHtml(m.frequency || "Not specified")}<br>
                <strong>Timing / Notes:</strong> ${escapeHtml(m.instructions || "—")}
              </div>
              <div class="med-card-actions">
                <button type="button" class="btn btn-emerald btn-sm" data-confirm-ext-med="${m.extracted_medicine_id}" data-ext-status="${m.verification_status}" data-ext-name="${escapeHtml(m.medicine_name || "")}" data-ext-dose="${escapeHtml(m.dosage || "")}" data-ext-freq="${escapeHtml(m.frequency || "")}" data-ext-inst="${escapeHtml(m.instructions || "")}">✓ Confirm &amp; Add to My Medicines</button>
                <a href="verify-report.html?report_id=${m.report_id}" class="btn btn-sm">Edit in Report</a>
                ${m.verification_status === "PENDING" ? `<button type="button" class="btn btn-danger btn-sm" data-reject-ext-med="${m.extracted_medicine_id}">Reject</button>` : ""}
              </div>
            </article>`;
        })
        .join("");

      extractedGrid.querySelectorAll("[data-confirm-ext-med]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const extId = Number(btn.dataset.confirmExtMed);
          const status = btn.dataset.extStatus;
          if (!btn.dataset.extDose) {
            showToast("Dosage is missing — please click 'Edit in Report' to enter it safely before confirming.", "error");
            return;
          }
          try {
            if (status === "PENDING") {
              await apiRequest(`/reports/extracted-medicines/${extId}/verify`, {
                method: "PUT",
                body: JSON.stringify({
                  confirmed_by: user.user_id,
                  medicine_name: btn.dataset.extName,
                  dosage: btn.dataset.extDose,
                  frequency: btn.dataset.extFreq || null,
                  instructions: btn.dataset.extInst || null,
                  verification_status: "CONFIRMED",
                }),
              });
            }
            await apiRequest(`/medicines/from-extracted/${extId}`, { method: "POST" });
            showToast(`"${btn.dataset.extName}" confirmed & added to My Medicines!`);
            await renderExtractedMedicines();
            await renderMedicines();
          } catch (err) {
            showToast(err.message || "Could not confirm medicine.", "error");
          }
        });
      });

      extractedGrid.querySelectorAll("[data-reject-ext-med]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const extId = Number(btn.dataset.rejectExtMed);
          try {
            await apiRequest(`/reports/extracted-medicines/${extId}/verify`, {
              method: "PUT",
              body: JSON.stringify({ confirmed_by: user.user_id, verification_status: "REJECTED" }),
            });
            showToast("Extracted medicine rejected.");
            renderExtractedMedicines();
          } catch (err) {
            showToast(err.message || "Failed to reject.", "error");
          }
        });
      });
    } catch (_) {
      extractedPanel.style.display = "none";
    }
  }

  async function renderMedicines() {
    const statusVal = filterStatus?.value || "ALL";
    try {
      const res = await apiRequest(`/medicines?patient_id=${patientId}`);
      const meds = (res.medicines || []).filter((m) => statusVal === "ALL" || m.status === statusVal);

      if (meds.length === 0) {
        grid.innerHTML = `<div class="empty-state" style="grid-column:1/-1;"><span class="empty-icon">💊</span><h3>No medicines saved yet</h3><p>Add a medicine manually or confirm one from a verified prescription report.</p><a href="add-medicine.html" class="btn btn-emerald mt-2">+ Add Medicine</a></div>`;
        return;
      }

      grid.innerHTML = meds
        .map((m) => {
          const schedules = m.schedules || [];
          const chipCls = m.status === "ACTIVE" ? "chip-active" : m.status === "PAUSED" ? "chip-paused" : "chip-completed";
          const formIcon = /syrup|liquid/i.test(m.medicine_form || "") ? "🧴" : /drop/i.test(m.medicine_form || "") ? "💧" : "💊";
          return `
            <article class="med-card">
              <div class="med-card-head">
                <div class="row" style="align-items:flex-start;">
                  <span class="med-icon" aria-hidden="true">${formIcon}</span>
                  <div>
                    <div class="med-name">${escapeHtml(m.medicine_name)}</div>
                    <div class="med-form">${escapeHtml(m.medicine_form || "Tablet")}${m.source_report_id ? ` &bull; Report #${m.source_report_id}` : " &bull; Manual"}</div>
                  </div>
                </div>
                <span class="chip ${chipCls}">${escapeHtml(m.status)}</span>
              </div>
              <div class="med-instructions"><strong>Instructions:</strong> ${escapeHtml(m.instructions || "Follow doctor's prescription")}</div>
              <div>
                <div class="text-muted fw-700 mb-1" style="font-size:0.82rem; text-transform:uppercase;">Schedules (${schedules.length})</div>
                <div class="schedule-list">
                  ${
                    schedules.length === 0
                      ? `<div class="text-muted" style="font-size:0.9rem;">No schedule yet — add a Morning, Afternoon, or Night slot.</div>`
                      : schedules
                          .map((s) => {
                            const slotCls = s.time_of_day === "MORNING" ? "slot-morning" : s.time_of_day === "AFTERNOON" ? "slot-afternoon" : "slot-night";
                            const emoji = s.time_of_day === "MORNING" ? "🌅" : s.time_of_day === "AFTERNOON" ? "☀️" : "🌙";
                            return `<div class="schedule-pill"><div><span class="slot-badge ${slotCls}">${emoji} ${escapeHtml(s.time_of_day)}</span> <strong style="margin-left:6px;">${escapeHtml(formatTime12(s.scheduled_time))}</strong><div class="text-muted" style="font-size:0.82rem; margin-top:3px;">${escapeHtml(s.dosage)} &bull; ${escapeHtml(s.frequency || "Daily")}</div></div><button type="button" class="btn btn-sm" data-gen-rem="${s.schedule_id}" data-start="${escapeHtml(s.start_date)}" data-end="${escapeHtml(s.end_date || "")}">${s.end_date ? "Sync All" : "Generate 7d"}</button></div>`;
                          })
                          .join("")
                  }
                </div>
              </div>
              <div class="med-card-actions">
                <button type="button" class="btn btn-emerald btn-sm" data-open-sch="${m.medicine_id}" data-med-name="${escapeHtml(m.medicine_name)}">+ Add Schedule</button>
                <button type="button" class="btn btn-sm" data-toggle-status="${m.medicine_id}" data-cur-status="${m.status}">${m.status === "ACTIVE" ? "Pause" : "Activate"}</button>
                <button type="button" class="btn btn-danger btn-sm" data-del-med="${m.medicine_id}">Remove</button>
              </div>
            </article>`;
        })
        .join("");

      grid.querySelectorAll("[data-open-sch]").forEach((btn) => {
        btn.addEventListener("click", () => {
          document.getElementById("sch-medicine-id").value = btn.dataset.openSch;
          document.getElementById("sch-modal-title").textContent = `Add Schedule — ${btn.dataset.medName}`;
          document.getElementById("sch-start-date").value = getTodayISO();
          modal.classList.add("open");
        });
      });

      grid.querySelectorAll("[data-gen-rem]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const schId = Number(btn.dataset.genRem);
          const startDate = getTodayISO() >= btn.dataset.start ? getTodayISO() : btn.dataset.start;
          const endDate = btn.dataset.end ? btn.dataset.end : addDaysISO(startDate, 6);
          if (endDate < startDate) {
            showToast("This schedule has already ended.", "warning");
            return;
          }
          try {
            const res = await apiRequest(`/schedules/${schId}/generate-reminders?start_date=${startDate}&end_date=${endDate}`, { method: "POST" });
            showToast(`${res.reminders_created ?? 0} reminder(s) scheduled!`);
          } catch (err) {
            showToast(err.message || "Could not generate reminders.", "error");
          }
        });
      });

      grid.querySelectorAll("[data-toggle-status]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const nextStatus = btn.dataset.curStatus === "ACTIVE" ? "PAUSED" : "ACTIVE";
          try {
            await apiRequest(`/medicines/${Number(btn.dataset.toggleStatus)}`, { method: "PUT", body: JSON.stringify({ status: nextStatus }) });
            showToast(`Medicine updated to ${nextStatus}.`);
            renderMedicines();
          } catch (err) {
            showToast(err.message || "Update failed.", "error");
          }
        });
      });

      grid.querySelectorAll("[data-del-med]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          if (!confirm("Remove this medicine and its schedules?")) return;
          try {
            await apiRequest(`/medicines/${Number(btn.dataset.delMed)}`, { method: "DELETE" });
            showToast("Medicine deleted.");
            renderMedicines();
          } catch (err) {
            showToast(err.message || "Delete failed.", "error");
          }
        });
      });
    } catch (err) {
      grid.innerHTML = `<div class="banner-alert danger" style="grid-column:1/-1;"><strong>Could not load medicines</strong><span>${escapeHtml(err.message)}</span></div>`;
    }
  }

  if (modal) {
    bindSlotSelectors(modal);
    closeModalBtn?.addEventListener("click", () => modal.classList.remove("open"));
    modal.addEventListener("click", (e) => { if (e.target === modal) modal.classList.remove("open"); });
  }

  schForm?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const medicine_id = Number(document.getElementById("sch-medicine-id").value);
    const dosage = document.getElementById("sch-dosage").value.trim();
    const frequency = document.getElementById("sch-frequency").value;
    const time_of_day = schForm.querySelector('input[name="sch_time_of_day"]:checked')?.value || "MORNING";
    const timeVal = document.getElementById("sch-time").value || "08:00";
    const scheduled_time = timeVal.length === 5 ? `${timeVal}:00` : timeVal;
    const start_date = document.getElementById("sch-start-date").value || getTodayISO();
    const end_date = document.getElementById("sch-end-date").value || null;
    try {
      const res = await apiRequest(`/medicines/${medicine_id}/schedules`, {
        method: "POST",
        body: JSON.stringify({ medicine_id, dosage, frequency, time_of_day, scheduled_time, start_date, end_date }),
      });
      const count = res.reminders_created ?? 0;
      showToast(`Schedule saved & ${count} reminder(s) added to Reminders!`);
      modal.classList.remove("open");
      renderMedicines();
    } catch (err) {
      showToast(err.message || "Could not create schedule.", "error");
    }
  });

  filterStatus?.addEventListener("change", renderMedicines);
  renderExtractedMedicines();
  renderMedicines();
});
