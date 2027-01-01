/* =====================================================================
   DoseMate Plain-Language Explanation — 100% Live MySQL + Gemini API
   NO static fallback report data.
   ===================================================================== */

document.addEventListener("DOMContentLoaded", () => {
  const user = renderAppShell("reports");
  if (!user) return;

  const patientId = getActivePatientId() || user.user_id;
  const params = new URLSearchParams(window.location.search);
  let reportId = Number(params.get("report_id")) || Number(sessionStorage.getItem("dosemate_last_report_id")) || null;
  let activeExplainLang = getLang();

  const reportSelect = document.getElementById("explain-report-select");
  const summaryTitle = document.getElementById("summary-heading");
  const summaryText = document.getElementById("summary-body");
  const safetyNoteEl = document.getElementById("summary-safety-note");
  const findingsList = document.getElementById("findings-list");
  const questionsList = document.getElementById("doctor-questions-list");
  const urgentBanner = document.getElementById("urgent-alert-banner");
  const speakBtn = document.getElementById("speak-explanation-btn");
  const speakInlineBtn = document.getElementById("speak-summary-inline-btn");
  const refreshBtn = document.getElementById("refresh-summary-btn");
  const printBtn = document.getElementById("print-questions-btn");
  const copyBtn = document.getElementById("copy-questions-btn");

  const LABELS = {
    en: {
      eyebrow: "AI Plain-Language Overview",
      heading: "Simple Summary of Your Report",
      refreshLabel: "Refresh Summary",
      refreshing: "Updating summary...",
      detailsHeading: "Key Points From Your Report",
      glanceHeading: "At a Glance",
      glanceLow: "Lower Than Range (Low)",
      glanceHigh: "Higher Than Range (High)",
      glanceOk: "Within Normal Range",
      noneListed: "None",
      testsHeading: "Individual Test Explanations",
      refLabel: "Reference",
      notListed: "Not listed",
      safetyLabel: "⚠️ Important Safety Note:",
      urgentTitle: "Values Outside Listed Reference Range",
      urgentBody:
        "One or more results appear above or below the listed reference range. Please consult your doctor for medical interpretation — do not change any medicine dose yourself.",
      qTitle: "Questions to Ask Your Doctor",
      qSub: "Auto-generated checklist for your next visit",
      normal: "Within reference range",
      above: "Above reference range — consult your doctor",
      below: "Below reference range — consult your doctor",
      unclear: "Needs verification",
      buildQuestions: (flagged) => [
        ...flagged.map((n) => `My ${n} value was outside the listed reference range — what does this mean for me?`),
        "Should I repeat any of these tests, and when?",
        "Are my current medicines still right for me based on these recorded values?",
        "What simple lifestyle habits should I focus on?",
      ],
      statusMap: { PENDING: "Pending", CONFIRMED: "Confirmed", NEEDS_REVIEW: "Needs Review" },
    },
    hi: {
      eyebrow: "एआई सरल रिपोर्ट सारांश",
      heading: "आपकी रिपोर्ट का सरल सारांश",
      refreshLabel: "सारांश अपडेट करें",
      refreshing: "सारांश तैयार हो रहा है...",
      detailsHeading: "रिपोर्ट की मुख्य बातें",
      glanceHeading: "एक नज़र में",
      glanceLow: "सामान्य से कम",
      glanceHigh: "सामान्य से अधिक",
      glanceOk: "सामान्य सीमा के भीतर",
      noneListed: "कोई नहीं",
      testsHeading: "प्रत्येक जाँच का सरल विवरण",
      refLabel: "संदर्भ सीमा",
      notListed: "दर्ज नहीं",
      safetyLabel: "⚠️ महत्वपूर्ण सुरक्षा सूचना:",
      urgentTitle: "सामान्य सीमा से बाहर के मान पाए गए",
      urgentBody:
        "एक या अधिक रिपोर्ट मान दी गई संदर्भ सीमा से बाहर हैं। सही जानकारी के लिए कृपया अपने डॉक्टर से परामर्श लें — किसी भी दवाई की खुराक खुद न बदलें।",
      qTitle: "डॉक्टर से पूछने योग्य प्रश्न",
      qSub: "आपकी अगली डॉक्टर मुलाकात के लिए तैयार सूची",
      normal: "संदर्भ सीमा के भीतर",
      above: "संदर्भ सीमा से अधिक — डॉक्टर से चर्चा करें",
      below: "संदर्भ सीमा से कम — डॉक्टर से चर्चा करें",
      unclear: "सत्यापन आवश्यक",
      buildQuestions: (flagged) => [
        ...flagged.map((n) => `मेरा ${n} मान सामान्य संदर्भ सीमा से बाहर है — मेरे स्वास्थ्य के लिए इसका क्या अर्थ है?`),
        "क्या मुझे इनमें से कोई जाँच दोबारा करानी चाहिए और कब?",
        "इन दर्ज मानों के आधार पर क्या मेरी वर्तमान दवाइयाँ मेरे लिए सही हैं?",
        "मुझे किन सरल दिनचर्या और खान-पान की आदतों पर ध्यान देना चाहिए?",
      ],
      statusMap: { PENDING: "बाकी", CONFIRMED: "सत्यापित", NEEDS_REVIEW: "समीक्षा बाकी" },
    },
    mr: {
      eyebrow: "एआय सोपा अहवाल सारांश",
      heading: "तुमच्या अहवालाचा सोपा सारांश",
      refreshLabel: "सारांश अद्ययावत करा",
      refreshing: "सारांश तयार होत आहे...",
      detailsHeading: "अहवालातील मुख्य मुद्दे",
      glanceHeading: "एका दृष्टीक्षेपात",
      glanceLow: "मर्यादेपेक्षा कमी",
      glanceHigh: "मर्यादेपेक्षा जास्त",
      glanceOk: "सामान्य मर्यादेत",
      noneListed: "काही नाही",
      testsHeading: "प्रत्येक चाचणीचे सोपे स्पष्टीकरण",
      refLabel: "संदर्भ मर्यादा",
      notListed: "नोंदवलेले नाही",
      safetyLabel: "⚠️ महत्त्वाची सुरक्षा सूचना:",
      urgentTitle: "मर्यादेबाहेरील मूल्ये आढळली",
      urgentBody:
        "एक किंवा अधिक अहवाल मूल्ये दिलेल्या संदर्भ मर्यादेबाहेर आहेत. कृपया डॉक्टरांचा सल्ला घ्या — कोणतीही औषधाची मात्रा स्वतःहून बदलू नका.",
      qTitle: "डॉक्टरांना विचारण्याचे प्रश्न",
      qSub: "तुमच्या पुढील डॉक्टर भेटीसाठी तयार यादी",
      normal: "संदर्भ मर्यादेच्या आत",
      above: "संदर्भ मर्यादेपेक्षा जास्त — डॉक्टरांशी बोला",
      below: "संदर्भ मर्यादेपेक्षा कमी — डॉक्टरांशी बोला",
      unclear: "पडताळणी आवश्यक",
      buildQuestions: (flagged) => [
        ...flagged.map((n) => `माझे ${n} मूल्य दिलेल्या संदर्भ मर्यादेबाहेर आहे — माझ्या आरोग्यासाठी याचा अर्थ काय?`),
        "यापैकी कोणती तपासणी मला पुन्हा करावी लागेल का आणि कधी?",
        "या नोंदींनुसार माझी सध्याची औषधे योग्य आहेत का?",
        "मी कोणत्या सोप्या आहार व दैनंदिन सवयींवर लक्ष द्यावे?",
      ],
      statusMap: { PENDING: "बाकी", CONFIRMED: "पडताळलेले", NEEDS_REVIEW: "तपासणी बाकी" },
    },
  };

  function classifyResult(r) {
    const val = Number(r.numeric_value ?? r.test_value);
    if (!r.test_value || Number.isNaN(val)) return "unclear";
    const m = String(r.reference_range || "").match(/(\d+(?:\.\d+)?)\s*[-–to]+\s*(\d+(?:\.\d+)?)/i);
    if (m) {
      if (val > Number(m[2])) return "above";
      if (val < Number(m[1])) return "below";
    }
    return "normal";
  }

  function parseExplanationLines(rawText) {
    if (!rawText) return [];
    const lines = String(rawText)
      .split(/\r?\n|;\s+/)
      .map((s) => s.replace(/^[•\-\*]\s*/, "").trim())
      .filter((s) => s.length > 0 && s.length < 260);
    return lines.slice(0, 8);
  }

  let currentSpeechText = "";

  async function renderExplanation(forceRefresh = false) {
    if (!reportId) return;
    document.querySelectorAll("[data-explain-lang]").forEach((btn) => {
      btn.classList.toggle("is-active", btn.dataset.explainLang === activeExplainLang);
    });
    const lbl = LABELS[activeExplainLang] || LABELS.en;
    const setTxt = (id, val) => { const el = document.getElementById(id); if (el) el.textContent = val; };
    setTxt("summary-eyebrow", lbl.eyebrow);
    summaryTitle.textContent = lbl.heading;
    setTxt("refresh-summary-label", forceRefresh ? lbl.refreshing : lbl.refreshLabel);
    setTxt("summary-details-heading", lbl.detailsHeading);
    setTxt("glance-heading", lbl.glanceHeading);
    setTxt("glance-low-label", lbl.glanceLow);
    setTxt("glance-high-label", lbl.glanceHigh);
    setTxt("glance-ok-label", lbl.glanceOk);
    setTxt("individual-tests-heading", lbl.testsHeading);
    setTxt("safety-note-label", lbl.safetyLabel);
    setTxt("urgent-banner-title", lbl.urgentTitle);
    setTxt("urgent-banner-body", lbl.urgentBody);
    setTxt("questions-card-title", lbl.qTitle);
    setTxt("questions-card-sub", lbl.qSub);

    const detailsWrap = document.getElementById("summary-details-wrap");
    const detailsList = document.getElementById("summary-details-list");

    if (refreshBtn) refreshBtn.disabled = true;
    summaryText.textContent =
      activeExplainLang === "hi"
        ? "आपकी रिपोर्ट का सरल सारांश तैयार किया जा रहा है..."
        : activeExplainLang === "mr"
          ? "तुमच्या अहवालाचा सोपा सारांश तयार केला जात आहे..."
          : "Preparing your plain-language summary...";

    try {
      const explainPath = `/reports/${reportId}/explanations?lang=${activeExplainLang.toUpperCase()}`;
      const [expRes, trRes] = await Promise.all([
        apiRequest(explainPath, {
          method: forceRefresh ? "POST" : "GET",
          timeoutMs: 28000,
        }),
        apiRequest(`/reports/${reportId}/test-results`),
      ]);
      const results = trRes.test_results || [];
      const lowItems = results.filter((r) => classifyResult(r) === "below").map((r) => r.test_name);
      const highItems = results.filter((r) => classifyResult(r) === "above").map((r) => r.test_name);
      const okItems = results.filter((r) => classifyResult(r) === "normal").map((r) => r.test_name);
      const flagged = [...lowItems, ...highItems];

      summaryText.textContent = expRes.summary || "No summary available.";
      safetyNoteEl.textContent = expRes.safety_note || "";
      urgentBanner.style.display = flagged.length > 0 ? "flex" : "none";

      setTxt("glance-low-list", lowItems.length ? lowItems.join(", ") : lbl.noneListed);
      setTxt("glance-high-list", highItems.length ? highItems.join(", ") : lbl.noneListed);
      setTxt("glance-ok-list", okItems.length ? okItems.join(", ") : lbl.noneListed);

      const bullets = parseExplanationLines(expRes.explanation);
      if (detailsWrap && detailsList) {
        if (bullets.length > 0) {
          detailsList.innerHTML = bullets.map((b) => `<li>${escapeHtml(b)}</li>`).join("");
          detailsWrap.style.display = "block";
        } else {
          detailsList.innerHTML = "";
          detailsWrap.style.display = "none";
        }
      }

      if (findingsList) {
        findingsList.innerHTML = results.length === 0
          ? `<div class="empty-state"><span class="empty-icon">📋</span><h3>No extracted test results yet</h3><p>Run OCR extraction and verify values for this report first.</p></div>`
          : results.map((r) => {
              const st = classifyResult(r);
              // Purely visual range indicator bar (never invents interpretations)
              let barHtml = "";
              const numVal = Number(r.numeric_value ?? r.test_value);
              const rm = String(r.reference_range || "").match(/(\d+(?:\.\d+)?)\s*[-–to]+\s*(\d+(?:\.\d+)?)/i);
              if (rm && !Number.isNaN(numVal)) {
                const lo = Number(rm[1]), hi = Number(rm[2]);
                const span = Math.max(hi - lo, 0.1);
                const min = lo - span * 0.35, max = hi + span * 0.35;
                const pos = Math.max(4, Math.min(96, ((numVal - min) / (max - min)) * 100));
                const bandL = ((lo - min) / (max - min)) * 100;
                const bandW = ((hi - lo) / (max - min)) * 100;
                const dotColor = st === "normal" ? "#0f765c" : "#d97706";
                barHtml = `
                  <div style="position:relative; height:10px; border-radius:999px; background:#e7efec; margin:12px 0 4px; overflow:visible;">
                    <div style="position:absolute; left:${bandL.toFixed(1)}%; width:${bandW.toFixed(1)}%; top:0; bottom:0; border-radius:999px; background:rgba(15,118,92,0.28);"></div>
                    <div style="position:absolute; left:${pos.toFixed(1)}%; top:50%; transform:translate(-50%,-50%); width:14px; height:14px; border-radius:50%; background:${dotColor}; border:2.5px solid #fff; box-shadow:0 2px 6px rgba(0,0,0,0.22);"></div>
                  </div>`;
              }
              return `<article class="finding-card ${st === "above" || st === "below" ? "is-high" : st === "unclear" ? "is-urgent" : ""}">
                <div class="row-between">
                  <div><strong style="font-size:1.08rem;">${escapeHtml(r.test_name)}</strong><div class="text-muted" style="font-size:0.84rem;">${escapeHtml(lbl.refLabel)}: ${escapeHtml(r.reference_range || lbl.notListed)}</div></div>
                  <div class="finding-value">${escapeHtml(r.test_value || "?")} <span style="font-size:0.88rem;" class="text-muted">${escapeHtml(r.unit || "")}</span></div>
                </div>
                ${barHtml}
                <div class="row-between mt-2">
                  <span class="chip ${st === "normal" ? "chip-taken" : st === "unclear" ? "chip-urgent" : "chip-pending"}">${escapeHtml(lbl[st])}</span>
                  <span class="text-muted" style="font-size:0.78rem; font-weight:700;">${escapeHtml((lbl.statusMap && lbl.statusMap[r.verification_status]) || r.verification_status)}</span>
                </div>
              </article>`;
            }).join("");
      }

      const qs = lbl.buildQuestions(flagged);
      questionsList.innerHTML = qs.map((q, i) => `<li class="question-item"><input type="checkbox" id="doc-q-${i}"><label for="doc-q-${i}" style="cursor:pointer;">${escapeHtml(q)}</label></li>`).join("");

      currentSpeechText = `${lbl.heading}. ${expRes.summary || ""} ${expRes.safety_note || ""}`;
      if (forceRefresh) showToast("Summary refreshed!");
    } catch (err) {
      summaryText.textContent = `Could not fetch explanation: ${err.message}`;
    } finally {
      if (refreshBtn) {
        refreshBtn.disabled = false;
        setTxt("refresh-summary-label", lbl.refreshLabel);
      }
    }
  }

  async function initSelector() {
    try {
      const res = await apiRequest(`/reports?patient_id=${patientId}`);
      const reports = res.reports || [];
      if (reports.length === 0) {
        reportSelect.innerHTML = `<option value="">No reports uploaded yet</option>`;
        summaryText.textContent = "Upload a medical report first to generate a plain-language summary.";
        findingsList.innerHTML = `<div class="empty-state"><span class="empty-icon">📄</span><h3>No reports yet</h3><a href="upload-report.html" class="btn btn-emerald mt-2">+ Upload Report</a></div>`;
        questionsList.innerHTML = "";
        return;
      }
      if (!reportId || !reports.some((r) => r.report_id === reportId)) reportId = reports[0].report_id;
      reportSelect.innerHTML = reports.map((r) => `<option value="${r.report_id}" ${r.report_id === reportId ? "selected" : ""}>#${r.report_id} — ${escapeHtml(r.file_name)}</option>`).join("");
      reportSelect.onchange = () => { reportId = Number(reportSelect.value); renderExplanation(); };
      renderExplanation();
    } catch (err) {
      summaryText.textContent = `Unable to load summary right now. Please try again.`;
    }
  }

  document.querySelectorAll("[data-explain-lang]").forEach((btn) => {
    btn.addEventListener("click", () => { stopSpeech(); activeExplainLang = btn.dataset.explainLang; renderExplanation(); });
  });
  speakBtn?.addEventListener("click", () => speakText(currentSpeechText, activeExplainLang, speakBtn));
  speakInlineBtn?.addEventListener("click", () => speakText(currentSpeechText, activeExplainLang, speakInlineBtn));
  refreshBtn?.addEventListener("click", () => { stopSpeech(); renderExplanation(true); });
  printBtn?.addEventListener("click", () => window.print());
  copyBtn?.addEventListener("click", async () => {
    const items = [...document.querySelectorAll("#doctor-questions-list label")].map((l, i) => `${i + 1}. ${l.textContent}`);
    try { await navigator.clipboard.writeText(items.join("\n")); showToast("Copied doctor questions!"); } catch (_) { showToast("Copy failed.", "warning"); }
  });
  window.addEventListener("dosemate:langchange", (e) => { activeExplainLang = e.detail.lang; renderExplanation(); });

  initSelector();
});
