/* =====================================================================
   DoseMate Caregiver Oversight — 100% Live MySQL Database
   NO static fallback data. Only shows patients linked to logged-in user.
   ===================================================================== */

document.addEventListener("DOMContentLoaded", () => {
  const user = renderAppShell("caregiver");
  if (!user) return;

  const patientGrid = document.getElementById("cg-patient-grid");
  const missedBanner = document.getElementById("cg-missed-banner");
  const reportsTbody = document.getElementById("cg-reports-tbody");
  const remindersTbody = document.getElementById("cg-reminders-tbody");
  const activePatientLabel = document.getElementById("cg-active-patient-name");
  let selectedPatientId = getActivePatientId();

  async function render() {
    try {
      const pRes = await apiRequest(`/caregiver/${user.user_id}/patients`);
      const patients = pRes.patients || [];

      if (patients.length === 0) {
        patientGrid.innerHTML = `<div class="empty-state" style="grid-column:1/-1;"><span class="empty-icon">🤝</span><h3>No caregiver connections yet</h3><p>A patient can invite you using your registered email (<strong>${escapeHtml(user.email)}</strong>) from Profile → Caregiver Connections.</p></div>`;
        missedBanner.style.display = "none";
        activePatientLabel.textContent = "None";
        reportsTbody.innerHTML = `<tr><td colspan="4" class="text-muted" style="text-align:center; padding:24px;">No authorized patients yet.</td></tr>`;
        remindersTbody.innerHTML = `<tr><td colspan="5" class="text-muted" style="text-align:center; padding:24px;">No authorized patients yet.</td></tr>`;
        return;
      }

      if (!patients.some((p) => p.patient_id === selectedPatientId && p.status === "APPROVED")) {
        const firstApproved = patients.find((p) => p.status === "APPROVED");
        selectedPatientId = firstApproved ? firstApproved.patient_id : null;
      }

      patientGrid.innerHTML = patients
        .map((p) => {
          const ok = p.status === "APPROVED";
          const sel = ok && p.patient_id === selectedPatientId;
          return `<div class="patient-card ${sel ? "is-selected" : ""}" data-select-patient="${p.patient_id}" data-approved="${ok}">
            <div class="row-between"><strong style="font-size:1.15rem;">${escapeHtml(p.full_name)}</strong><span class="chip ${ok ? "chip-granted" : p.status === "PENDING" ? "chip-pending" : "chip-revoked"}">${escapeHtml(p.status)}</span></div>
            <div class="text-muted mt-1" style="font-size:0.88rem;">${escapeHtml(p.address || "—")} &bull; Language: ${escapeHtml(p.preferred_language || "ENGLISH")}</div>
          </div>`;
        })
        .join("");

      patientGrid.querySelectorAll("[data-select-patient]").forEach((card) => {
        card.addEventListener("click", () => {
          if (card.dataset.approved !== "true") { showToast("Patient approval required.", "warning"); return; }
          selectedPatientId = Number(card.dataset.selectPatient);
          setActivePatientId(selectedPatientId);
          render();
        });
      });

      const active = patients.find((p) => p.patient_id === selectedPatientId);
      activePatientLabel.textContent = active?.full_name || "Awaiting Approval";
      if (!active || active.status !== "APPROVED") {
        missedBanner.style.display = "none";
        reportsTbody.innerHTML = `<tr><td colspan="4" class="text-muted" style="text-align:center; padding:24px;">Approval required to view reports.</td></tr>`;
        remindersTbody.innerHTML = `<tr><td colspan="5" class="text-muted" style="text-align:center; padding:24px;">Approval required to view reminders.</td></tr>`;
        return;
      }

      const [repRes, remRes] = await Promise.all([
        apiRequest(`/reports?patient_id=${selectedPatientId}`),
        apiRequest(`/reminders?patient_id=${selectedPatientId}`),
      ]);
      const reports = repRes.reports || [];
      const rems = [...(remRes.reminders || [])].sort((a, b) => b.due_at.localeCompare(a.due_at));
      const missed = rems.filter((r) => r.status === "MISSED");

      missedBanner.style.display = missed.length > 0 ? "flex" : "none";
      if (missed[0]) {
        missedBanner.querySelector("[data-cg-missed]").textContent = `${missed.length} missed dose alert(s) for ${active.full_name}.`;
      }

      document.getElementById("cg-kpi-reports").textContent = String(reports.length);
      document.getElementById("cg-kpi-pending").textContent = String(reports.filter((r) => r.processing_status === "NEEDS_REVIEW").length);
      document.getElementById("cg-kpi-missed").textContent = String(missed.length);
      const taken = rems.filter((r) => r.status === "TAKEN").length;
      document.getElementById("cg-kpi-adherence").textContent = `${rems.length ? Math.round((taken / rems.length) * 100) : 0}%`;

      const today = getTodayISO();
      const todayRems = rems
        .filter((r) => String(r.due_at).slice(0, 10) === today)
        .sort((a, b) => String(a.due_at).localeCompare(String(b.due_at)));

      reportsTbody.innerHTML = reports.length === 0
        ? `<tr><td colspan="4" class="text-muted" style="text-align:center; padding:20px;">No reports uploaded yet.</td></tr>`
        : reports.map((r) => `<tr><td><strong>${escapeHtml(r.file_name)}</strong></td><td>${formatDate(r.report_date || r.uploaded_at)}</td><td><span class="chip ${r.processing_status === "VERIFIED" ? "chip-verified" : "chip-review"}">${escapeHtml(r.processing_status.replace("_", " "))}</span></td><td><a href="verify-report.html?report_id=${r.report_id}" class="btn btn-emerald btn-sm">Review</a> <a href="report-explanation.html?report_id=${r.report_id}" class="btn btn-sm btn-ghost">Explain</a></td></tr>`).join("");

      remindersTbody.innerHTML = todayRems.length === 0
        ? `<tr><td colspan="5" class="text-muted" style="text-align:center; padding:20px;">No reminders scheduled for today (${formatDate(today)}).</td></tr>`
        : todayRems.map((r) => `<tr class="${r.status === "MISSED" ? "row-urgent" : ""}"><td>${formatDate(String(r.due_at).slice(0, 10))}</td><td>${escapeHtml(r.time_of_day)} &bull; ${escapeHtml(formatTime12(r.scheduled_time))}</td><td><strong>${escapeHtml(r.medicine_name)}</strong> (${escapeHtml(r.dosage)})</td><td><span class="chip ${r.status === "TAKEN" ? "chip-taken" : r.status === "MISSED" ? "chip-missed" : "chip-pending"}">${escapeHtml(r.status)}</span></td><td>${r.status !== "TAKEN" ? `<button type="button" class="btn btn-emerald btn-sm" data-cg-take="${r.reminder_id}">Confirm Taken</button>` : `<span class="text-emerald fw-700">✓ Done</span>`}</td></tr>`).join("");

      remindersTbody.querySelectorAll("[data-cg-take]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          try {
            await apiRequest(`/reminders/${Number(btn.dataset.cgTake)}/status`, {
              method: "PUT",
              body: JSON.stringify({ status: "TAKEN", action_by: user.user_id, notes: "Confirmed by caregiver" }),
            });
            showToast("Marked as Taken!");
            render();
          } catch (err) {
            showToast(err.message || "Update failed.", "error");
          }
        });
      });
    } catch (err) {
      patientGrid.innerHTML = `<div class="banner-alert danger" style="grid-column:1/-1;"><strong>Backend Error</strong><span>${escapeHtml(err.message)}</span></div>`;
    }
  }

  render();
});
