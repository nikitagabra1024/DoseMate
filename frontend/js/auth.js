/* =====================================================================
   DoseMate Live Database Authentication Handler
   Strictly authenticates against FastAPI + MySQL (ZERO static fallback)
     POST /auth/register
     POST /auth/login
   ===================================================================== */

document.addEventListener("DOMContentLoaded", () => {
  const alertEl = document.getElementById("auth-alert");
  const loginForm = document.getElementById("login-form");
  const registerForm = document.getElementById("register-form");

  checkApiHealth();

  // If already logged in, skip login/register page
  const existing = getUser();
  if (existing && existing.user_id) {
    window.location.replace(
      existing.account_type === "CAREGIVER"
        ? "pages/caregiver-dashboard.html"
        : existing.account_type === "ADMIN"
          ? "pages/profile.html#admin"
          : "pages/dashboard.html"
    );
    return;
  }

  // Role card selector highlight on register page
  document.querySelectorAll(".role-card").forEach((card) => {
    const radio = card.querySelector('input[type="radio"]');
    if (!radio) return;
    card.addEventListener("click", () => {
      document.querySelectorAll(".role-card").forEach((c) => c.classList.remove("is-selected"));
      card.classList.add("is-selected");
      radio.checked = true;
    });
  });

  if (loginForm) {
    loginForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const submitBtn = loginForm.querySelector('button[type="submit"]');
      const email = document.getElementById("login-email").value.trim();
      const password = document.getElementById("login-password").value;

      if (submitBtn) submitBtn.disabled = true;
      setAlert(alertEl, "Signing in to DoseMate...", "info");

      try {
        const data = await apiRequest("/auth/login", {
          method: "POST",
          body: JSON.stringify({ email, password }),
        });

        const user = data.user;
        if (!user || !user.user_id) {
          throw new Error("Invalid response from server.");
        }
        saveSession("authenticated", user);
        if (user.preferred_language) {
          setLang(user.preferred_language);
        }
        setAlert(alertEl, data.message || "Login successful! Loading your dashboard...", "success");

        setTimeout(() => {
          if (user.account_type === "CAREGIVER") {
            window.location.href = "pages/caregiver-dashboard.html";
          } else if (user.account_type === "ADMIN") {
            window.location.href = "pages/profile.html#admin";
          } else {
            window.location.href = "pages/dashboard.html";
          }
        }, 350);
      } catch (err) {
        if (err.name === "TypeError" || err.name === "AbortError") {
          setAlert(
            alertEl,
            `Cannot reach backend server (${getApiBase()}). Please start FastAPI with Uvicorn and try again.`,
            "error"
          );
        } else {
          setAlert(alertEl, err.message || "Invalid email or password.", "error");
        }
      } finally {
        if (submitBtn) submitBtn.disabled = false;
      }
    });
  }

  if (registerForm) {
    registerForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const submitBtn = registerForm.querySelector('button[type="submit"]');
      const full_name = document.getElementById("reg-name").value.trim();
      const email = document.getElementById("reg-email").value.trim();
      const phone = document.getElementById("reg-phone").value.trim() || null;
      const preferred_language = document.getElementById("reg-lang")?.value || "ENGLISH";
      const password = document.getElementById("reg-password").value;
      const roleRadio = document.querySelector('input[name="account_type"]:checked');
      const account_type = roleRadio ? roleRadio.value : "PATIENT";

      if (password.length < 8) {
        setAlert(alertEl, "Password must be at least 8 characters long.", "error");
        return;
      }

      if (submitBtn) submitBtn.disabled = true;
      setAlert(alertEl, "Creating your account in MySQL database...", "info");

      try {
        const data = await apiRequest("/auth/register", {
          method: "POST",
          body: JSON.stringify({
            full_name,
            email,
            phone,
            password,
            account_type,
            preferred_language,
          }),
        });

        const newUser = data.user;
        if (newUser && newUser.user_id) {
          saveSession("authenticated", newUser);
          setLang(preferred_language);
          setAlert(alertEl, "Account created! Opening your workspace...", "success");
          setTimeout(() => {
            window.location.href =
              newUser.account_type === "CAREGIVER"
                ? "pages/caregiver-dashboard.html"
                : "pages/dashboard.html";
          }, 500);
        } else {
          setAlert(alertEl, data.message || "Account created! Redirecting to login...", "success");
          setTimeout(() => { window.location.href = "login.html"; }, 600);
        }
      } catch (err) {
        if (err.name === "TypeError" || err.name === "AbortError") {
          setAlert(
            alertEl,
            `Cannot reach backend server (${getApiBase()}). Please start FastAPI with Uvicorn and try again.`,
            "error"
          );
        } else {
          setAlert(alertEl, err.message || "Registration failed. Please check your details.", "error");
        }
      } finally {
        if (submitBtn) submitBtn.disabled = false;
      }
    });
  }
});
