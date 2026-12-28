document.addEventListener("DOMContentLoaded", () => {
  const user = getUser();
  const greeting = document.getElementById("greeting");
  if (user?.full_name && greeting) {
    const first = user.full_name.trim().split(" ")[0];
    greeting.textContent = `Good Morning, ${first}!`;
  }

  let completed = 1;
  const total = 3;
  const chipB = document.getElementById("dose-b-chip");
  const kpiCompleted = document.getElementById("kpi-completed");
  const kpiPending = document.getElementById("kpi-pending");
  const summary = document.getElementById("schedule-summary");

  const syncCounts = () => {
    const remaining = Math.max(total - completed, 0);
    if (kpiCompleted) kpiCompleted.textContent = `${completed} / ${total}`;
    if (kpiPending) kpiPending.textContent = String(remaining).padStart(2, "0");
    if (summary) summary.textContent = `${completed} of ${total} doses completed`;
  };

  document.querySelectorAll('[data-dose="b"] [data-action]').forEach((btn) => {
    btn.addEventListener("click", () => {
      const action = btn.dataset.action;
      if (!chipB) return;

      if (action === "taken") {
        chipB.textContent = "Taken";
        chipB.className = "chip chip-taken";
        completed = 2;
      } else if (action === "snooze") {
        chipB.textContent = "Snoozed 15m";
        chipB.className = "chip chip-pending";
        completed = 1;
      } else if (action === "skip") {
        chipB.textContent = "Skipped";
        chipB.className = "chip chip-upcoming";
        completed = 1;
      }
      syncCounts();
    });
  });
});