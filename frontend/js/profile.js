/* =====================================================================
   DoseMate Profile, Consents, Caregiver Invite & Admin — 100% Live MySQL
   NO static fallback data.
   ===================================================================== */

document.addEventListener("DOMContentLoaded", () => {
  const user = renderAppShell("profile");
  if (!user) return;

  const tabBtns = document.querySelectorAll("[data-profile-tab]");
  const tabPanes = document.querySelectorAll("[data-tab-pane]");
  function openTab(key) {
    tabBtns.forEach((b) => b.classList.toggle("is-active", b.dataset.profileTab === key));
    tabPanes.forEach((p) => p.classList.toggle("is-active", p.dataset.tabPane === key));
  }
  tabBtns.forEach((btn) => btn.addEventListener("click", () => openTab(btn.dataset.profileTab)));

  // Role-based access: hide Admin tab from Patients & Caregivers
  const adminTabBtn = document.querySelector('[data-profile-tab="admin"]');
  const adminPane = document.querySelector('[data-tab-pane="admin"]');
  if (user.account_type !== "ADMIN") {
    if (adminTabBtn) adminTabBtn.style.display = "none";
    if (adminPane) adminPane.style.display = "none";
  } else {
    if (window.location.hash === "#admin") {
      window.location.replace("admin-dashboard.html");
      return;
    }
  }

  async function loadProfileForm() {
    try {
      const res = await apiRequest(`/users/${user.user_id}/profile`);
      const u = res.user || user;
      const prof = res.profile || {};
      document.getElementById("prof-name").value = u.full_name || "";
      document.getElementById("prof-email").value = u.email || "";
      document.getElementById("prof-phone").value = u.phone || "";
      document.getElementById("prof-role").value = u.account_type || "";
      document.getElementById("prof-dob").value = prof.date_of_birth || "";
      document.getElementById("prof-gender").value = prof.gender || "Male";
      document.getElementById("prof-lang").value = prof.preferred_language || "ENGLISH";
      document.getElementById("prof-address").value = prof.address || "";
      document.getElementById("prof-ec-name").value = prof.emergency_contact_name || "";
      document.getElementById("prof-ec-phone").value = prof.emergency_contact_phone || "";
      document.getElementById("prof-tz").value = prof.timezone || "Asia/Kolkata";
      document.getElementById("api-url-input").value = getApiBase();
    } catch (err) {
      showToast(`Could not load profile: ${err.message}`, "error");
    }
  }

  document.getElementById("profile-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const full_name = document.getElementById("prof-name").value.trim();
    const phone = document.getElementById("prof-phone").value.trim() || null;
    const preferred_language = document.getElementById("prof-lang").value;
    try {
      await apiRequest(`/users/${user.user_id}/profile`, {
        method: "PUT",
        body: JSON.stringify({
          full_name,
          phone,
          date_of_birth: document.getElementById("prof-dob").value || null,
          gender: document.getElementById("prof-gender").value,
          preferred_language,
          address: document.getElementById("prof-address").value.trim() || null,
          emergency_contact_name: document.getElementById("prof-ec-name").value.trim() || null,
          emergency_contact_phone: document.getElementById("prof-ec-phone").value.trim() || null,
          timezone: document.getElementById("prof-tz").value.trim() || "Asia/Kolkata",
        }),
      });
      saveSession("authenticated", { ...user, full_name, phone, preferred_language });
      setLang(preferred_language);
      showToast("Profile updated!");
    } catch (err) {
      showToast(err.message || "Failed to save profile.", "error");
    }
  });

  document.getElementById("save-api-url-btn")?.addEventListener("click", () => {
    const val = document.getElementById("api-url-input").value.trim().replace(/\/$/, "");
    localStorage.setItem("dosemate_api_url", val || DEFAULT_API_BASE);
    checkApiHealth();
    showToast(`API URL updated to ${getApiBase()}`);
  });

  async function renderConsents() {
    const container = document.getElementById("consents-list");
    if (!container) return;
    try {
      const res = await apiRequest(`/consents?user_id=${user.user_id}`);
      const records = res.consents || [];
      const labels = {
        CAREGIVER_ACCESS: "Allow approved family caregiver to view reports & reminders",
        CAREGIVER_NOTIFICATIONS: "Notify caregiver if a scheduled dose is missed",
        REMINDER_CHANNEL: "Enable browser / web push medicine reminders",
        PHONE_USAGE: "Allow SMS reminders to registered phone number",
      };
      container.innerHTML = records.length === 0
        ? `<p class="text-muted">No consent records found for your account.</p>`
        : records.map((c) => `
          <div class="consent-row">
            <div>
              <strong>${escapeHtml(labels[c.consent_type] || c.consent_type)}</strong>
              <div class="text-muted" style="font-size:0.84rem;">Type: ${escapeHtml(c.consent_type)} ${c.channel ? `&bull; Channel: ${escapeHtml(c.channel)}` : ""} &bull; Status: <strong>${escapeHtml(c.status)}</strong></div>
            </div>
            <label class="toggle-switch"><input type="checkbox" ${c.status === "GRANTED" ? "checked" : ""} data-consent-id="${c.consent_id}"><span class="toggle-slider"></span></label>
          </div>`).join("");

      container.querySelectorAll("[data-consent-id]").forEach((cb) => {
        cb.addEventListener("change", async () => {
          const status = cb.checked ? "GRANTED" : "WITHDRAWN";
          try {
            await apiRequest(`/consents/${Number(cb.dataset.consentId)}`, { method: "PUT", body: JSON.stringify({ status }) });
            showToast(`Consent updated to ${status}.`);
            renderConsents();
          } catch (err) {
            showToast(err.message || "Update failed.", "error");
          }
        });
      });
    } catch (err) {
      container.innerHTML = `<div class="banner-alert danger"><span>${escapeHtml(err.message)}</span></div>`;
    }
  }

  async function renderConnections() {
    const tbody = document.getElementById("connections-tbody");
    if (!tbody) return;
    try {
      const res = await apiRequest(`/caregiver/connections?user_id=${user.user_id}`);
      const conns = res.connections || [];
      tbody.innerHTML = conns.length === 0
        ? `<tr><td colspan="4" class="text-muted" style="text-align:center; padding:22px;">No caregiver connections yet. Invite a registered caregiver below.</td></tr>`
        : conns.map((c) => `<tr><td>${escapeHtml(c.patient_name)}</td><td><strong>${escapeHtml(c.caregiver_name)}</strong></td><td><span class="chip ${c.status === "APPROVED" ? "chip-granted" : c.status === "PENDING" ? "chip-pending" : "chip-revoked"}">${escapeHtml(c.status)}</span></td><td><div class="row" style="gap:6px;">${c.status !== "APPROVED" ? `<button type="button" class="btn btn-emerald btn-sm" data-conn-act="APPROVED" data-id="${c.connection_id}">Approve</button>` : ""}${c.status !== "REVOKED" ? `<button type="button" class="btn btn-danger btn-sm" data-conn-act="REVOKED" data-id="${c.connection_id}">Revoke</button>` : ""}</div></td></tr>`).join("");

      tbody.querySelectorAll("[data-conn-act]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const status = btn.dataset.connAct;
          try {
            await apiRequest(`/caregiver/connections/${Number(btn.dataset.id)}`, { method: "PUT", body: JSON.stringify({ status }) });
            showToast(`Caregiver connection ${status}.`);
            renderConnections();
          } catch (err) {
            showToast(err.message || "Update failed.", "error");
          }
        });
      });
    } catch (err) {
      tbody.innerHTML = `<tr><td colspan="4" class="text-red" style="text-align:center; padding:20px;">${escapeHtml(err.message)}</td></tr>`;
    }
  }

  document.getElementById("invite-caregiver-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const emailInput = document.getElementById("invite-caregiver-email");
    const caregiver_email = emailInput.value.trim();
    try {
      await apiRequest("/caregiver/connections", {
        method: "POST",
        body: JSON.stringify({ patient_id: user.user_id, caregiver_email, invited_by: user.user_id }),
      });
      emailInput.value = "";
      showToast("Caregiver invited successfully!");
      renderConnections();
    } catch (err) {
      showToast(err.message || "Invite failed.", "error");
    }
  });

  async function renderAdmin() {
    const uBody = document.getElementById("admin-users-tbody");
    const aBody = document.getElementById("admin-audit-tbody");
    try {
      const [uRes, aRes] = await Promise.all([apiRequest("/admin/users"), apiRequest("/admin/audit-logs")]);
      const users = uRes.users || [];
      const logs = aRes.audit_logs || [];
      if (uBody) {
        uBody.innerHTML = users.map((u) => `<tr><td>#${u.user_id}</td><td><strong>${escapeHtml(u.full_name)}</strong></td><td>${escapeHtml(u.email)}</td><td><span class="chip chip-blue">${escapeHtml(u.account_type)}</span></td><td><span class="chip ${u.is_active ? "chip-active" : "chip-failed"}">${u.is_active ? "ACTIVE" : "INACTIVE"}</span></td></tr>`).join("");
      }
      if (aBody) {
        aBody.innerHTML = logs.length === 0
          ? `<tr><td colspan="5" class="text-muted" style="text-align:center; padding:20px;">No audit logs yet.</td></tr>`
          : logs.map((l) => `<tr><td>#${l.log_id}</td><td><strong>${escapeHtml(l.action)}</strong></td><td>${escapeHtml(l.entity_type || "—")} #${l.entity_id ?? ""}</td><td><code style="font-size:0.82rem;">${escapeHtml(JSON.stringify(l.details || {}))}</code></td><td>${escapeHtml(l.created_at || "—")}</td></tr>`).join("");
      }
    } catch (err) {
      if (uBody) uBody.innerHTML = `<tr><td colspan="5" class="text-red" style="text-align:center; padding:20px;">${escapeHtml(err.message)}</td></tr>`;
    }
  }

  document.getElementById("export-data-btn")?.addEventListener("click", async () => {
    try {
      const [profile, reports, meds, rems, trends] = await Promise.all([
        apiRequest(`/users/${user.user_id}/profile`),
        apiRequest(`/reports?patient_id=${user.user_id}`),
        apiRequest(`/medicines?patient_id=${user.user_id}`),
        apiRequest(`/reminders?patient_id=${user.user_id}`),
        apiRequest(`/trends/metrics?patient_id=${user.user_id}`),
      ]);
      const blob = new Blob([JSON.stringify({ profile, reports, meds, rems, trends }, null, 2)], { type: "application/json" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = `dosemate-user-${user.user_id}-${getTodayISO()}.json`;
      a.click();
      showToast("Your health data has been downloaded (.json).");
    } catch (err) {
      showToast(err.message || "Export failed.", "error");
    }
  });

  // Hide static reset demo button if present
  const resetBtn = document.getElementById("reset-demo-btn");
  if (resetBtn) resetBtn.style.display = "none";

  loadProfileForm();
  renderConsents();
  renderConnections();
  if (user.account_type === "ADMIN") renderAdmin();
});
