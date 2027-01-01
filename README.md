# DoseMate

DoseMate is a medical report companion and medicine reminder web app built for patients (especially elderly users) and their family caregivers.

## Features

- **User Accounts & Roles:** Register and log in as a Patient, Family Caregiver, or Admin (passwords hashed with Argon2 via `pwdlib`).
- **Report Upload & OCR:** Upload PDF, JPG, JPEG, or PNG medical reports and prescriptions. Extracts text using PyMuPDF and EasyOCR, and flags blurry/low-confidence images instead of guessing values.
- **Human Verification:** Review, edit, confirm, or reject extracted test results and medicines before saving.
- **Plain-Language Summaries:** Simple explanations in **English, Hindi, and Marathi** using Google Gemini (`gemini-2.5-flash`) with a rule-based fallback.
- **Medicine Reminders:** Morning / Afternoon / Night schedules with large **Taken**, **Snooze 15 min**, and **Skip** buttons. Generates daily reminders from `start_date` to `end_date` (or 7 days if no end date is set).
- **Email & SMS Alerts:** Sends automatic reminders 10 minutes before due time (Email via Gmail SMTP, SMS via TextBee Android gateway) based on user consent.
- **Voice Read-Aloud & Accessibility:** Built-in browser `SpeechSynthesis` read-aloud (`EN` / `HI` / `MR`), text-size controls (`A` / `A+` / `A++`), and high-contrast mode.
- **Caregiver Dashboard:** Consent-based patient linking (`PENDING` / `APPROVED` / `REVOKED`), today's reminder checklist, report review access, and missed-dose alerts.
- **Admin Console:** Manage users, roles, account status, and view audit logs.
- **Health Trends:** Plots confirmed numeric lab metrics over time (`frontend/pages/health-trends.html`).

## Tech Stack

- **Frontend:** HTML, CSS, JavaScript
- **Backend:** FastAPI (Python), SQLAlchemy, PyMySQL
- **Database:** MySQL
- **OCR:** PyMuPDF, EasyOCR, OpenCV
- **AI Explanations:** Google Gemini API
- **Notifications:** Gmail SMTP (Email), TextBee (SMS)
- **Security:** `pwdlib` (Argon2 password hashing)

## Folder Structure

```text
DoseMate_new/
├── backend/          # FastAPI app, models, schemas, and services
├── database/         # schema.sql and sample_data.sql
├── frontend/         # HTML pages, CSS, and JS files
├── sample_reports/   # Sample test images (clear and blurry)
└── README.md
```

## How to Run Locally

### 1. Database Setup
1. Start MySQL and create the database:
   ```sql
   CREATE DATABASE dosemate_db;
   ```
2. Run `database/schema.sql` (and optionally `database/sample_data.sql`).
3. Update the database credentials in `backend/database.py` if needed.

### 2. Environment Variables
Create `backend/.env` with your keys (optional features work when their keys are set):

```env
GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL=gemini-2.5-flash

SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your_gmail_address
SMTP_APP_PASSWORD=your_gmail_app_password

TEXTBEE_API_KEY=your_textbee_api_key
TEXTBEE_DEVICE_ID=your_textbee_device_id
```

### 3. Start the Backend
```bash
cd backend
venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --reload
```
The API runs at `http://127.0.0.1:8000` (docs at `http://127.0.0.1:8000/docs`).

### 4. Open the Frontend
Serve or open `frontend/login.html` (for example, using VS Code Live Server or `python -m http.server 5500` inside `frontend/`).


