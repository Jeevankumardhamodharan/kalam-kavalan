# KALAM KAVALAN

**Event-Aware Agentic AI for Cyber Patrolling and Digital Intelligence**

KALAM KAVALAN is an enterprise cybersecurity operations platform that uses real-world public event calendars, date-effective official notices, multilingual content analysis (Tamil, English, Tanglish), and a 10-agent LangGraph workflow to dynamically prioritize authorized digital patrol activities and surface evidence-backed intelligence for human officer review.

---

## Key Capabilities

- **Command Centre**: Live KPIs, threat detection timeline, category distribution, district risk breakdown, agent health monitor, data source availability, and alert response metrics computed directly from stored records.
- **Event Intelligence Engine**: Monthly calendar, timeline, and card views covering festivals, government welfare announcements, educational admissions, recruitment exams, sporting events, public celebrations, natural disasters, tourism seasons, financial deadlines, and emergencies.
- **Self-Adaptive Patrol Planner**: Allocates a fixed monitoring budget dynamically based on event proximity and risk priors while reserving 20% baseline coverage for unrelated feeds. Includes live **Mode A (Fixed)** vs **Mode B (Adaptive)** replay evaluation on the 300-record synthetic dataset.
- **10-Agent LangGraph Orchestration**:
  - `AGT-01` Event Intelligence Agent
  - `AGT-02` Threat Anticipation Agent
  - `AGT-03` Patrol Planning Agent
  - `AGT-04` Content Analysis Agent (with prompt-injection sanitization)
  - `AGT-05` Multilingual Intelligence Agent (Tamil / English / Tanglish)
  - `AGT-06` Multimodal Analysis Agent (OCR metadata + SHA-256 hashing)
  - `AGT-07` Verification Agent (checks against date-effective official notices)
  - `AGT-08` Campaign Correlation Agent (privacy-preserving hashes + cross-lingual similarity)
  - `AGT-09` Intelligence Reporting Agent
  - `AGT-10` Feedback Agent
- **Campaign Intelligence Graph**: Interactive React Flow graph linking events, multilingual content variants, anonymized payment references, official notices, and evidence records.
- **Geospatial Intelligence**: Interactive Leaflet district map of Tamil Nadu with aggregated risk markers and event drill-down.
- **Explainable Risk Scoring**: 0–100 configurable prototype bands (`0–24 Low`, `25–49 Moderate`, `50–74 High`, `75–100 Critical`), exact additive feature attribution, and **separate** model confidence score.
- **Evidence Management**: SHA-256 integrity sealing and live verification, redacted previews, versioned annotations, and retention status.
- **Officer Review & Public Awareness**: Structured human-oversight lifecycle (`New Alert → Evidence Collection → AI Verification → Officer Review → Decision → Resolution → Feedback`) and trilingual awareness drafts requiring mandatory supervisor approval.
- **AI Intelligence Copilot**: RAG assistant grounded strictly in stored records with internal reference citations.
- **PDF Intelligence Reports**: Downloadable enterprise briefings generated via ReportLab.
- **Security & Governance**: scrypt password hashing, JWT authentication, optional TOTP MFA, RBAC (`Administrator`, `Supervisor`, `Analyst`, `Read-only`), rate limiting, PII masking, prompt-injection sanitization, and immutable audit logs.

---

## Project Structure

```text
kalam-kavalan/
├── agents/             # LangGraph 10-agent workflow & configurable LLM provider
├── backend/            # FastAPI app, SQLAlchemy 24-table schema, auth, PDF reports
├── datasets/           # Reproducible 300-record synthetic dataset generator (ta/en/ta-en)
├── database/           # Local SQLite database + PostgreSQL pgvector init SQL
├── frontend/           # React + TypeScript + Vite + Tailwind + Recharts + React Flow + Leaflet
├── infrastructure/     # Dockerfiles and Nginx reverse proxy config
├── migrations/         # Alembic migration configuration
├── ml/                 # Multilingual NLP, scoring, IsolationForest, OCR, evaluation harness
├── tests/              # Automated unit and integration tests
├── docker-compose.yml
└── .env.example
```

---

## Quick Start (Windows PowerShell — No Docker Required)

```powershell
# 1. Navigate to the project root
cd kalam-kavalan

# 2. Copy environment config (optional; sensible local defaults apply automatically)
Copy-Item .env.example .env

# 3. Create Python virtual environment and install dependencies
python -m venv --system-site-packages .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt

# 4. Generate the 300-record synthetic dataset & initialize/seed the database
.\.venv\Scripts\python.exe datasets\generate_dataset.py
.\.venv\Scripts\python.exe -m backend.app.init_db

# 5. Start the FastAPI backend (Terminal 1)
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload

# 6. Install and start the React frontend (Terminal 2)
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173** in your browser. API documentation is served at **http://localhost:8000/docs**.

### Local Demonstration Accounts

| Role | Username | Password |
| :--- | :--- | :--- |
| Administrator | `admin` | `Admin@2026!` |
| Supervisor | `supervisor` | `Super@2026!` |
| Analyst | `analyst` | `Analyst@2026!` |
| Read-only | `viewer` | `Viewer@2026!` |

---

## Docker Compose Deployment (PostgreSQL + pgvector + Redis)

```powershell
cd kalam-kavalan
Copy-Item .env.example .env
# Edit .env to set POSTGRES_PASSWORD and a strong SECRET_KEY
docker compose up --build -d
```

Frontend is served at **http://localhost:8080** and backend API at **http://localhost:8000**.

---

## Running Automated Tests

```powershell
cd kalam-kavalan
.\.venv\Scripts\python.exe -m pytest tests\test_kalam_kavalan.py -v
```

---

## Flagship Demonstration Walkthrough

1. Sign in as **Supervisor** (`supervisor` / `Super@2026!`).
2. Click **Run Demonstration** in the top navigation bar.
3. The backend executes the 10-agent LangGraph workflow against the upcoming Pongal Festival and three synthetic ads (Tamil, English, Tanglish) requesting a fictional ₹99 fee for a free gift.
4. Inspect the correlated graph in **Campaign Intelligence**, compare flagged ads against the official notice in **Officer Review**, record a decision, download the generated PDF in **Intelligence Reports**, and review the Tamil draft in **Public Awareness**.
5. Click the **Reset** icon anytime to replay the demonstration.

---

## Configuration Notes (External Services & Data)

- **No paid API keys are required** for local operation: `AI_PROVIDER=local` runs deterministic grounded verification and reporting. To enable Gemini or local Ollama, set `AI_PROVIDER=gemini` with `GEMINI_API_KEY`, or `AI_PROVIDER=ollama` with `OLLAMA_BASE_URL` in `.env`.
- **OCR**: Tamil+English image OCR requires Tesseract (`tesseract-ocr` + `tam`/`eng` language packs) and `pytesseract`. When absent, uploaded artifacts are still SHA-256 hashed, saved safely, and transparently marked `pending_manual_ocr`.
- **Synthetic Data**: All 300 seeded records, official circulars, and district aggregates are clearly flagged synthetic demonstration data (`is_demo_data=true`).
