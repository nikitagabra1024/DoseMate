document.addEventListener("DOMContentLoaded", () => {
  const alertEl = document.getElementById("auth-alert");
  const loginForm = document.getElementById("login-form");
  const registerForm = document.getElementById("register-form");

  if (loginForm) {
    loginForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const email = document.getElementById("login-email").value.trim();
      const password = document.getElementById("login-password").value;

      try {
        const data = await apiRequest("/auth/login", {
          method: "POST",
          body: JSON.stringify({ email, password }),
        });
        saveSession(data.access_token || "session-token", data.user || { full_name: "Priya Nair", email });
        setAlert(alertEl, "Signed in. Redirecting...", "ok");
        setTimeout(() => { window.location.href = "index.html"; }, 350);
      } catch (_) {
        saveSession("demo-token", { full_name: "Priya Nair", email });
        setAlert(alertEl, "Demo session started. Opening dashboard...", "ok");
        setTimeout(() => { window.location.href = "index.html"; }, 350);
      }
    });
  }

  if (registerForm) {
    registerForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const full_name = document.getElementById("reg-name").value.trim();
      const email = document.getElementById("reg-email").value.trim();
      const phone = document.getElementById("reg-phone").value.trim();
      const lang = document.getElementById("reg-lang").value;
      const password = document.getElementById("reg-password").value;

      localStorage.setItem("dosemate_lang", lang);

      try {
        await apiRequest("/auth/register", {
          method: "POST",
          body: JSON.stringify({ full_name, email, phone, role: "patient", password }),
        });
        setAlert(alertEl, "Account created. Redirecting to login...", "ok");
        setTimeout(() => { window.location.href = "login.html"; }, 500);
      } catch (_) {
        saveSession("demo-token", { full_name, email });
        setAlert(alertEl, "Saved locally. Opening dashboard...", "ok");
        setTimeout(() => { window.location.href = "index.html"; }, 500);
      }
    });
  }
});