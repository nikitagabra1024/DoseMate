/* =====================================================================
   DoseMate Reminders — 100% Live MySQL Database
   NO static fallback data.
   ===================================================================== */

document.addEventListener("DOMContentLoaded", () => {
  const user = renderAppShell("reminders");
  if (!user) return;

  const patientId = getActivePatientId() || user.user_id;
  let activeTab = "today";

  const slotsContainer = document.getElementById("reminders-container");
  const speakBtn = document.getElementById("speak-reminders-btn");
  const generateAllBtn = document.getElementById("generate-today-btn");
  let latestSpeechText = "You have no medicine reminders scheduled for today.";

  if (speakBtn) {
    speakBtn.addEventListener("click", () => {
      speakText(latestSpeechText, getLang(), speakBtn);
    });
  }

  async function render(allowAutoSync = true) {
    const today = getTodayISO();
    try {
      let [remRes, histRes] = await Promise.all([
        apiRequest(`/reminders?patient_id=${patientId}`),
        apiRequest(`/reminders/history?patient_id=${patientId}`),
      ]);
      let allReminders = remRes.reminders || [];
      let historyEvents = histRes.events || [];
      let todayRems = allReminders.filter((r) => String(r.due_at).startsWith(today));

      // Auto-sync reminders once if active schedules exist for today but reminders weren't generated yet
      if (allowAutoSync && todayRems.length === 0) {
        const medRes = await apiRequest(`/medicines?patient_id=${patientId}`).catch(() => null);
        const endDt = new Date(`${today}T00:00:00`);
        endDt.setDate(endDt.getDate() + 6);
        const end = `${endDt.getFullYear()}-${String(endDt.getMonth() + 1).padStart(2, "0")}-${String(endDt.getDate()).padStart(2, "0")}`;
        let createdAny = 0;
        for (const m of ((medRes && medRes.medicines) || []).filter((x) => x.status === "ACTIVE")) {
          for (const sch of (m.schedules || []).filter((s) => s.is_enabled)) {
            const sStart = today >= sch.start_date ? today : sch.start_date;
            const sEnd = sch.end_date && end > sch.end_date ? sch.end_date : end;
            if (sStart <= sEnd) {
              const g = await apiRequest(`/schedules/${sch.schedule_id}/generate-reminders?start_date=${sStart}&end_date=${sEnd}`, { method: "POST" }).catch(() => null);
              if (g) createdAny += Number(g.reminders_created || 0);
            }
          }
        }
        if (createdAny > 0) {
          remRes = await apiRequest(`/reminders?patient_id=${patientId}`);
          allReminders = remRes.reminders || [];
          todayRems = allReminders.filter((r) => String(r.due_at).startsWith(today));
        }
      }

      const upcomingRems = allReminders.filter((r) => String(r.due_at).slice(0, 10) > today);

      document.getElementById("stat-total").textContent = String(todayRems.length);
      document.getElementById("stat-taken").textContent = String(todayRems.filter((r) => r.status === "TAKEN").length);
      document.getElementById("stat-pending").textContent = String(todayRems.filter((r) => r.status === "PENDING" || r.status === "SNOOZED").length);
      document.getElementById("stat-missed").textContent = String(allReminders.filter((r) => r.status === "MISSED").length);

      if (activeTab === "today") renderGroupedSlots(todayRems);
      else if (activeTab === "upcoming") renderFlatTable(upcomingRems);
      else renderHistory(historyEvents);

      const lang = getLang();
      if (todayRems.length === 0) {
        latestSpeechText =
          lang === "hi"
            ? "आज के लिए आपकी कोई दवाई रिमाइंडर निर्धारित नहीं है।"
            : lang === "mr"
              ? "आजसाठी तुमचे कोणतेही औषध स्मरणपत्र निश्चित नाही."
              : "You have no medicine reminders scheduled for today.";
      } else {
        const itemsText = todayRems
          .map((r) => {
            const slotWord = t(String(r.time_of_day || "MORNING").toLowerCase());
            const statusWord = t(String(r.status || "PENDING").toLowerCase());
            const timeStr = formatTime12(r.scheduled_time);
            if (lang === "hi") {
              return `${slotWord}, ${timeStr} बजे। दवाई ${r.medicine_name}, खुराक ${r.dosage}। स्थिति: ${statusWord}।`;
            }
            if (lang === "mr") {
              return `${slotWord}, ${timeStr} वाजता. औषध ${r.medicine_name}, प्रमाण ${r.dosage}. स्थिती: ${statusWord}.`;
            }
            return `${slotWord} at ${timeStr}. ${r.medicine_name} ${r.dosage}. Status is ${statusWord}.`;
          })
          .join(" ");
        latestSpeechText =
          lang === "hi"
            ? `आज की आपकी दवाइयों का समय। ${itemsText}`
            : lang === "mr"
              ? `आजचे तुमचे औषध वेळापत्रक. ${itemsText}`
              : `Today's medicine schedule. ${itemsText}`;
      }
    } catch (err) {
      slotsContainer.innerHTML = `<div class="banner-alert danger"><strong>Unable to load reminders</strong><span>Please check your connection and try again.</span></div>`;
    }
  }

  function renderGroupedSlots(rems) {
    if (rems.length === 0) {
      slotsContainer.innerHTML = `<div class="empty-state"><span class="empty-icon">⏰</span><h3>No reminders scheduled for today</h3><p>Add a medicine schedule or click "Generate Next 7 Days".</p><a href="add-medicine.html" class="btn btn-emerald mt-2">+ Add Medicine</a></div>`;
      return;
    }

    const slots = [
      { key: "MORNING", css: "morning", emoji: "🌅", label: t("morning"), window: "5:00 AM – 11:59 AM" },
      { key: "AFTERNOON", css: "afternoon", emoji: "☀️", label: t("afternoon"), window: "12:00 PM – 5:59 PM" },
      { key: "NIGHT", css: "night", emoji: "🌙", label: t("night"), window: "6:00 PM – 11:59 PM" },
    ];

    slotsContainer.innerHTML = slots
      .map((slot) => {
        const items = rems.filter((r) => (r.time_of_day || "MORNING") === slot.key);
        if (items.length === 0) return "";
        const done = items.filter((r) => r.status === "TAKEN").length;
        return `
          <section class="slot-section ${slot.css}">
            <div class="slot-header ${slot.css}">
              <div class="slot-title"><span class="slot-emoji" aria-hidden="true">${slot.emoji}</span><span>${escapeHtml(slot.label)}</span></div>
              <div class="row"><span class="text-muted" style="font-size:0.88rem;">${slot.window}</span><span class="chip ${done === items.length ? "chip-taken" : "chip-pending"}">${done} / ${items.length} ${t("taken")}</span></div>
            </div>
            <div class="slot-body">
              ${items.map((rem) => {
                const chip = rem.status === "TAKEN" ? "chip-taken" : rem.status === "SNOOZED" ? "chip-snoozed" : rem.status === "SKIPPED" ? "chip-skipped" : rem.status === "MISSED" ? "chip-missed" : "chip-pending";
                return `
                  <div class="reminder-card status-${rem.status}">
                    <div class="reminder-info">
                      <div class="reminder-time-box">${escapeHtml(formatTime12(rem.scheduled_time))}</div>
                      <div>
                        <div class="reminder-med-name">${escapeHtml(rem.medicine_name)}</div>
                        <div class="reminder-dosage">${escapeHtml(rem.dosage)} &bull; ${escapeHtml(rem.frequency || "Daily")}</div>
                        <div class="reminder-inst">${escapeHtml(rem.instructions || "")}</div>
                        ${rem.snoozed_until && rem.status === "SNOOZED" ? `<div class="text-amber fw-700 mt-1" style="font-size:0.88rem;">⏰ Snoozed until ${escapeHtml(formatTime12(rem.snoozed_until))}</div>` : ""}
                      </div>
                    </div>
                    <div class="reminder-actions">
                      <span class="chip ${chip}" style="font-size:0.9rem; padding:7px 14px;">${escapeHtml(t(rem.status.toLowerCase()) || rem.status)}</span>
                      <button type="button" class="btn-dose btn-taken ${rem.status === "TAKEN" ? "is-selected-state" : ""}" data-act="TAKEN" data-id="${rem.reminder_id}" ${rem.status === "TAKEN" || rem.status === "SKIPPED" ? "disabled aria-disabled=\"true\"" : ""}>✓ ${t("taken")}</button>
                      <button type="button" class="btn-dose btn-snooze" data-act="SNOOZED" data-id="${rem.reminder_id}" ${rem.status === "TAKEN" || rem.status === "SKIPPED" ? "disabled aria-disabled=\"true\"" : ""}>⏰ ${t("snooze_15")}</button>
                      <button type="button" class="btn-dose btn-skip ${rem.status === "SKIPPED" ? "is-selected-state" : ""}" data-act="SKIPPED" data-id="${rem.reminder_id}" ${rem.status === "TAKEN" || rem.status === "SKIPPED" ? "disabled aria-disabled=\"true\"" : ""}>✕ ${t("skip")}</button>
                    </div>
                  </div>`;
              }).join("")}
            </div>
          </section>`;
      })
      .join("");

    slotsContainer.querySelectorAll("[data-act]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const id = Number(btn.dataset.id);
        const action = btn.dataset.act;
        try {
          await apiRequest(`/reminders/${id}/status`, {
            method: "PUT",
            body: JSON.stringify({ status: action, action_by: user.user_id, snooze_minutes: 15 }),
          });
          showToast(action === "TAKEN" ? "Saved: Taken!" : action === "SNOOZED" ? "Snoozed for 15 minutes." : "Saved: Skipped.");
          render();
        } catch (err) {
          showToast(err.message || "Failed to update reminder.", "error");
        }
      });
    });
  }

  function renderFlatTable(rems) {
    if (rems.length === 0) {
      slotsContainer.innerHTML = `<div class="empty-state"><span class="empty-icon">📅</span><h3>No upcoming reminders generated yet</h3></div>`;
      return;
    }
    slotsContainer.innerHTML = `<div class="table-wrap"><table><thead><tr><th>Date</th><th>Slot</th><th>Time</th><th>Medicine</th><th>Dosage</th><th>Status</th></tr></thead><tbody>${rems.map((r) => `<tr><td><strong>${formatDate(String(r.due_at).slice(0, 10))}</strong></td><td>${escapeHtml(r.time_of_day)}</td><td>${escapeHtml(formatTime12(r.scheduled_time))}</td><td>${escapeHtml(r.medicine_name)}</td><td>${escapeHtml(r.dosage)}</td><td><span class="chip chip-pending">${escapeHtml(r.status)}</span></td></tr>`).join("")}</tbody></table></div>`;
  }

  function renderHistory(events) {
    if (events.length === 0) {
      slotsContainer.innerHTML = `<div class="empty-state"><span class="empty-icon">📋</span><h3>No reminder history recorded yet</h3></div>`;
      return;
    }
    slotsContainer.innerHTML = `<div class="table-wrap"><table><thead><tr><th>Time</th><th>Medicine</th><th>Action</th><th>Notes</th></tr></thead><tbody>${events.map((ev) => `<tr><td>${escapeHtml(ev.action_at || "—")}</td><td><strong>${escapeHtml(ev.medicine_name)}</strong> (${escapeHtml(ev.dosage || "")})</td><td><span class="chip ${ev.action === "TAKEN" ? "chip-taken" : ev.action === "MARKED_MISSED" ? "chip-missed" : "chip-skipped"}">${escapeHtml(ev.action.replace("_", " "))}</span></td><td>${escapeHtml(ev.notes || "—")}</td></tr>`).join("")}</tbody></table></div>`;
  }

  generateAllBtn?.addEventListener("click", async () => {
    const start = getTodayISO();
    const endDt = new Date(`${start}T00:00:00`);
    endDt.setDate(endDt.getDate() + 6);
    const end = `${endDt.getFullYear()}-${String(endDt.getMonth() + 1).padStart(2, "0")}-${String(endDt.getDate()).padStart(2, "0")}`;
    try {
      const medRes = await apiRequest(`/medicines?patient_id=${patientId}`);
      let totalCreated = 0;
      for (const m of (medRes.medicines || []).filter((x) => x.status === "ACTIVE")) {
        for (const sch of (m.schedules || []).filter((s) => s.is_enabled)) {
          const sStart = start >= sch.start_date ? start : sch.start_date;
          const sEnd = sch.end_date && end > sch.end_date ? sch.end_date : end;
          if (sStart <= sEnd) {
            const res = await apiRequest(`/schedules/${sch.schedule_id}/generate-reminders?start_date=${sStart}&end_date=${sEnd}`, { method: "POST" });
            totalCreated += Number(res.reminders_created || 0);
          }
        }
      }
      showToast(`Generated ${totalCreated} new reminder(s)!`);
      render();
    } catch (err) {
      showToast(err.message || "Could not generate reminders.", "error");
    }
  });

  document.querySelectorAll("[data-rem-tab]").forEach((btn) => {
    btn.addEventListener("click", () => {
      activeTab = btn.dataset.remTab;
      document.querySelectorAll("[data-rem-tab]").forEach((b) => b.classList.toggle("is-active", b === btn));
      render();
    });
  });

  // Browser notification permission & test alarm controls
  const enableNotifBtn = document.getElementById("enable-notif-btn");
  const testAlarmBtn = document.getElementById("test-alarm-btn");
  const notifStatusText = document.getElementById("notif-status-text");

  function syncNotifUI() {
    if (!enableNotifBtn || !notifStatusText) return;
    if (!("Notification" in window)) {
      enableNotifBtn.style.display = "none";
      notifStatusText.textContent = "Desktop notifications unavailable — in-page alarm & voice chime still run while DoseMate is open.";
      return;
    }
    if (Notification.permission === "granted") {
      enableNotifBtn.textContent = "✓ Alerts Enabled";
      enableNotifBtn.classList.remove("btn-emerald");
      notifStatusText.textContent = "Alerts are ON! DoseMate checks every 15 seconds for due medicines and snoozes.";
    } else if (Notification.permission === "denied") {
      enableNotifBtn.textContent = "Blocked (Use In-Page Alarm)";
      notifStatusText.textContent = "Desktop notifications are blocked in browser settings — in-page alarm modal & chime still work.";
    } else {
      enableNotifBtn.textContent = "🔔 Enable Alerts";
      enableNotifBtn.classList.add("btn-emerald");
    }
  }

  enableNotifBtn?.addEventListener("click", () => requestBrowserNotificationPermission());
  testAlarmBtn?.addEventListener("click", () => {
    showDueAlarmModal(
      {
        is_test: true,
        medicine_name: "Test Reminder",
        dosage: "DoseMate Alert Check",
        scheduled_time: new Date().toTimeString().slice(0, 8),
        instructions: "If you hear the chime and see this popup, live reminders are working!",
      },
      user
    );
  });

  window.addEventListener("dosemate:notifchange", syncNotifUI);
  window.addEventListener("dosemate:reminderupdated", () => render(false));
  window.addEventListener("dosemate:langchange", render);
  syncNotifUI();
  render();
});
