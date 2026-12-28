/* =====================================================================
   DoseMate Patient Dashboard — 100% Live MySQL Database Data
   NO static/hardcoded seed data. All records fetched for logged-in user.
   ===================================================================== */

document.addEventListener("DOMContentLoaded", () => {
  const user = renderAppShell("dashboard");
  if (!user) return;

  const renderDashboard = async () => {
    const patientId = getActivePatientId() || user.user_id;
    const today = getTodayISO();

    const greeting = document.getElementById("greeting");
    const dateEl = document.getElementById("today-date");
    const hour = new Date().getHours();
    const greetKey = hour < 12 ? "greeting_morning" : hour < 17 ? "greeting_afternoon" : "greeting_evening";
    const firstName = (user.full_name || "User").trim().split(" ")[0];
    if (greeting) greeting.textContent = `${t(greetKey)}, ${firstName}!`;
    if (dateEl) {
      dateEl.textContent = new Date().toLocaleDateString("en-IN", {
        weekday: "long", day: "numeric", month: "long", year: "numeric",
      });
    }

    const listEl = document.getElementById("today-schedule-list");
    const latestBox = document.getElementById("latest-report-card");
    const recentTbody = document.getElementById("recent-reports-tbody");

    try {
      const [repRes, medRes, remRes] = await Promise.all([
        apiRequest(`/reports?patient_id=${patientId}`),
        apiRequest(`/medicines?patient_id=${patientId}`),
        apiRequest(`/reminders?patient_id=${patientId}`),
      ]);

      const reports = repRes.reports || [];
      const activeMeds = (medRes.medicines || []).filter((m) => m.status === "ACTIVE");
      const allReminders = remRes.reminders || [];
      const todayReminders = allReminders.filter((r) => String(r.due_at).startsWith(today));

      const takenCount = todayReminders.filter((r) => r.status === "TAKEN").length;
      const pendingCount = todayReminders.filter((r) => r.status === "PENDING" || r.status === "SNOOZED").length;
      const needsReviewCount = reports.filter((r) => r.processing_status === "NEEDS_REVIEW" || r.processing_status === "UPLOADED").length;
      const missedCount = allReminders.filter((r) => r.status === "MISSED").length;

      document.getElementById("kpi-reports").textContent = String(reports.length).padStart(2, "0");
      document.getElementById("kpi-reports-foot").textContent = `${needsReviewCount} ${t("kpi_awaiting")}`;
      document.getElementById("kpi-medicines").textContent = String(activeMeds.length).padStart(2, "0");
      document.getElementById("kpi-completed").textContent = `${takenCount} / ${todayReminders.length}`;
      const pct = todayReminders.length ? Math.round((takenCount / todayReminders.length) * 100) : 0;
      document.getElementById("kpi-completed-foot").textContent = todayReminders.length
        ? `${pct}% ${t("kpi_pct_done")}`
        : t("kpi_no_doses_today");

      // Animate live SVG adherence ring gauge in hero banner
      const ringEl = document.getElementById("hero-ring-progress");
      const ringPct = document.getElementById("hero-ring-pct");
      const ringSub = document.getElementById("hero-ring-sub");
      if (ringEl) {
        const circumference = 251.3;
        const offset = circumference - (circumference * pct) / 100;
        requestAnimationFrame(() => { ringEl.style.strokeDashoffset = String(offset); });
      }
      if (ringPct) ringPct.textContent = `${pct}%`;
      if (ringSub) ringSub.textContent = `${takenCount} ${t("of_word")} ${todayReminders.length} ${t("taken")}`;
      document.getElementById("kpi-pending").textContent = String(pendingCount).padStart(2, "0");
      const nextDue = todayReminders.find((r) => r.status === "PENDING" || r.status === "SNOOZED");
      document.getElementById("kpi-pending-foot").textContent = nextDue
        ? `${t("kpi_next_at")} ${formatTime12(nextDue.scheduled_time)}`
        : t("kpi_no_pending");
      document.getElementById("schedule-summary").textContent = `${takenCount} ${t("of_word")} ${todayReminders.length} ${t("kpi_taken_today_fmt")}`;

      const missedBanner = document.getElementById("missed-alert-banner");
      if (missedBanner) {
        missedBanner.style.display = missedCount > 0 ? "flex" : "none";
        const txt = missedBanner.querySelector("[data-missed-text]");
        if (txt) txt.textContent = `${missedCount} missed dose(s) recorded in your database history.`;
      }

      if (listEl) {
        if (todayReminders.length === 0) {
          listEl.innerHTML = `<div class="empty-state"><span class="empty-icon">💊</span><h3>No medicine reminders for today</h3><p>Add a medicine and generate reminders to see your daily schedule here.</p><a href="add-medicine.html" class="btn btn-emerald mt-2">+ Add Medicine</a></div>`;
        } else {
          listEl.innerHTML = todayReminders
            .map((rem) => {
              const slot = rem.time_of_day || "MORNING";
              const slotIcon = slot === "MORNING" ? "🌅" : slot === "AFTERNOON" ? "☀️" : "🌙";
              const iconClass = slot === "MORNING" ? "amber" : slot === "AFTERNOON" ? "blue" : "mint";
              const chipClass =
                rem.status === "TAKEN" ? "chip-taken"
                  : rem.status === "SNOOZED" ? "chip-pending"
                    : rem.status === "SKIPPED" ? "chip-skipped"
                      : rem.status === "MISSED" ? "chip-missed" : "chip-pending";
              const slotLabel = slot === "MORNING" ? t("morning") : slot === "AFTERNOON" ? t("afternoon") : t("night");
              return `
                <div class="dose-row">
                  <div class="dose-left">
                    <span class="dose-icon ${iconClass}" aria-hidden="true">${slotIcon}</span>
                    <div>
                      <div class="dose-time">${escapeHtml(slotLabel)} &bull; ${escapeHtml(formatTime12(rem.scheduled_time))}</div>
                      <div class="dose-name">${escapeHtml(rem.medicine_name)} — ${escapeHtml(rem.dosage)}</div>
                      <div class="dose-note">${escapeHtml(rem.instructions || rem.frequency || "")}</div>
                    </div>
                  </div>
                  <div class="dose-actions">
                    <span class="chip ${chipClass}">${escapeHtml(t(rem.status.toLowerCase()) || rem.status)}</span>
                    ${
                      rem.status === "TAKEN" || rem.status === "SKIPPED"
                        ? `<button type="button" class="btn btn-sm" disabled aria-disabled="true" style="opacity:0.55; cursor:not-allowed;">${rem.status === "TAKEN" ? `✓ ${t("taken")}` : `✕ ${t("skipped")}`}</button>`
                        : `<button type="button" class="btn btn-emerald btn-sm" data-dash-action="TAKEN" data-id="${rem.reminder_id}">✓ ${t("taken")}</button>
                           <button type="button" class="btn btn-amber btn-sm" data-dash-action="SNOOZED" data-id="${rem.reminder_id}">⏰ ${t("snooze_15")}</button>
                           <button type="button" class="btn btn-sm" data-dash-action="SKIPPED" data-id="${rem.reminder_id}">${t("skip")}</button>`
                    }
                  </div>
                </div>
              `;
            })
            .join("");

          listEl.querySelectorAll("[data-dash-action]").forEach((btn) => {
            btn.addEventListener("click", async () => {
              const id = Number(btn.dataset.id);
              const action = btn.dataset.dashAction;
              try {
                await apiRequest(`/reminders/${id}/status`, {
                  method: "PUT",
                  body: JSON.stringify({ status: action, action_by: user.user_id, snooze_minutes: 15 }),
                });
                showToast(action === "TAKEN" ? "Saved: Taken!" : action === "SNOOZED" ? "Snoozed for 15 minutes." : "Saved: Skipped.");
                renderDashboard();
              } catch (err) {
                showToast(err.message || "Could not update reminder status.", "error");
              }
            });
          });
        }
      }

      if (latestBox) {
        const latest = reports[0];
        if (!latest) {
          latestBox.innerHTML = `<div class="empty-state" style="padding:24px;"><span class="empty-icon">📄</span><h3>No reports yet</h3><p>Upload your first PDF or image report to extract and review values.</p><a href="upload-report.html" class="btn btn-emerald mt-2">+ Upload Report</a></div>`;
        } else {
          const chipCls = latest.processing_status === "VERIFIED" ? "chip-verified" : latest.processing_status === "FAILED" ? "chip-failed" : "chip-pending";
          const repTypeLabel = t(`status_${String(latest.report_type || "OTHER").toLowerCase()}`);
          const repStatusLabel = t(`status_${String(latest.processing_status || "NEEDS_REVIEW").toLowerCase()}`);
          latestBox.innerHTML = `
            <div class="report-preview-box">
              <span class="kpi-icon mint" aria-hidden="true">📄</span>
              <div>
                <div class="dose-name" style="font-size:1rem;">${escapeHtml(latest.file_name)}</div>
                <div class="dose-note">${escapeHtml(latest.file_type)} &bull; ${escapeHtml(repTypeLabel)} &bull; ${formatDate(latest.report_date || latest.uploaded_at)}</div>
              </div>
            </div>
            <span class="chip ${chipCls}">${escapeHtml(repStatusLabel)}</span>
            <div class="stack mt-2" style="gap:10px;">
              <a href="verify-report.html?report_id=${latest.report_id}" class="btn btn-emerald">✓ ${t("review_values")}</a>
              <a href="report-explanation.html?report_id=${latest.report_id}" class="btn btn-voice">🔊 ${t("view_explanation")}</a>
            </div>
          `;
        }
      }

      if (recentTbody) {
        if (reports.length === 0) {
          recentTbody.innerHTML = `<tr><td colspan="5" style="text-align:center; padding:26px;" class="text-muted">No reports uploaded yet for your account.</td></tr>`;
        } else {
          recentTbody.innerHTML = reports
            .slice(0, 5)
            .map((r) => {
              const cls = r.processing_status === "VERIFIED" ? "chip-verified" : r.processing_status === "FAILED" ? "chip-failed" : "chip-pending";
              const rType = t(`status_${String(r.report_type || "OTHER").toLowerCase()}`);
              const rStatus = t(`status_${String(r.processing_status || "NEEDS_REVIEW").toLowerCase()}`);
              return `<tr><td><strong>${escapeHtml(r.file_name)}</strong></td><td>${escapeHtml(rType)}</td><td>${formatDate(r.report_date || r.uploaded_at)}</td><td><span class="chip ${cls}">${escapeHtml(rStatus)}</span></td><td><a href="verify-report.html?report_id=${r.report_id}" class="btn btn-sm">${t("act_verify")}</a> <a href="report-explanation.html?report_id=${r.report_id}" class="btn btn-sm btn-ghost">${t("act_explain")}</a></td></tr>`;
            })
            .join("");
        }
      }

      const voiceBtn = document.getElementById("dashboard-speak-btn");
      if (voiceBtn) {
        voiceBtn.onclick = () => {
          const lang = getLang();
          let text;
          if (todayReminders.length === 0) {
            text =
              lang === "hi"
                ? `${t(greetKey)} ${firstName}। आज के लिए आपकी कोई दवाई निर्धारित नहीं है।`
                : lang === "mr"
                  ? `${t(greetKey)} ${firstName}. आजसाठी तुमचे कोणतेही औषध निश्चित नाही.`
                  : `${t(greetKey)} ${firstName}. You have no medicine reminders scheduled for today.`;
          } else {
            const listSpoken = todayReminders
              .map((r) => {
                const slotWord = t(String(r.time_of_day || "MORNING").toLowerCase());
                const statusWord = t(String(r.status || "PENDING").toLowerCase());
                const timeStr = formatTime12(r.scheduled_time);
                if (lang === "hi") return `${slotWord} ${timeStr} बजे, ${r.medicine_name} ${r.dosage}, स्थिति ${statusWord}।`;
                if (lang === "mr") return `${slotWord} ${timeStr} वाजता, ${r.medicine_name} ${r.dosage}, स्थिती ${statusWord}.`;
                return `${slotWord} at ${timeStr}, ${r.medicine_name} ${r.dosage}, status ${statusWord}.`;
              })
              .join(" ");
            text =
              lang === "hi"
                ? `${t(greetKey)} ${firstName}। आज आपकी ${todayReminders.length} दवाइयाँ निर्धारित हैं। ${listSpoken}`
                : lang === "mr"
                  ? `${t(greetKey)} ${firstName}. आज तुमची ${todayReminders.length} औषधे निश्चित आहेत. ${listSpoken}`
                  : `${t(greetKey)} ${firstName}. You have ${todayReminders.length} medicines scheduled today. ${listSpoken}`;
          }
          speakText(text, lang, voiceBtn);
        };
      }
    } catch (err) {
      if (listEl) listEl.innerHTML = `<div class="banner-alert danger"><strong>Unable to load your schedule</strong><span>Please make sure DoseMate is connected and try refreshing.</span></div>`;
      if (latestBox) latestBox.innerHTML = `<p class="text-red">Backend unreachable.</p>`;
      if (recentTbody) recentTbody.innerHTML = `<tr><td colspan="5" class="text-red" style="text-align:center; padding:20px;">Could not load reports.</td></tr>`;
    }
  };

  renderDashboard();
  window.addEventListener("dosemate:langchange", renderDashboard);
});
