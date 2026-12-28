/* =====================================================================
   DoseMate Notifications Preferences Page
   Automatic Email & SMS reminders delivered 10 minutes before each dose.
   ===================================================================== */

document.addEventListener("DOMContentLoaded", () => {
  const user = renderAppShell("notifications");
  if (!user) return;

  const emailToggle = document.getElementById("toggle-email-notif");
  const smsToggle = document.getElementById("toggle-sms-notif");
  const emailDisplay = document.getElementById("notif-email-display");
  const smsDisplay = document.getElementById("notif-sms-display");
  const phoneInput = document.getElementById("notif-phone-input");
  const phoneForm = document.getElementById("notif-phone-form");
  const tbody = document.getElementById("notif-schedule-tbody");

  const COPY = {
    en: {
      eyebrow: "Automatic Alerts",
      sub: "Turn on Email or SMS reminders below. DoseMate automatically alerts you 10 minutes before each scheduled medicine time.",
      ruleTitle: "Sent Automatically 10 Minutes Before Each Medicine",
      ruleBody: "No need to click anything each day. Simply keep the switches below ON and we'll notify you on time — even when DoseMate is closed.",
      prefTitle: "Notification Preferences",
      prefSub: "Choose how you would like to receive your medicine reminders.",
      emailLbl: "✉️ Enable Email Notifications",
      smsLbl: "📩 Enable SMS Notifications",
      phoneLbl: "Mobile Number for SMS Alerts",
      saveBtn: "Save Number",
      upTitle: "Upcoming Automatic Alerts (Today)",
      upSub: "Exact times when alerts will be sent for your scheduled medicines.",
      thMed: "Medicine", thDose: "Dosage", thSched: "Scheduled Time", thAlert: "Alert Time (10 min prior)", thStatus: "Status",
      empty: "No medicines scheduled for today yet.",
      alertOn: "Alert ON", alertOff: "Alerts OFF", sent: "Already Sent",
    },
    hi: {
      eyebrow: "स्वचालित अलर्ट",
      sub: "नीचे ईमेल या SMS रिमाइंडर चालू करें। हर दवाई के समय से 10 मिनट पहले DoseMate आपको अपने आप सूचना भेजेगा।",
      ruleTitle: "हर दवाई से 10 मिनट पहले अपने आप सूचना",
      ruleBody: "रोज़ कुछ क्लिक करने की ज़रूरत नहीं। बस नीचे के बटन चालू रखें — ऐप बंद होने पर भी समय पर सूचना मिलेगी।",
      prefTitle: "सूचना प्राथमिकताएँ",
      prefSub: "चुनें कि आप दवाई के रिमाइंडर कैसे प्राप्त करना चाहते हैं।",
      emailLbl: "✉️ ईमेल सूचनाएँ चालू करें",
      smsLbl: "📩 SMS सूचनाएँ चालू करें",
      phoneLbl: "SMS अलर्ट के लिए मोबाइल नंबर",
      saveBtn: "नंबर सहेजें",
      upTitle: "आज के आगामी स्वचालित अलर्ट",
      upSub: "आपकी निर्धारित दवाइयों के लिए सूचना भेजने का सही समय।",
      thMed: "दवाई", thDose: "खुराक", thSched: "निर्धारित समय", thAlert: "अलर्ट समय (10 मिनट पहले)", thStatus: "स्थिति",
      empty: "आज के लिए कोई दवाई निर्धारित नहीं है।",
      alertOn: "अलर्ट चालू", alertOff: "अलर्ट बंद", sent: "भेजा जा चुका है",
    },
    mr: {
      eyebrow: "स्वयंचलित अलर्ट",
      sub: "खाली ईमेल किंवा SMS स्मरणपत्रे सुरू करा. प्रत्येक औषधाच्या वेळेच्या 10 मिनिटे आधी DoseMate तुम्हाला आपोआप कळवेल.",
      ruleTitle: "प्रत्येक औषधाच्या 10 मिनिटे आधी स्वयंचलित सूचना",
      ruleBody: "रोज काहीही दाबण्याची गरज नाही. खालील बटणे सुरू ठेवा — अ‍ॅप बंद असले तरी वेळेवर सूचना मिळेल.",
      prefTitle: "सूचना प्राधान्ये",
      prefSub: "तुम्हाला औषध स्मरणपत्रे कशी हवी आहेत ते निवडा.",
      emailLbl: "✉️ ईमेल सूचना सुरू करा",
      smsLbl: "📩 SMS सूचना सुरू करा",
      phoneLbl: "SMS अलर्टसाठी मोबाईल नंबर",
      saveBtn: "नंबर जतन करा",
      upTitle: "आजचे आगामी स्वयंचलित अलर्ट",
      upSub: "तुमच्या ठरवलेल्या औषधांसाठी सूचना पाठवण्याची अचूक वेळ.",
      thMed: "औषध", thDose: "प्रमाण", thSched: "निश्चित वेळ", thAlert: "अलर्ट वेळ (10 मिनिटे आधी)", thStatus: "स्थिती",
      empty: "आजसाठी कोणतेही औषध ठरवलेले नाही.",
      alertOn: "अलर्ट सुरू", alertOff: "अलर्ट बंद", sent: "पाठवले गेले",
    },
  };

  function applyLocalCopy() {
    const c = COPY[getLang()] || COPY.en;
    document.getElementById("notif-eyebrow").textContent = c.eyebrow;
    document.getElementById("notif-page-sub").textContent = c.sub;
    document.getElementById("notif-rule-title").textContent = c.ruleTitle;
    document.getElementById("notif-rule-body").textContent = c.ruleBody;
    document.getElementById("notif-pref-title").textContent = c.prefTitle;
    document.getElementById("notif-pref-sub").textContent = c.prefSub;
    document.getElementById("lbl-email-toggle").textContent = c.emailLbl;
    document.getElementById("lbl-sms-toggle").textContent = c.smsLbl;
    document.getElementById("lbl-phone-field").textContent = c.phoneLbl;
    document.getElementById("save-notif-phone-btn").textContent = c.saveBtn;
    document.getElementById("upcoming-alerts-title").textContent = c.upTitle;
    document.getElementById("upcoming-alerts-sub").textContent = c.upSub;
    document.getElementById("th-med").textContent = c.thMed;
    document.getElementById("th-dose").textContent = c.thDose;
    document.getElementById("th-sched-time").textContent = c.thSched;
    document.getElementById("th-alert-time").textContent = c.thAlert;
    document.getElementById("th-alert-status").textContent = c.thStatus;
  }

  function subtractTenMinutes(timeStr) {
    if (!timeStr) return "—";
    const [hh, mm] = String(timeStr).split(":").map((n) => parseInt(n, 10));
    if (Number.isNaN(hh) || Number.isNaN(mm)) return "—";
    const total = (hh * 60 + mm - 10 + 1440) % 1440;
    const nh = String(Math.floor(total / 60)).padStart(2, "0");
    const nm = String(total % 60).padStart(2, "0");
    return formatTime12(`${nh}:${nm}:00`);
  }

  async function loadAll() {
    applyLocalCopy();
    const c = COPY[getLang()] || COPY.en;
    const today = getTodayISO();
    const patientId = getActivePatientId() || user.user_id;

    try {
      const [prefRes, profRes, remRes] = await Promise.all([
        apiRequest(`/notifications/preferences?user_id=${user.user_id}`),
        apiRequest(`/users/${user.user_id}/profile`).catch(() => null),
        apiRequest(`/reminders?patient_id=${patientId}&target_date=${today}`).catch(() => ({ reminders: [] })),
      ]);

      emailToggle.checked = Boolean(prefRes.email_enabled);
      smsToggle.checked = Boolean(prefRes.sms_enabled);

      const u = profRes?.user || user;
      emailDisplay.textContent = `Sending to: ${u.email || "—"}`;
      smsDisplay.textContent = u.phone
        ? `Sending to: ${u.phone}`
        : "Add your mobile number below to enable SMS alerts.";
      if (phoneInput && u.phone) phoneInput.value = u.phone;

      const rems = remRes.reminders || [];
      const anyOn = emailToggle.checked || smsToggle.checked;

      if (rems.length === 0) {
        tbody.innerHTML = `<tr><td colspan="5" style="text-align:center; padding:26px;" class="text-muted">${escapeHtml(c.empty)}</td></tr>`;
      } else {
        tbody.innerHTML = rems
          .map((r) => {
            const alertLabel = subtractTenMinutes(r.scheduled_time);
            const chipCls = r.status === "TAKEN" ? "chip-taken" : anyOn ? "chip-verified" : "chip-upcoming";
            const statusText = r.status === "TAKEN" ? t("taken") : anyOn ? c.alertOn : c.alertOff;
            return `
              <tr>
                <td><strong>${escapeHtml(r.medicine_name)}</strong></td>
                <td>${escapeHtml(r.dosage)}</td>
                <td>${escapeHtml(formatTime12(r.scheduled_time))}</td>
                <td><strong class="text-emerald">${escapeHtml(alertLabel)}</strong></td>
                <td><span class="chip ${chipCls}">${escapeHtml(statusText)}</span></td>
              </tr>`;
          })
          .join("");
      }
    } catch (err) {
      showToast("Unable to load notification settings right now.", "error");
    }
  }

  async function saveToggle(channel, enabled) {
    try {
      await apiRequest("/notifications/preferences", {
        method: "POST",
        body: JSON.stringify({ user_id: user.user_id, channel, enabled }),
      });
      showToast(
        enabled
          ? `${channel === "EMAIL" ? "Email" : "SMS"} reminders turned ON (10 min before each dose).`
          : `${channel === "EMAIL" ? "Email" : "SMS"} reminders turned OFF.`
      );
      loadAll();
    } catch (err) {
      showToast(err.message || "Could not update preference.", "error");
    }
  }

  emailToggle?.addEventListener("change", () => saveToggle("EMAIL", emailToggle.checked));
  smsToggle?.addEventListener("change", () => {
    if (smsToggle.checked && !phoneInput.value.trim()) {
      smsToggle.checked = false;
      showToast("Please save your mobile number below before turning on SMS alerts.", "warning");
      phoneInput.focus();
      return;
    }
    saveToggle("SMS", smsToggle.checked);
  });

  phoneForm?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const phone = phoneInput.value.trim();
    if (!phone) return;
    try {
      await apiRequest(`/users/${user.user_id}/profile`, {
        method: "PUT",
        body: JSON.stringify({ phone }),
      });
      saveSession("authenticated", { ...user, phone });
      showToast("Mobile number saved!");
      loadAll();
    } catch (err) {
      showToast(err.message || "Could not save mobile number.", "error");
    }
  });

  window.addEventListener("dosemate:langchange", loadAll);
  loadAll();
});
