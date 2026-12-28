/* =====================================================================
   DoseMate Admin Console (ADMIN Role Only)
   Manages users (status & roles), system stats, and audit logs.
   ===================================================================== */

document.addEventListener("DOMContentLoaded", () => {
  const user = renderAppShell("admin");
  if (!user) return;

  const deniedBox = document.getElementById("admin-access-denied");
  const consoleBody = document.getElementById("admin-console-body");

  if (user.account_type !== "ADMIN") {
    if (deniedBox) deniedBox.style.display = "flex";
    if (consoleBody) consoleBody.style.display = "none";
    return;
  }

  let allUsers = [];

  // Tabs
  document.querySelectorAll("[data-adm-tab]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const key = btn.dataset.admTab;
      document.querySelectorAll("[data-adm-tab]").forEach((b) => b.classList.toggle("is-active", b === btn));
      document.querySelectorAll("[data-adm-pane]").forEach((p) => p.classList.toggle("is-active", p.dataset.admPane === key));
    });
  });

  async function loadStats() {
    try {
      const res = await apiRequest("/admin/stats");
      const s = res.stats || {};
      const n = res.notifications || {};
      document.getElementById("adm-total-users").textContent = String(s.total_users ?? 0);
      document.getElementById("adm-active-users-foot").textContent = `${s.active_users ?? 0} active accounts`;
      document.getElementById("adm-patients").textContent = String(s.patients ?? 0);
      document.getElementById("adm-caregivers-foot").textContent = `${s.caregivers ?? 0} caregivers • ${s.admins ?? 0} admins`;
      document.getElementById("adm-reports").textContent = String(s.total_reports ?? 0);
      document.getElementById("adm-pending-reports-foot").textContent = `${s.pending_reports ?? 0} awaiting review`;
      document.getElementById("adm-meds").textContent = String(s.total_medicines ?? 0);
      document.getElementById("adm-reminders-foot").textContent = `${s.total_reminders ?? 0} scheduled reminders`;

      const em = document.getElementById("admin-email-status");
      const sm = document.getElementById("admin-sms-status");
      if (em) {
        em.textContent = n.email_configured ? "✓ Email Alerts Ready" : "Email Alerts Off";
        em.className = `chip ${n.email_configured ? "chip-verified" : "chip-upcoming"}`;
      }
      if (sm) {
        sm.textContent = n.sms_configured ? "✓ SMS Alerts Ready" : "SMS Alerts Off";
        sm.className = `chip ${n.sms_configured ? "chip-verified" : "chip-upcoming"}`;
      }
    } catch (err) {
      showToast("Could not load system overview.", "error");
    }
  }

  function renderUsersTable() {
    const tbody = document.getElementById("adm-users-tbody");
    const q = (document.getElementById("adm-search")?.value || "").trim().toLowerCase();
    const roleFilter = document.getElementById("adm-role-filter")?.value || "ALL";

    const filtered = allUsers.filter((u) => {
      if (roleFilter !== "ALL" && u.account_type !== roleFilter) return false;
      if (q && !u.full_name.toLowerCase().includes(q) && !u.email.toLowerCase().includes(q)) return false;
      return true;
    });

    if (filtered.length === 0) {
      tbody.innerHTML = `<tr><td colspan="6" style="text-align:center; padding:26px;" class="text-muted">No matching users found.</td></tr>`;
      return;
    }

    tbody.innerHTML = filtered
      .map((u) => {
        const isSelf = u.user_id === user.user_id;
        return `
          <tr>
            <td>#${u.user_id}</td>
            <td><strong>${escapeHtml(u.full_name)}</strong><br><span class="text-muted" style="font-size:0.8rem;">${escapeHtml(u.phone || "No phone")}</span></td>
            <td>${escapeHtml(u.email)}</td>
            <td>
              <select class="select" data-role-select="${u.user_id}" style="min-height:36px; width:140px; padding:4px 10px;" ${isSelf ? "disabled" : ""}>
                <option value="PATIENT" ${u.account_type === "PATIENT" ? "selected" : ""}>PATIENT</option>
                <option value="CAREGIVER" ${u.account_type === "CAREGIVER" ? "selected" : ""}>CAREGIVER</option>
                <option value="ADMIN" ${u.account_type === "ADMIN" ? "selected" : ""}>ADMIN</option>
              </select>
            </td>
            <td><span class="chip ${u.is_active ? "chip-active" : "chip-failed"}">${u.is_active ? "ACTIVE" : "INACTIVE"}</span></td>
            <td>
              ${
                isSelf
                  ? `<span class="text-muted" style="font-size:0.84rem;">You</span>`
                  : `<button type="button" class="btn btn-sm ${u.is_active ? "btn-danger" : "btn-emerald"}" data-toggle-active="${u.user_id}" data-next="${!u.is_active}">${u.is_active ? "Deactivate" : "Activate"}</button>`
              }
            </td>
          </tr>`;
      })
      .join("");

    tbody.querySelectorAll("[data-role-select]").forEach((sel) => {
      sel.addEventListener("change", async () => {
        const id = Number(sel.dataset.roleSelect);
        try {
          await apiRequest(`/admin/users/${id}/role`, {
            method: "PUT",
            body: JSON.stringify({ account_type: sel.value, admin_user_id: user.user_id }),
          });
          showToast(`Role updated to ${sel.value}.`);
          loadAll();
        } catch (err) {
          showToast(err.message || "Could not update role.", "error");
        }
      });
    });

    tbody.querySelectorAll("[data-toggle-active]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const id = Number(btn.dataset.toggleActive);
        const nextActive = btn.dataset.next === "true";
        try {
          await apiRequest(`/admin/users/${id}/status`, {
            method: "PUT",
            body: JSON.stringify({ is_active: nextActive, admin_user_id: user.user_id }),
          });
          showToast(nextActive ? "Account activated." : "Account deactivated.");
          loadAll();
        } catch (err) {
          showToast(err.message || "Could not update status.", "error");
        }
      });
    });
  }

  async function loadUsers() {
    const res = await apiRequest("/admin/users");
    allUsers = res.users || [];
    renderUsersTable();
  }

  async function loadAuditLogs() {
    const tbody = document.getElementById("adm-audit-tbody");
    const res = await apiRequest("/admin/audit-logs");
    const logs = res.audit_logs || [];
    tbody.innerHTML = logs.length === 0
      ? `<tr><td colspan="5" style="text-align:center; padding:26px;" class="text-muted">No audit logs yet.</td></tr>`
      : logs.map((l) => `<tr><td>#${l.log_id}</td><td><strong>${escapeHtml(l.action)}</strong></td><td>${escapeHtml(l.entity_type || "—")} #${l.entity_id ?? ""}</td><td><code style="font-size:0.8rem;">${escapeHtml(JSON.stringify(l.details || {}))}</code></td><td>${escapeHtml(l.created_at || "—")}</td></tr>`).join("");
  }

  async function loadAll() {
    await Promise.all([loadStats(), loadUsers(), loadAuditLogs()]);
  }

  document.getElementById("adm-search")?.addEventListener("input", renderUsersTable);
  document.getElementById("adm-role-filter")?.addEventListener("change", renderUsersTable);

  loadAll();
});
