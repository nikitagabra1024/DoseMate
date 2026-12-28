/* =====================================================================
   DoseMate Core Configuration, Live API Client, i18n (EN/HI/MR),
   Elderly Accessibility Controls, SpeechSynthesis Voice Read-Aloud,
   and Shared App Shell (100% MySQL Database-Driven — Zero Static Store)
   ===================================================================== */

const DEFAULT_API_BASE = "http://127.0.0.1:8000";

// Clean up any legacy static demo storage key
try { localStorage.removeItem("dosemate_store_v1"); } catch (_) {}

function getApiBase() {
  return (localStorage.getItem("dosemate_api_url") || DEFAULT_API_BASE).replace(/\/$/, "");
}

function getBasePath() {
  return window.location.pathname.replace(/\\/g, "/").includes("/pages/") ? "../" : "";
}

/* =====================================================================
   API Request Wrapper
   ===================================================================== */
let __apiOnline = null;

async function checkApiHealth() {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 1800);
  try {
    const res = await fetch(`${getApiBase()}/`, { signal: controller.signal });
    clearTimeout(timer);
    __apiOnline = res.ok;
  } catch (_) {
    clearTimeout(timer);
    __apiOnline = false;
  }
  updateApiStatusBadges();
  return __apiOnline;
}

function updateApiStatusBadges() {
  document.querySelectorAll("[data-api-status]").forEach((el) => {
    if (__apiOnline === true) {
      el.className = "api-status is-live";
      el.textContent = t("api_live");
      el.title = `Connected`;
    } else if (__apiOnline === false) {
      el.className = "api-status is-demo";
      el.textContent = t("api_demo");
      el.title = `Currently offline. Please check your connection.`;
    } else {
      el.className = "api-status";
      el.textContent = t("api_checking");
    }
  });
}

async function apiRequest(path, options = {}) {
  const url = path.startsWith("http") ? path : `${getApiBase()}${path}`;
  const isFormData = options.body instanceof FormData;
  const headers = {
    ...(isFormData ? {} : { "Content-Type": "application/json" }),
    ...(options.headers || {}),
  };

  const controller = new AbortController();
  const timeoutMs = options.timeoutMs || 15000;
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  try {
    const response = await fetch(url, {
      ...options,
      headers,
      signal: controller.signal,
    });
    clearTimeout(timer);

    let data = null;
    const contentType = response.headers.get("content-type") || "";
    if (contentType.includes("application/json")) {
      data = await response.json();
    } else {
      data = await response.text();
    }

    if (!response.ok) {
      const detail = (data && (data.detail || data.message)) || `Request failed (${response.status})`;
      const err = new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
      err.status = response.status;
      err.data = data;
      throw err;
    }

    __apiOnline = true;
    updateApiStatusBadges();
    return data;
  } catch (err) {
    clearTimeout(timer);
    if (err.name === "TypeError" || err.name === "AbortError") {
      __apiOnline = false;
      updateApiStatusBadges();
    }
    throw err;
  }
}

/* =====================================================================
   Session Management & Strict Auth Guard
   ===================================================================== */
function getUser() {
  try {
    const raw = localStorage.getItem("dosemate_user");
    return raw ? JSON.parse(raw) : null;
  } catch (_) {
    return null;
  }
}

function getEffectiveUser() {
  return getUser();
}

function requireAuth() {
  const user = getUser();
  if (!user || !user.user_id) {
    window.location.replace(`${getBasePath()}login.html`);
    return null;
  }
  return user;
}

function saveSession(token, user) {
  if (token) localStorage.setItem("dosemate_token", token);
  if (user) {
    const normalized = {
      ...user,
      account_type: (user.account_type || user.role || "PATIENT").toUpperCase(),
    };
    localStorage.setItem("dosemate_user", JSON.stringify(normalized));
  }
}

function clearSession() {
  localStorage.removeItem("dosemate_token");
  localStorage.removeItem("dosemate_user");
  localStorage.removeItem("dosemate_active_patient_id");
}

function getActivePatientId() {
  const user = getUser();
  if (!user || !user.user_id) return null;
  const saved = Number(localStorage.getItem("dosemate_active_patient_id"));
  if (user.account_type === "CAREGIVER" || user.account_type === "ADMIN") {
    return saved || null;
  }
  return Number(user.user_id);
}

function setActivePatientId(id) {
  localStorage.setItem("dosemate_active_patient_id", String(id));
}

function getInitials(name) {
  return (name || "U")
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((s) => s[0]?.toUpperCase() || "")
    .join("");
}

/* =====================================================================
   Accessibility: Font Size & High Contrast
   ===================================================================== */
function getFontScale() {
  return localStorage.getItem("dosemate_font_scale") || "large";
}

function setFontScale(scale) {
  const valid = ["normal", "large", "xlarge"].includes(scale) ? scale : "large";
  localStorage.setItem("dosemate_font_scale", valid);
  document.documentElement.setAttribute("data-font-scale", valid);
  document.querySelectorAll("[data-font-btn]").forEach((btn) => {
    btn.classList.toggle("is-active", btn.dataset.fontBtn === valid);
  });
}

function getContrastMode() {
  return localStorage.getItem("dosemate_contrast") || "normal";
}

function toggleContrastMode() {
  const next = getContrastMode() === "high" ? "normal" : "high";
  localStorage.setItem("dosemate_contrast", next);
  document.documentElement.setAttribute("data-contrast", next);
  document.querySelectorAll("[data-contrast-toggle]").forEach((btn) => {
    btn.classList.toggle("is-active", next === "high");
    btn.setAttribute("aria-pressed", String(next === "high"));
  });
}

function initAccessibility() {
  setFontScale(getFontScale());
  document.documentElement.setAttribute("data-contrast", getContrastMode());
}

/* =====================================================================
   Multilingual Dictionary (English / Hindi / Marathi — Clean UTF-8)
   ===================================================================== */
const I18N = {
  en: {
    brand_sub: "Elderly Health Companion",
    nav_dashboard: "Dashboard",
    nav_upload: "Upload",
    nav_reports: "Reports",
    nav_verify: "Verify",
    nav_explain: "Explain",
    nav_medicines: "Medicines",
    nav_reminders: "Reminders",
    nav_notifications: "Notifications",
    nav_trends: "Trends",
    nav_caregiver: "Caregiver",
    nav_admin: "Admin Console",
    nav_profile: "Profile",
    nav_login: "Log in",
    nav_register: "Register",
    nav_logout: "Log out",
    a11y_text: "Text Size:",
    a11y_lang: "Language:",
    a11y_contrast: "High Contrast",
    api_live: "Connected",
    api_demo: "Offline",
    api_checking: "Checking...",
    grp_overview: "Overview",
    grp_records: "Health Records",
    grp_meds: "Medications",
    grp_family: "Family & Account",
    hdr_ai: "AI Assistant",
    hdr_analytics: "Analytics",
    hdr_account: "Account",
    hdr_family: "Family Care",
    hdr_verify_title: "Test Results & Verification",
    hdr_explain_title: "Plain-Language Summary",
    hdr_reminders_title: "Medicine Reminders",
    hdr_notifications_title: "Notifications",
    hdr_medicines_title: "Medicines & Schedules",
    hdr_reports_title: "Medical Reports",
    hdr_upload_title: "Upload Report",
    hdr_trends_title: "Health Trends",
    hdr_caregiver_title: "Caregiver Oversight",
    hdr_profile_title: "Profile & Settings",
    kpi_awaiting: "awaiting review",
    kpi_confirmed_active: "Confirmed & active",
    kpi_pct_done: "completed today",
    kpi_no_doses_today: "No doses scheduled today",
    kpi_no_pending: "No pending doses",
    kpi_next_at: "Next at",
    kpi_taken_today_fmt: "doses taken today",
    qa_verify: "Verify Results",
    qa_verify_sub: "Review extracted data",
    qa_ai: "AI Summary",
    qa_ai_sub: "English • हिन्दी • मराठी",
    qa_trends: "Health Trends",
    qa_trends_sub: "Confirmed metrics",
    qa_add_med: "Add Medicine",
    qa_add_med_sub: "Create schedule",
    latest_report_sub: "Human verification required before saving",
    recent_reports_title: "Recent Uploaded Reports",
    recent_reports_sub: "Your recently uploaded medical reports and prescriptions",
    view_all_reports: "View All Reports",
    th_file: "File Name",
    th_type: "Type",
    th_date: "Date",
    th_status: "Status",
    th_actions: "Actions",
    act_verify: "Verify",
    act_explain: "Explain",
    status_needs_review: "Needs Review",
    status_verified: "Verified",
    status_uploaded: "Uploaded",
    status_processing: "Processing",
    status_failed: "Failed",
    status_lab_report: "Lab Report",
    status_prescription: "Prescription",
    status_other: "Other",
    listen_summary: "Listen to AI Summary",
    todays_doses_ring: "Today's Doses",
    of_word: "of",
    read_aloud: "Read Aloud",
    stop_reading: "Stop Reading",
    safety_title: "Synthetic Data & Safety Notice:",
    safety_body:
      "DoseMate explains medical reports in plain language to support understanding. It does NOT diagnose diseases or recommend changing prescribed doses. Always consult a qualified doctor.",
    taken: "Taken",
    snooze_15: "Snooze 15 min",
    skip: "Skip",
    pending: "Pending",
    snoozed: "Snoozed",
    skipped: "Skipped",
    missed: "Missed",
    morning: "Morning",
    afternoon: "Afternoon",
    night: "Night",
    upload_report_cta: "+ Upload New Report",
    greeting_morning: "Good Morning",
    greeting_afternoon: "Good Afternoon",
    greeting_evening: "Good Evening",
    hero_sub: "Here is your medicine schedule and report summary for today.",
    kpi_reports: "Total Reports",
    kpi_medicines: "Active Medicines",
    kpi_completed: "Completed Today",
    kpi_pending: "Pending Doses",
    today_schedule: "Today's Medicine Schedule",
    all_reminders: "Open All Reminders",
    latest_report: "Latest Medical Report",
    review_values: "Review Extracted Values",
    view_explanation: "Read Simple Explanation",
    dash_title: "Your Daily Health Overview",
    reminders_title: "Medicine Reminders",
    reminders_sub: "Tap the large button after taking your medicine. Grouped by Morning, Afternoon, and Night.",
    medicines_title: "My Medicines & Schedules",
    medicines_sub: "Only medicines confirmed by you or your caregiver appear here.",
    add_medicine_btn: "+ Add Medicine",
    upload_title: "Upload Medical Report or Prescription",
    upload_sub: "Upload a synthetic PDF, JPG, JPEG, or PNG file (max 10 MB). We extract text and flag anything unclear.",
    history_title: "Medical Report History",
    history_sub: "View all uploaded reports, processing status, extracted values, and plain-language explanations.",
    verify_title: "Human-in-the-Loop Verification",
    verify_sub: "Please review and confirm every extracted value before anything is saved to trends or reminders.",
    explain_title: "Plain-Language Report Summary",
    explain_sub: "Simple explanations in English, Hindi, or Marathi — never a diagnosis or dose-change advice.",
    trends_title: "Health Trends Over Time",
    trends_sub: "Track your confirmed lab metrics across multiple reports. Only verified values are plotted.",
    caregiver_title: "Caregiver Oversight Dashboard",
    caregiver_sub: "Monitor authorized elderly patients, missed-dose alerts, reports, and medicine reminders.",
    profile_title: "Profile, Language & Consent Controls",
    profile_sub: "Manage personal details, emergency contacts, caregiver access, and admin activity logs.",
    confirm_save: "Confirm & Save",
    low_conf_warning: "Low-Confidence / Unreadable Values Flagged",
    print_questions: "Print Questions",
    copy_questions: "Copy List",
    questions_title: "Questions to Ask Your Doctor",
    login_title: "Login to DoseMate",
    login_sub: "Simple, safe access to your medical reports and daily medicine reminders.",
    register_title: "Create Your DoseMate Account",
    register_sub: "Register as a Patient or Family Caregiver in less than a minute.",
    already_account: "Already have an account?",
    no_account: "Don't have an account?",
  },
  hi: {
    brand_sub: "बुजुर्ग स्वास्थ्य साथी",
    nav_dashboard: "डैशबोर्ड",
    nav_upload: "अपलोड",
    nav_reports: "रिपोर्ट्स",
    nav_verify: "सत्यापन",
    nav_explain: "व्याख्या",
    nav_medicines: "दवाइयाँ",
    nav_reminders: "रिमाइंडर",
    nav_notifications: "सूचनाएँ",
    nav_trends: "ट्रेंड",
    nav_caregiver: "देखभालकर्ता",
    nav_admin: "एडमिन पैनल",
    nav_profile: "प्रोफ़ाइल",
    nav_login: "लॉग इन",
    nav_register: "रजिस्टर",
    nav_logout: "लॉग आउट",
    a11y_text: "फ़ॉन्ट:",
    a11y_lang: "भाषा:",
    a11y_contrast: "उच्च कॉन्ट्रास्ट",
    api_live: "जुड़ा हुआ",
    api_demo: "ऑफ़लाइन",
    api_checking: "जाँच जारी...",
    grp_overview: "सारांश",
    grp_records: "स्वास्थ्य रिकॉर्ड",
    grp_meds: "दवाइयाँ",
    grp_family: "परिवार व खाता",
    hdr_ai: "एआई सहायक",
    hdr_analytics: "विश्लेषण",
    hdr_account: "खाता",
    hdr_family: "परिवार देखभाल",
    hdr_verify_title: "जाँच परिणाम और सत्यापन",
    hdr_explain_title: "सरल भाषा सारांश",
    hdr_reminders_title: "दवाई रिमाइंडर",
    hdr_notifications_title: "सूचनाएँ",
    hdr_medicines_title: "दवाइयाँ और समय",
    hdr_reports_title: "मेडिकल रिपोर्ट्स",
    hdr_upload_title: "रिपोर्ट अपलोड",
    hdr_trends_title: "स्वास्थ्य ट्रेंड",
    hdr_caregiver_title: "देखभालकर्ता निगरानी",
    hdr_profile_title: "प्रोफ़ाइल और सेटिंग्स",
    kpi_awaiting: "समीक्षा बाकी",
    kpi_confirmed_active: "पुष्ट व सक्रिय",
    kpi_pct_done: "आज पूरा हुआ",
    kpi_no_doses_today: "आज कोई खुराक नहीं",
    kpi_no_pending: "कोई बाकी खुराक नहीं",
    kpi_next_at: "अगली खुराक:",
    kpi_taken_today_fmt: "खुराक आज ली गई",
    qa_verify: "परिणाम जाँचें",
    qa_verify_sub: "निकाले गए डेटा की समीक्षा",
    qa_ai: "सरल सारांश",
    qa_ai_sub: "English • हिन्दी • मराठी",
    qa_trends: "स्वास्थ्य ट्रेंड",
    qa_trends_sub: "सत्यापित मान",
    qa_add_med: "दवाई जोड़ें",
    qa_add_med_sub: "समय-सारणी बनाएँ",
    latest_report_sub: "सहेजने से पहले मानवीय पुष्टि ज़रूरी",
    recent_reports_title: "हाल ही में अपलोड की गई रिपोर्ट्स",
    recent_reports_sub: "आपकी मेडिकल रिपोर्ट्स और प्रिस्क्रिप्शन",
    view_all_reports: "सभी रिपोर्ट्स देखें",
    th_file: "फ़ाइल का नाम",
    th_type: "प्रकार",
    th_date: "तारीख़",
    th_status: "स्थिति",
    th_actions: "कार्य",
    act_verify: "जाँचें",
    act_explain: "समझें",
    status_needs_review: "समीक्षा बाकी",
    status_verified: "सत्यापित",
    status_uploaded: "अपलोड हुई",
    status_processing: "प्रक्रिया जारी",
    status_failed: "विफल",
    status_lab_report: "लैब रिपोर्ट",
    status_prescription: "प्रिस्क्रिप्शन",
    status_other: "अन्य",
    listen_summary: "सारांश सुनें",
    todays_doses_ring: "आज की खुराकें",
    of_word: "में से",
    read_aloud: "पढ़कर सुनाएँ",
    stop_reading: "पढ़ना रोकें",
    safety_title: "सिंथेटिक डेटा और सुरक्षा सूचना:",
    safety_body:
      "DoseMate मेडिकल रिपोर्ट को सरल भाषा में समझाता है। यह बीमारी का निदान नहीं करता और न ही दवा की खुराक बदलने की सलाह देता है। हमेशा अपने डॉक्टर से सलाह लें।",
    taken: "ले ली",
    snooze_15: "15 मिनट बाद",
    skip: "छोड़ें",
    pending: "बाकी",
    snoozed: "थोड़ी देर बाद",
    skipped: "छोड़ी गई",
    missed: "छूट गई",
    morning: "सुबह",
    afternoon: "दोपहर",
    night: "रात",
    upload_report_cta: "+ नई रिपोर्ट अपलोड करें",
    greeting_morning: "सुप्रभात",
    greeting_afternoon: "नमस्ते",
    greeting_evening: "शुभ संध्या",
    hero_sub: "आज की आपकी दवाइयों का समय और रिपोर्ट का सारांश यहाँ है।",
    kpi_reports: "कुल रिपोर्ट्स",
    kpi_medicines: "सक्रिय दवाइयाँ",
    kpi_completed: "आज ली गई खुराकें",
    kpi_pending: "बाकी रिमाइंडर",
    today_schedule: "आज की दवाइयों का समय",
    all_reminders: "सभी रिमाइंडर देखें",
    latest_report: "नवीनतम मेडिकल रिपोर्ट",
    review_values: "निकाले गए मान जाँचें",
    view_explanation: "सरल व्याख्या पढ़ें",
    dash_title: "आपका दैनिक स्वास्थ्य सारांश",
    reminders_title: "दवाई रिमाइंडर",
    reminders_sub: "दवाई लेने के बाद बड़ा बटन दबाएँ। सुबह, दोपहर और रात के अनुसार व्यवस्थित।",
    medicines_title: "मेरी दवाइयाँ और समय",
    medicines_sub: "केवल आपके या आपके देखभालकर्ता द्वारा पुष्ट की गई दवाइयाँ यहाँ दिखती हैं।",
    add_medicine_btn: "+ दवाई जोड़ें",
    upload_title: "मेडिकल रिपोर्ट या प्रिस्क्रिप्शन अपलोड करें",
    upload_sub: "PDF, JPG, JPEG या PNG फ़ाइल अपलोड करें (अधिकतम 10 MB)। धुंधले मानों को स्पष्ट रूप से चिह्नित किया जाएगा।",
    history_title: "मेडिकल रिपोर्ट इतिहास",
    history_sub: "सभी अपलोड की गई रिपोर्ट, उनकी स्थिति और सरल व्याख्याएँ देखें।",
    verify_title: "मानवीय समीक्षा और सत्यापन",
    verify_sub: "स्वास्थ्य ट्रेंड या रिमाइंडर में सहेजने से पहले हर मान की जाँच और पुष्टि करें।",
    explain_title: "रिपोर्ट की सरल व्याख्या",
    explain_sub: "अंग्रेजी, हिंदी या मराठी में आसान सारांश — बिना किसी निदान या खुराक सलाह के।",
    trends_title: "समय के साथ स्वास्थ्य ट्रेंड",
    trends_sub: "कई सत्यापित रिपोर्ट्स में अपने लैब मानों को ट्रैक करें। केवल सत्यापित डेटा दिखाया जाता है।",
    caregiver_title: "देखभालकर्ता निगरानी डैशबोर्ड",
    caregiver_sub: "अनुमत बुजुर्ग मरीज़ों, छूटी हुई खुराकों के अलर्ट और दवा समय पर नज़र रखें।",
    profile_title: "प्रोफ़ाइल, भाषा और सहमति नियंत्रण",
    profile_sub: "व्यक्तिगत विवरण, आपातकालीन संपर्क, देखभालकर्ता पहुँच और ऑडिट लॉग प्रबंधित करें।",
    confirm_save: "पुष्टि करें और सहेजें",
    low_conf_warning: "कम-विश्वास / अस्पष्ट मान चिह्नित",
    print_questions: "प्रश्न प्रिंट करें",
    copy_questions: "सूची कॉपी करें",
    questions_title: "डॉक्टर से पूछने योग्य प्रश्न",
    login_title: "DoseMate में लॉग इन करें",
    login_sub: "अपनी मेडिकल रिपोर्ट और दैनिक दवाई रिमाइंडर तक सुरक्षित और सरल पहुँच।",
    register_title: "नया DoseMate खाता बनाएँ",
    register_sub: "मरीज़ या परिवार देखभालकर्ता के रूप में तुरंत जुड़ें।",
    already_account: "क्या पहले से खाता है?",
    no_account: "क्या खाता नहीं है?",
  },
  mr: {
    brand_sub: "ज्येष्ठ आरोग्य साथी",
    nav_dashboard: "डॅशबोर्ड",
    nav_upload: "अपलोड",
    nav_reports: "अहवाल",
    nav_verify: "तपासा",
    nav_explain: "स्पष्टीकरण",
    nav_medicines: "औषधे",
    nav_reminders: "स्मरणपत्रे",
    nav_notifications: "सूचना",
    nav_trends: "ट्रेंड",
    nav_caregiver: "काळजीवाहक",
    nav_admin: "अ‍ॅडमिन पॅनेल",
    nav_profile: "प्रोफाइल",
    nav_login: "लॉग इन",
    nav_register: "नोंदणी",
    nav_logout: "लॉग आउट",
    a11y_text: "अक्षर:",
    a11y_lang: "भाषा:",
    a11y_contrast: "उच्च कॉन्ट्रास्ट",
    api_live: "जोडलेले",
    api_demo: "ऑफलाइन",
    api_checking: "तपासत आहे...",
    grp_overview: "आढावा",
    grp_records: "आरोग्य नोंदी",
    grp_meds: "औषधे",
    grp_family: "कुटुंब व खाते",
    hdr_ai: "एआय सहाय्यक",
    hdr_analytics: "विश्लेषण",
    hdr_account: "खाते",
    hdr_family: "कुटुंब काळजी",
    hdr_verify_title: "चाचणी निकाल व पडताळणी",
    hdr_explain_title: "सोपा सारांश",
    hdr_reminders_title: "औषध स्मरणपत्रे",
    hdr_notifications_title: "सूचना",
    hdr_medicines_title: "औषधे आणि वेळापत्रक",
    hdr_reports_title: "वैद्यकीय अहवाल",
    hdr_upload_title: "अहवाल अपलोड",
    hdr_trends_title: "आरोग्य ट्रेंड",
    hdr_caregiver_title: "काळजीवाहक निरीक्षण",
    hdr_profile_title: "प्रोफाइल आणि सेटिंग्ज",
    kpi_awaiting: "तपासणी बाकी",
    kpi_confirmed_active: "निश्चित व सक्रिय",
    kpi_pct_done: "आज पूर्ण झाले",
    kpi_no_doses_today: "आज कोणताही डोस नाही",
    kpi_no_pending: "कोणतेही बाकी डोस नाहीत",
    kpi_next_at: "पुढील डोस:",
    kpi_taken_today_fmt: "डोस आज घेतले",
    qa_verify: "निकाल तपासा",
    qa_verify_sub: "काढलेल्या डेटाची पडताळणी",
    qa_ai: "सोपा सारांश",
    qa_ai_sub: "English • हिन्दी • मराठी",
    qa_trends: "आरोग्य ट्रेंड",
    qa_trends_sub: "पडताळलेली मूल्ये",
    qa_add_med: "औषध जोडा",
    qa_add_med_sub: "वेळापत्रक तयार करा",
    latest_report_sub: "जतन करण्यापूर्वी मानवी पडताळणी आवश्यक",
    recent_reports_title: "अलीकडे अपलोड केलेले अहवाल",
    recent_reports_sub: "तुमचे वैद्यकीय अहवाल आणि प्रिस्क्रिप्शन",
    view_all_reports: "सर्व अहवाल पहा",
    th_file: "फाइलचे नाव",
    th_type: "प्रकार",
    th_date: "तारीख",
    th_status: "स्थिती",
    th_actions: "कृती",
    act_verify: "तपासा",
    act_explain: "समजून घ्या",
    status_needs_review: "तपासणी बाकी",
    status_verified: "पडताळले",
    status_uploaded: "अपलोड झाले",
    status_processing: "प्रक्रिया सुरू",
    status_failed: "अयशस्वी",
    status_lab_report: "लॅब अहवाल",
    status_prescription: "प्रिस्क्रिप्शन",
    status_other: "इतर",
    listen_summary: "सारांश ऐका",
    todays_doses_ring: "आजचे डोस",
    of_word: "पैकी",
    read_aloud: "वाचून दाखवा",
    stop_reading: "वाचन थांबवा",
    safety_title: "सिंथेटिक डेटा आणि सुरक्षा सूचना:",
    safety_body:
      "DoseMate वैद्यकीय अहवाल सोप्या भाषेत समजावून सांगते. हे आजाराचे निदान करत नाही किंवा औषधाचे प्रमाण बदलण्याचा सल्ला देत नाही. नेहमी डॉक्टरांचा सल्ला घ्या.",
    taken: "घेतले",
    snooze_15: "15 मिनिटे थांबवा",
    skip: "वगळा",
    pending: "बाकी",
    snoozed: "पुढे ढकलले",
    skipped: "वगळले",
    missed: "चुकले",
    morning: "सकाळ",
    afternoon: "दुपार",
    night: "रात्र",
    upload_report_cta: "+ नवीन अहवाल अपलोड करा",
    greeting_morning: "सुप्रभात",
    greeting_afternoon: "नमस्कार",
    greeting_evening: "शुभ संध्या",
    hero_sub: "आजच्या तुमच्या औषधांचे वेळापत्रक आणि अहवालाचा सारांश येथे आहे.",
    kpi_reports: "एकूण अहवाल",
    kpi_medicines: "सक्रिय औषधे",
    kpi_completed: "आज घेतलेले डोस",
    kpi_pending: "बाकी स्मरणपत्रे",
    today_schedule: "आजचे औषध वेळापत्रक",
    all_reminders: "सर्व स्मरणपत्रे पहा",
    latest_report: "नवीनतम वैद्यकीय अहवाल",
    review_values: "काढलेले आकडे तपासा",
    view_explanation: "सोपे स्पष्टीकरण वाचा",
    dash_title: "तुमचा दैनिक आरोग्य आढावा",
    reminders_title: "औषध स्मरणपत्रे",
    reminders_sub: "औषध घेतल्यानंतर मोठे बटण दाबा. सकाळ, दुपार आणि रात्र नुसार गट केलेले.",
    medicines_title: "माझी औषधे आणि वेळापत्रक",
    medicines_sub: "फक्त तुम्ही किंवा काळजीवाहकाने निश्चित केलेली औषधे येथे दिसतात.",
    add_medicine_btn: "+ औषध जोडा",
    upload_title: "वैद्यकीय अहवाल किंवा प्रिस्क्रिप्शन अपलोड करा",
    upload_sub: "PDF, JPG, JPEG किंवा PNG फाइल अपलोड करा (कमाल 10 MB). अस्पष्ट मूल्ये स्पष्टपणे चिन्हांकित केली जातील.",
    history_title: "वैद्यकीय अहवाल इतिहास",
    history_sub: "सर्व अपलोड केलेले अहवाल, स्थिती आणि सोपे स्पष्टीकरण पहा.",
    verify_title: "मानवी पडताळणी स्क्रीन",
    verify_sub: "ट्रेंड किंवा स्मरणपत्रांमध्ये जतन करण्यापूर्वी प्रत्येक मूल्याची खात्री करा.",
    explain_title: "अहवालाचा सोपा सारांश",
    explain_sub: "इंग्रजी, हिंदी किंवा मराठीत सोपी माहिती — निदान किंवा डोस सल्ल्याशिवाय.",
    trends_title: "कालमानानुसार आरोग्य ट्रेंड",
    trends_sub: "अनेक तपासलेल्या अहवालांमधून तुमच्या लॅब मूल्यांचा मागोवा घ्या. फक्त पडताळलेली मूल्ये दाखवली जातात.",
    caregiver_title: "काळजीवाहक निरीक्षण डॅशबोर्ड",
    caregiver_sub: "परवानगी दिलेल्या ज्येष्ठ रुग्णांचे चुकलेले डोस, अहवाल आणि वेळापत्रक पहा.",
    profile_title: "प्रोफाइल, भाषा आणि संमती नियंत्रण",
    profile_sub: "वैयक्तिक माहिती, आपत्कालीन संपर्क, काळजीवाहक प्रवेश आणि ऑडिट नोंदी व्यवस्थापित करा.",
    confirm_save: "निश्चित करून जतन करा",
    low_conf_warning: "कमी-विश्वास / अस्पष्ट मूल्ये आढळली",
    print_questions: "प्रश्न प्रिंट करा",
    copy_questions: "यादी कॉपी करा",
    questions_title: "डॉक्टरांना विचारण्याचे प्रश्न",
    login_title: "DoseMate मध्ये लॉग इन करा",
    login_sub: "तुमचे वैद्यकीय अहवाल आणि रोजच्या औषध स्मरणपत्रांसाठी सोपा प्रवेश.",
    register_title: "नवीन DoseMate खाते तयार करा",
    register_sub: "रुग्ण किंवा कुटुंब काळजीवाहक म्हणून नोंदणी करा.",
    already_account: "आधीच खाते आहे का?",
    no_account: "खाते नाही का?",
  },
};

function getLang() {
  const stored = (localStorage.getItem("dosemate_lang") || "en").toLowerCase();
  if (stored === "hindi" || stored === "hi") return "hi";
  if (stored === "marathi" || stored === "mr") return "mr";
  return "en";
}

function getLangEnum() {
  const code = getLang();
  return code === "hi" ? "HINDI" : code === "mr" ? "MARATHI" : "ENGLISH";
}

function t(key) {
  const lang = getLang();
  return (I18N[lang] && I18N[lang][key]) || I18N.en[key] || key;
}

function setLang(code) {
  const normalized =
    code === "hi" || code === "HINDI"
      ? "hi"
      : code === "mr" || code === "MARATHI"
        ? "mr"
        : "en";
  localStorage.setItem("dosemate_lang", normalized);
  document.documentElement.lang = normalized;
  applyTranslations();
  updateApiStatusBadges();
  document.querySelectorAll("[data-lang-btn]").forEach((btn) => {
    btn.classList.toggle("is-active", btn.dataset.langBtn === normalized);
  });
  window.dispatchEvent(new CustomEvent("dosemate:langchange", { detail: { lang: normalized } }));
}

function applyTranslations() {
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    const key = el.getAttribute("data-i18n");
    if (key) el.textContent = t(key);
  });
  document.querySelectorAll("[data-i18n-placeholder]").forEach((el) => {
    const key = el.getAttribute("data-i18n-placeholder");
    if (key) el.setAttribute("placeholder", t(key));
  });
}

/* =====================================================================
   Browser SpeechSynthesis Voice Read-Aloud (Reliable on Chrome/Edge/FF)
   ===================================================================== */
let __activeSpeakBtn = null;
let __cachedVoices = [];

function loadVoices() {
  if ("speechSynthesis" in window) {
    __cachedVoices = window.speechSynthesis.getVoices() || [];
  }
}

if ("speechSynthesis" in window) {
  loadVoices();
  window.speechSynthesis.onvoiceschanged = loadVoices;
}

function stopSpeech() {
  if ("speechSynthesis" in window) {
    try { window.speechSynthesis.cancel(); } catch (_) {}
  }
  if (__activeSpeakBtn) {
    __activeSpeakBtn.classList.remove("is-speaking");
    const label = __activeSpeakBtn.querySelector("[data-speak-label]");
    if (label) label.textContent = t("read_aloud");
    __activeSpeakBtn = null;
  }
}

function speakText(text, langCode = null, btnEl = null) {
  if (!("speechSynthesis" in window)) {
    showToast("Voice read-aloud is not supported in this browser. Try Chrome or Edge.", "warning");
    return;
  }

  const cleanText = String(text || "").trim();
  if (!cleanText) {
    showToast("Nothing to read aloud yet.", "warning");
    return;
  }

  // Toggle stop if user clicked the same speaking button again
  if (btnEl && __activeSpeakBtn === btnEl && window.speechSynthesis.speaking) {
    stopSpeech();
    return;
  }

  stopSpeech();

  const code = (langCode || getLang()).toLowerCase();
  const localeMap = { en: "en-IN", hi: "hi-IN", mr: "mr-IN" };
  const targetLocale = localeMap[code] || "en-IN";

  // Small delay fixes Chromium cancel()+speak() race condition where speech silently drops
  setTimeout(() => {
    try {
      const voices = (__cachedVoices && __cachedVoices.length) ? __cachedVoices : window.speechSynthesis.getVoices();
      const utter = new SpeechSynthesisUtterance(cleanText);
      utter.lang = targetLocale;
      utter.rate = 0.9; // Slightly slower & clearer for elderly users
      utter.pitch = 1.0;
      utter.volume = 1.0;

      // Pick best matching voice: exact locale -> language prefix -> Devanagari fallback (mr -> hi) -> English
      const exact = voices.find((v) => v.lang.toLowerCase() === targetLocale.toLowerCase());
      const prefix = voices.find((v) => v.lang.toLowerCase().startsWith(code));
      const devanagariFallback =
        code === "mr" ? voices.find((v) => v.lang.toLowerCase().startsWith("hi")) : null;
      const fallbackEn = voices.find((v) => v.lang.toLowerCase().startsWith("en"));

      if (exact) utter.voice = exact;
      else if (prefix) utter.voice = prefix;
      else if (devanagariFallback) {
        utter.voice = devanagariFallback;
        utter.lang = devanagariFallback.lang;
      } else if (fallbackEn && code === "en") utter.voice = fallbackEn;

      if (btnEl) {
        __activeSpeakBtn = btnEl;
        btnEl.classList.add("is-speaking");
        const label = btnEl.querySelector("[data-speak-label]");
        if (label) label.textContent = t("stop_reading");
      }

      utter.onend = () => stopSpeech();
      utter.onerror = (ev) => {
        if (ev.error !== "interrupted" && ev.error !== "canceled") {
          showToast(`Voice playback error: ${ev.error || "unavailable"}.`, "warning");
        }
        stopSpeech();
      };

      window.speechSynthesis.resume();
      window.speechSynthesis.speak(utter);
      const hasNative = Boolean(exact || prefix || (code === "en" && fallbackEn));
      const hasDevanagari = Boolean(devanagariFallback);
      showToast(
        hasNative
          ? code === "hi"
            ? "हिन्दी में पढ़कर सुनाया जा रहा है..."
            : code === "mr"
              ? "मराठीत वाचून दाखवले जात आहे..."
              : "Reading aloud in English..."
          : hasDevanagari
            ? "Using Hindi voice to read Marathi (no separate Marathi voice installed on this PC)."
            : `No ${code === "hi" ? "Hindi" : "Marathi"} voice pack installed in Windows/browser yet.`,
        hasNative ? "info" : "warning"
      );
    } catch (err) {
      stopSpeech();
      showToast(`Could not start voice playback: ${err.message}`, "error");
    }
  }, 80);
}

/* =====================================================================
   Alerts, Toasts & Formatting Helpers
   ===================================================================== */
function setAlert(el, message, type = "info") {
  if (!el) return;
  const cls =
    type === "ok" || type === "success"
      ? "alert-success"
      : type === "error"
        ? "alert-error"
        : "alert-info";
  el.className = `auth-alert ${cls}`;
  el.textContent = message;
  el.style.display = "block";
}

function showToast(message, type = "success") {
  let container = document.getElementById("toast-container");
  if (!container) {
    container = document.createElement("div");
    container.id = "toast-container";
    container.className = "toast-container";
    container.setAttribute("aria-live", "polite");
    document.body.appendChild(container);
  }
  const toast = document.createElement("div");
  toast.className = `toast ${type}`;
  const icon = type === "error" ? "⚠️" : type === "warning" ? "ℹ️" : type === "info" ? "🔊" : "✅";
  toast.textContent = `${icon} ${message}`;
  container.appendChild(toast);
  setTimeout(() => {
    toast.style.opacity = "0";
    toast.style.transition = "opacity 0.25s ease";
    setTimeout(() => toast.remove(), 260);
  }, 3500);
}

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function formatDate(d) {
  if (!d) return "—";
  const dt = new Date(d);
  if (Number.isNaN(dt.getTime())) return String(d);
  return dt.toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" });
}

function formatTime12(timeStr) {
  if (!timeStr) return "—";
  const parts = String(timeStr).split(":");
  let h = parseInt(parts[0], 10);
  const m = (parts[1] || "00").padStart(2, "0");
  if (Number.isNaN(h)) return timeStr;
  const ampm = h >= 12 ? "PM" : "AM";
  h = h % 12 || 12;
  return `${h}:${m} ${ampm}`;
}

function getTodayISO() {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
}

/* =====================================================================
   Shared App Shell v2: Deep-Forest Collapsible Sidebar + Glass Topbar
   Preserves all DOM IDs, API wiring, i18n, voice, and live reminders.
   ===================================================================== */
const NAV_ICONS = {
  dashboard: '<svg viewBox="0 0 24 24"><rect x="3" y="3" width="7" height="7" rx="1.8"/><rect x="14" y="3" width="7" height="7" rx="1.8"/><rect x="14" y="14" width="7" height="7" rx="1.8"/><rect x="3" y="14" width="7" height="7" rx="1.8"/></svg>',
  upload: '<svg viewBox="0 0 24 24"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/></svg>',
  reports: '<svg viewBox="0 0 24 24"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="8" y1="13" x2="16" y2="13"/><line x1="8" y1="17" x2="13" y2="17"/></svg>',
  verify: '<svg viewBox="0 0 24 24"><path d="M9 11l3 3L22 4"/><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/></svg>',
  explain: '<svg viewBox="0 0 24 24"><path d="M12 3l1.9 4.6L18.5 9.5l-4.6 1.9L12 16l-1.9-4.6L5.5 9.5l4.6-1.9L12 3z"/><path d="M19 16l.8 2 .8.8-.8.8-.8 2-.8-2-.8-.8.8-.8.8-2z"/></svg>',
  trends: '<svg viewBox="0 0 24 24"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg>',
  medicines: '<svg viewBox="0 0 24 24"><path d="M10.5 20.5a4.95 4.95 0 0 1-7-7l10-10a4.95 4.95 0 0 1 7 7l-10 10z"/><line x1="8.5" y1="8.5" x2="15.5" y2="15.5"/></svg>',
  reminders: '<svg viewBox="0 0 24 24"><path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/></svg>',
  notifications: '<svg viewBox="0 0 24 24"><path d="M4 4h16c1.1 0 2 .9 2 2v12c0 1.1-.9 2-2 2H4c-1.1 0-2-.9-2-2V6c0-1.1.9-2 2-2z"/><polyline points="22,6 12,13 2,6"/></svg>',
  caregiver: '<svg viewBox="0 0 24 24"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>',
  admin: '<svg viewBox="0 0 24 24"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>',
  profile: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09a1.65 1.65 0 0 0-1-1.51 1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09a1.65 1.65 0 0 0 1.51-1 1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33h.01a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82v.01a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>',
  logout: '<svg viewBox="0 0 24 24"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7"/><line x1="21" y1="12" x2="9" y2="12"/></svg>',
  collapse: '<svg viewBox="0 0 24 24" width="16" height="16" stroke="currentColor" stroke-width="2.2" fill="none"><polyline points="15 18 9 12 15 6"/></svg>',
};

function renderAppShell(activeNav = "") {
  initAccessibility();
  const user = requireAuth();
  if (!user) return null;

  document.body.classList.add("app-body");
  if (localStorage.getItem("dosemate_sidebar_collapsed") === "true") {
    document.documentElement.classList.add("sidebar-collapsed");
  }

  const base = getBasePath();
  const lang = getLang();
  const fontScale = getFontScale();
  const highContrast = getContrastMode() === "high";
  const pageName = window.location.pathname.replace(/\\/g, "/").split("/").pop() || "";

  // Determine exact active sidebar highlight
  const effectiveKey =
    pageName === "verify-report.html"
      ? "verify"
      : pageName === "report-explanation.html"
        ? "explain"
        : activeNav;

  const pageTitles = {
    dashboard: { crumbKey: "grp_overview", titleKey: "nav_dashboard" },
    upload: { crumbKey: "grp_records", titleKey: "hdr_upload_title" },
    reports: { crumbKey: "grp_records", titleKey: "hdr_reports_title" },
    verify: { crumbKey: "grp_records", titleKey: "hdr_verify_title" },
    explain: { crumbKey: "hdr_ai", titleKey: "hdr_explain_title" },
    trends: { crumbKey: "hdr_analytics", titleKey: "hdr_trends_title" },
    medicines: { crumbKey: "grp_meds", titleKey: "hdr_medicines_title" },
    reminders: { crumbKey: "grp_meds", titleKey: "hdr_reminders_title" },
    notifications: { crumbKey: "grp_meds", titleKey: "hdr_notifications_title" },
    caregiver: { crumbKey: "hdr_family", titleKey: "hdr_caregiver_title" },
    admin: { crumbKey: "hdr_account", titleKey: "nav_admin" },
    profile: { crumbKey: "hdr_account", titleKey: "hdr_profile_title" },
  };
  const meta = pageTitles[effectiveKey] || { crumbKey: "grp_overview", titleKey: "nav_dashboard" };

  const isCaregiver = user.account_type === "CAREGIVER";
  const isAdmin = user.account_type === "ADMIN";

  const navGroups = [
    {
      labelKey: "grp_overview",
      items: isAdmin
        ? [
            { key: "admin", href: `${base}pages/admin-dashboard.html`, icon: NAV_ICONS.admin, label: "nav_admin" },
            { key: "dashboard", href: `${base}pages/dashboard.html`, icon: NAV_ICONS.dashboard, label: "nav_dashboard" },
          ]
        : isCaregiver
          ? [
              { key: "caregiver", href: `${base}pages/caregiver-dashboard.html`, icon: NAV_ICONS.caregiver, label: "nav_caregiver" },
              { key: "dashboard", href: `${base}pages/dashboard.html`, icon: NAV_ICONS.dashboard, label: "nav_dashboard" },
            ]
          : [
              { key: "dashboard", href: `${base}pages/dashboard.html`, icon: NAV_ICONS.dashboard, label: "nav_dashboard" },
            ],
    },
    {
      labelKey: "grp_records",
      items: [
        { key: "upload", href: `${base}pages/upload-report.html`, icon: NAV_ICONS.upload, label: "nav_upload" },
        { key: "reports", href: `${base}pages/report-history.html`, icon: NAV_ICONS.reports, label: "nav_reports" },
        { key: "verify", href: `${base}pages/verify-report.html`, icon: NAV_ICONS.verify, label: "nav_verify" },
        { key: "explain", href: `${base}pages/report-explanation.html`, icon: NAV_ICONS.explain, label: "nav_explain" },
        { key: "trends", href: `${base}pages/health-trends.html`, icon: NAV_ICONS.trends, label: "nav_trends" },
      ],
    },
    {
      labelKey: "grp_meds",
      items: [
        { key: "medicines", href: `${base}pages/medicines.html`, icon: NAV_ICONS.medicines, label: "nav_medicines" },
        { key: "reminders", href: `${base}pages/reminders.html`, icon: NAV_ICONS.reminders, label: "nav_reminders" },
        { key: "notifications", href: `${base}pages/notifications.html`, icon: NAV_ICONS.notifications, label: "nav_notifications" },
      ],
    },
    {
      labelKey: "grp_family",
      items: [
        ...(isCaregiver ? [] : [{ key: "caregiver", href: `${base}pages/caregiver-dashboard.html`, icon: NAV_ICONS.caregiver, label: "nav_caregiver" }]),
        { key: "profile", href: `${base}pages/profile.html`, icon: NAV_ICONS.profile, label: "nav_profile" },
      ],
    },
  ];

  const shellHost = document.getElementById("app-shell-header");
  const mainEl = document.getElementById("main-content");
  const footerHost = document.getElementById("app-shell-footer");
  const wrap = document.querySelector(".wrap");

  if (footerHost) {
    footerHost.innerHTML = `
      <footer class="safety-footer">
        <div>
          <strong data-i18n="safety_title">${t("safety_title")}</strong>
          <span data-i18n="safety_body">${t("safety_body")}</span>
        </div>
        <div class="text-muted">DoseMate &bull; Synthetic Demo Data Only</div>
      </footer>
    `;
  }

  if (wrap && mainEl && !document.querySelector(".app-layout")) {
    const layout = document.createElement("div");
    layout.className = "app-layout";
    layout.innerHTML = `
      <a href="#main-content" class="skip-link">Skip to main content</a>
      <div class="sidebar-backdrop" id="sidebar-backdrop"></div>

      <aside class="sidebar" id="app-sidebar" aria-label="Sidebar navigation">
        <div class="sidebar-brand">
          <a href="${base}pages/dashboard.html" class="brand">
            <span class="brand-mark">+</span>
            <span class="brand-copy">
              <span class="brand-name">DoseMate</span>
              <span class="brand-sub" data-i18n="brand_sub">${t("brand_sub")}</span>
            </span>
          </a>
          <button type="button" class="sidebar-collapse-btn" id="sidebar-collapse-btn" title="Collapse sidebar" aria-label="Collapse sidebar">
            ${NAV_ICONS.collapse}
          </button>
        </div>

        <nav class="sidebar-nav">
          ${navGroups
            .map(
              (group) => `
              <div class="sidebar-group-label" data-i18n="${group.labelKey}">${t(group.labelKey)}</div>
              ${group.items
                .map(
                  (item) => `
                  <a href="${item.href}" class="side-link ${effectiveKey === item.key ? "is-active" : ""}" title="${escapeHtml(t(item.label))}">
                    ${item.icon}
                    <span class="side-link-text" data-i18n="${item.label}">${t(item.label)}</span>
                  </a>`
                )
                .join("")}`
            )
            .join("")}
        </nav>

        <div class="sidebar-footer">
          <a href="${base}pages/profile.html" class="sidebar-user-card" title="${escapeHtml(user.email)}">
            <span class="user-avatar-sm">${escapeHtml(getInitials(user.full_name))}</span>
            <span class="sidebar-user-meta">
              <span class="sidebar-user-name">${escapeHtml(user.full_name || "User")}</span>
              <span class="role-tag">${escapeHtml(user.account_type)}</span>
            </span>
          </a>
          <button type="button" class="sidebar-logout-btn" id="logout-btn">
            ${NAV_ICONS.logout}
            <span class="side-link-text" data-i18n="nav_logout">${t("nav_logout")}</span>
          </button>
        </div>
      </aside>

      <div class="app-main">
        <header class="top-header">
          <div class="header-left">
            <button type="button" class="menu-toggle" id="mobile-menu-toggle" aria-label="Open menu">☰</button>
            <div>
              <div class="header-crumb" data-i18n="${meta.crumbKey}">${escapeHtml(t(meta.crumbKey))}</div>
              <div class="header-title" data-i18n="${meta.titleKey}">${escapeHtml(t(meta.titleKey))}</div>
            </div>
          </div>

          <div class="header-controls">
            <div class="seg-group" role="group" aria-label="Language">
              <button type="button" class="seg-btn ${lang === "en" ? "is-active" : ""}" data-lang-btn="en">English</button>
              <button type="button" class="seg-btn ${lang === "hi" ? "is-active" : ""}" data-lang-btn="hi">हिन्दी</button>
              <button type="button" class="seg-btn ${lang === "mr" ? "is-active" : ""}" data-lang-btn="mr">मराठी</button>
            </div>
            <div class="seg-group" role="group" aria-label="Font size">
              <button type="button" class="seg-btn ${fontScale === "normal" ? "is-active" : ""}" data-font-btn="normal" title="Standard text">A</button>
              <button type="button" class="seg-btn ${fontScale === "large" ? "is-active" : ""}" data-font-btn="large" title="Large text">A+</button>
              <button type="button" class="seg-btn ${fontScale === "xlarge" ? "is-active" : ""}" data-font-btn="xlarge" title="Extra-large text">A++</button>
            </div>
            <button type="button" class="contrast-btn ${highContrast ? "is-active" : ""}" data-contrast-toggle aria-pressed="${highContrast}">
              <span aria-hidden="true">◐</span>
              <span data-i18n="a11y_contrast">${t("a11y_contrast")}</span>
            </button>
            <span class="api-status" data-api-status>${t("api_checking")}</span>
          </div>
        </header>

        <div class="app-content" id="app-content-slot"></div>
      </div>
    `;

    const contentSlot = layout.querySelector("#app-content-slot");
    contentSlot.appendChild(mainEl);
    if (footerHost) layout.querySelector(".app-main").appendChild(footerHost);
    if (shellHost) shellHost.remove();
    wrap.innerHTML = "";
    wrap.appendChild(layout);
  }

  // Bind controls
  document.querySelectorAll("[data-lang-btn]").forEach((btn) => {
    btn.addEventListener("click", () => setLang(btn.dataset.langBtn));
  });
  document.querySelectorAll("[data-font-btn]").forEach((btn) => {
    btn.addEventListener("click", () => setFontScale(btn.dataset.fontBtn));
  });
  document.querySelectorAll("[data-contrast-toggle]").forEach((btn) => {
    btn.addEventListener("click", toggleContrastMode);
  });

  document.getElementById("sidebar-collapse-btn")?.addEventListener("click", () => {
    const collapsed = document.documentElement.classList.toggle("sidebar-collapsed");
    localStorage.setItem("dosemate_sidebar_collapsed", String(collapsed));
  });

  const sidebar = document.getElementById("app-sidebar");
  const backdrop = document.getElementById("sidebar-backdrop");
  document.getElementById("mobile-menu-toggle")?.addEventListener("click", () => {
    sidebar?.classList.add("is-open");
    backdrop?.classList.add("open");
  });
  backdrop?.addEventListener("click", () => {
    sidebar?.classList.remove("is-open");
    backdrop?.classList.remove("open");
  });

  document.getElementById("logout-btn")?.addEventListener("click", () => {
    stopSpeech();
    clearSession();
    window.location.href = `${base}login.html`;
  });

  document.documentElement.lang = lang;
  checkApiHealth();
  startReminderWatcher(user);
  return user;
}

/* =====================================================================
   Live In-Browser Reminder Watcher (Chime + Desktop Notification + Voice)
   Checks every 15s across ALL pages while DoseMate is open.
   ===================================================================== */
let __reminderWatcherTimer = null;

function playGentleChime() {
  try {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtx) return;
    const ctx = new AudioCtx();
    const notes = [523.25, 659.25, 783.99]; // C5 -> E5 -> G5 gentle medical chime
    notes.forEach((freq, i) => {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = "sine";
      osc.frequency.value = freq;
      gain.gain.setValueAtTime(0.001, ctx.currentTime + i * 0.22);
      gain.gain.exponentialRampToValueAtTime(0.22, ctx.currentTime + i * 0.22 + 0.04);
      gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + i * 0.22 + 0.45);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(ctx.currentTime + i * 0.22);
      osc.stop(ctx.currentTime + i * 0.22 + 0.5);
    });
  } catch (_) {
    /* audio blocked until user interaction */
  }
}

function getAlertedSet() {
  try {
    return new Set(JSON.parse(sessionStorage.getItem("dosemate_alerted_rems") || "[]"));
  } catch (_) {
    return new Set();
  }
}

function markAlerted(key) {
  const set = getAlertedSet();
  set.add(key);
  sessionStorage.setItem("dosemate_alerted_rems", JSON.stringify([...set]));
}

function showDueAlarmModal(rem, user) {
  const existing = document.getElementById("dosemate-alarm-modal");
  if (existing) existing.remove();

  const medName = rem.medicine_name || "Medicine";
  const dosage = rem.dosage || "";
  const timeStr = formatTime12(rem.scheduled_time || (rem.due_at || "").slice(11, 19));
  const inst = rem.instructions || "";

  // 1. Gentle audio chime
  playGentleChime();

  // 2. Browser desktop notification (if granted)
  if ("Notification" in window && Notification.permission === "granted") {
    try {
      const n = new Notification(`⏰ DoseMate: Time for ${medName}`, {
        body: `${dosage} • Scheduled at ${timeStr}${inst ? ` — ${inst}` : ""}`,
        requireInteraction: true,
      });
      n.onclick = () => { window.focus(); n.close(); };
    } catch (_) {}
  }

  // 3. Voice announcement in the currently selected language (English / Hindi / Marathi)
  try {
    const lang = getLang();
    const spokenAlert =
      lang === "hi"
        ? `दवाई का समय हो गया है। कृपया अपनी दवाई लें: ${medName}, ${dosage}। ${inst}`
        : lang === "mr"
          ? `औषध घेण्याची वेळ झाली आहे. कृपया तुमचे औषध घ्या: ${medName}, ${dosage}. ${inst}`
          : `Reminder: It is time to take your medicine, ${medName}, ${dosage}. ${inst}`;
    speakText(spokenAlert, lang);
  } catch (_) {}

  // 4. High-visibility elderly-friendly in-page alarm modal
  const overlay = document.createElement("div");
  overlay.id = "dosemate-alarm-modal";
  overlay.className = "modal-overlay open";
  overlay.setAttribute("role", "alertdialog");
  overlay.setAttribute("aria-modal", "true");
  overlay.style.zIndex = "3000";
  overlay.innerHTML = `
    <div class="modal-box" style="max-width:520px; border:3px solid #0f6853; text-align:center;">
      <div style="font-size:3rem; line-height:1; margin-bottom:10px;" aria-hidden="true">⏰</div>
      <div class="eyebrow" style="margin-bottom:6px;">Medicine Reminder Due</div>
      <h2 style="font-size:1.8rem; font-weight:800; color:var(--ink);">${escapeHtml(medName)}</h2>
      <p style="font-size:1.25rem; font-weight:700; color:var(--emerald-text); margin:6px 0;">${escapeHtml(dosage)} &bull; ${escapeHtml(timeStr)}</p>
      ${inst ? `<p class="text-muted mb-3" style="font-size:1rem;">${escapeHtml(inst)}</p>` : `<div class="mb-3"></div>`}
      <div class="stack" style="gap:10px;">
        <button type="button" class="btn btn-emerald btn-lg" data-alarm-act="TAKEN" style="min-height:58px; font-size:1.15rem;">✓ ${t("taken")}</button>
        <div class="row" style="justify-content:center; gap:10px;">
          <button type="button" class="btn btn-amber btn-lg" data-alarm-act="SNOOZED" style="flex:1;">⏰ ${t("snooze_15")}</button>
          <button type="button" class="btn btn-lg" data-alarm-act="SKIPPED" style="flex:1;">✕ ${t("skip")}</button>
        </div>
        <button type="button" class="btn btn-ghost btn-sm" id="alarm-dismiss-btn">Dismiss popup</button>
      </div>
    </div>
  `;
  document.body.appendChild(overlay);

  const closeModal = () => {
    stopSpeech();
    overlay.remove();
  };

  overlay.querySelector("#alarm-dismiss-btn")?.addEventListener("click", closeModal);
  overlay.querySelectorAll("[data-alarm-act]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const action = btn.dataset.alarmAct;
      closeModal();
      if (rem.is_test) {
        showToast(`Test alarm responded: ${action}`);
        return;
      }
      try {
        await apiRequest(`/reminders/${rem.reminder_id}/status`, {
          method: "PUT",
          body: JSON.stringify({ status: action, action_by: user.user_id, snooze_minutes: 15 }),
        });
        showToast(action === "TAKEN" ? "Marked as Taken!" : action === "SNOOZED" ? "Snoozed for 15 minutes." : "Marked as Skipped.");
        window.dispatchEvent(new CustomEvent("dosemate:reminderupdated"));
      } catch (err) {
        showToast(err.message || "Could not update reminder.", "error");
      }
    });
  });
}

async function checkDueReminders(user) {
  if (!user || !user.user_id) return;
  const patientId = getActivePatientId() || user.user_id;
  const today = getTodayISO();
  const now = new Date();
  const alerted = getAlertedSet();

  try {
    const res = await apiRequest(`/reminders?patient_id=${patientId}&target_date=${today}`, { timeoutMs: 4000 });
    const rems = res.reminders || [];

    for (const rem of rems) {
      if (rem.status === "PENDING") {
        // Parse YYYY-MM-DD HH:MM:SS as local time
        const due = new Date(String(rem.due_at).replace(" ", "T"));
        const diffMs = now.getTime() - due.getTime();
        const key = `p_${rem.reminder_id}_${rem.due_at}`;
        // Trigger if due right now or within the last 15 minutes
        if (diffMs >= 0 && diffMs <= 15 * 60000 && !alerted.has(key)) {
          markAlerted(key);
          showDueAlarmModal(rem, user);
          return; // Show one alarm at a time
        }
      } else if (rem.status === "SNOOZED" && rem.snoozed_until) {
        const snz = new Date(`${today}T${rem.snoozed_until}`);
        const diffMs = now.getTime() - snz.getTime();
        const key = `s_${rem.reminder_id}_${rem.snoozed_until}`;
        if (diffMs >= 0 && diffMs <= 15 * 60000 && !alerted.has(key)) {
          markAlerted(key);
          showDueAlarmModal(rem, user);
          return;
        }
      }
    }
  } catch (_) {
    /* ignore transient polling failures */
  }
}

function startReminderWatcher(user) {
  if (__reminderWatcherTimer) clearInterval(__reminderWatcherTimer);
  if (!user || !user.user_id) return;
  // Check soon after load, then every 15 seconds
  setTimeout(() => checkDueReminders(user), 1200);
  __reminderWatcherTimer = setInterval(() => checkDueReminders(user), 15000);
}

function requestBrowserNotificationPermission() {
  if (!("Notification" in window)) {
    showToast("This browser does not support desktop notifications.", "warning");
    return;
  }
  Notification.requestPermission().then((perm) => {
    window.dispatchEvent(new CustomEvent("dosemate:notifchange", { detail: { permission: perm } }));
    if (perm === "granted") {
      showToast("Browser notifications enabled! You'll get alerts when doses are due.");
      playGentleChime();
    } else if (perm === "denied") {
      showToast("Notifications blocked in browser settings. You'll still see the in-page alarm & chime.", "warning");
    }
  });
}

document.addEventListener("DOMContentLoaded", () => {
  initAccessibility();
  applyTranslations();
  document.querySelectorAll("[data-lang-btn]").forEach((btn) => {
    btn.addEventListener("click", () => setLang(btn.dataset.langBtn));
  });
  document.querySelectorAll("[data-font-btn]").forEach((btn) => {
    btn.addEventListener("click", () => setFontScale(btn.dataset.fontBtn));
  });
  document.querySelectorAll("[data-contrast-toggle]").forEach((btn) => {
    btn.addEventListener("click", toggleContrastMode);
  });
});
