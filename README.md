# SpendSense AI

Personal AI financial assistant web application built with **React + Tailwind CSS + Recharts**, **FastAPI**, **Supabase PostgreSQL + Auth**, and **Google Gemini Function Calling**.

## Architecture Principle
- **Gemini** handles only natural-language understanding (tool selection & argument extraction) and friendly response wording.
- **Deterministic Python (`FinanceService`)** performs all financial math (balances, totals, budgets, Money Survival Mode daily/weekly limits, outlier detection, month-over-month comparisons, purchase simulations, and savings goals) directly against user-scoped PostgreSQL records.
- **Security**: Supabase Auth JWTs are verified on every protected endpoint; `user_id` is always derived from the verified JWT (never from request bodies or LLM tool arguments); Row Level Security (RLS) is enabled on all tables.

## Folder Structure
```
hack/
├── .gitignore
├── render.yaml
├── README.md
├── supabase/
│   └── migrations/
│       └── 001_initial_schema.sql
├── backend/
│   ├── .env.example
│   ├── pytest.ini
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── auth.py
│   │   ├── dependencies.py
│   │   ├── schemas.py
│   │   ├── db/
│   │   │   ├── repository.py
│   │   │   ├── supabase_store.py
│   │   │   └── memory_store.py
│   │   ├── routers/
│   │   │   ├── chat.py
│   │   │   └── finance.py
│   │   ├── services/
│   │   │   ├── finance_service.py
│   │   │   └── chatbot_service.py
│   │   └── utils/
│   │       └── currency.py
│   └── tests/
│       ├── test_finance_service.py
│       └── test_chatbot_api.py
└── frontend/
    ├── .env.example
    ├── vercel.json
    ├── package.json
    ├── vite.config.js
    ├── tailwind.config.js
    ├── postcss.config.js
    ├── index.html
    └── src/
        ├── App.jsx
        ├── main.jsx
        ├── index.css
        ├── context/AuthContext.jsx
        ├── lib/
        │   ├── supabase.js
        │   ├── api.js
        │   ├── format.js
        │   └── queryInvalidation.js
        ├── components/
        │   ├── Layout.jsx
        │   └── chat/
        │       ├── ChatCards.jsx
        │       └── QuickActionModal.jsx
        └── pages/
            ├── AuthPage.jsx
            ├── ChatbotPage.jsx
            ├── DashboardPage.jsx
            ├── TransactionsPage.jsx
            ├── BudgetsPage.jsx
            ├── SurvivalPage.jsx
            └── SavingsPage.jsx
```

## Setup & Run Locally

### Quick Start (Single-Command Local Fullstack with SQLite)
Runs both the bundled React frontend and FastAPI backend + SQLite database + local AI fallback in one terminal:
```powershell
python run.py
```
Then open `http://127.0.0.1:8000` (or the port printed in the terminal).

### Optional: Supabase + Gemini Cloud Mode
1. Create a Supabase project.
2. Open **SQL Editor** and run `supabase/migrations/001_initial_schema.sql`.
3. Copy Project URL, Anon Key, Service Role Key, and JWT Secret from **Project Settings -> API** into `backend/.env` and `frontend/.env`, plus `GEMINI_API_KEY` into `backend/.env`.

### 2. Backend (FastAPI)
```bash
cd backend
cp .env.example .env   # fill in SUPABASE_* and GEMINI_API_KEY
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Run backend tests:
```bash
pytest -c pytest.ini -v
```

### 3. Frontend (React + Vite)
```bash
cd frontend
cp .env.example .env   # fill in VITE_API_BASE_URL, VITE_SUPABASE_URL, VITE_SUPABASE_ANON_KEY
npm install
npm run dev
```

## Deployment
- **Backend on Render**: Connect repo using `render.yaml`, set secret env vars (`SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_JWT_SECRET`, `GEMINI_API_KEY`, `GEMINI_MODEL`, `CORS_ORIGINS=https://<your-app>.vercel.app`).
- **Frontend on Vercel**: Import `frontend/` directory, framework preset `Vite`, set `VITE_API_BASE_URL`, `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY`. `frontend/vercel.json` handles SPA routing.
