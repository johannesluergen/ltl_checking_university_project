# LTL Conformance Checking Backend

A prototype backend for evaluating Linear Temporal Logic (LTL) rules on event logs.  
Implements modular API endpoints for event log upload, rule evaluation, and filtering.

---

## Getting Started

### 1. Create and activate a virtual environment
```
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS/Linux
source .venv/bin/activate
```

### 2. Install dependencies
```
pip install -r backend/requirements.txt
```

### 3. Run the backend server
```
uvicorn backend.app.main:app --reload
```

The API will be available at  
**http://127.0.0.1:8000**

---

## 4. Test Connection
Visit:
```
http://127.0.0.1:8000/api/health
```

Expected response:
```
{"status": "ok"}
```

---

## Project Structure
```
ltl/
├── backend/
│   ├── app/
│   │   ├── main.py          # FastAPI entry point
│   │   ├── api/             # API route files (eventlog, rules, etc.)
│   │   └── services/        # Business logic (LTL evaluation, PM4Py calls)
│   ├── requirements.txt     # Backend dependencies
│   └── Dockerfile           # Container definition
│
├── frontend/
│   ├── package.json         # Frontend dependencies (placeholder)
│   ├── src/                 # Source code for components
│   └── public/              # Static assets
│
├── docs/
│   ├── index.md             # Documentation index
│   └── user_manual.md       # User manual draft
│
├── uploads/                 # Temporary event log storage
├── docker-compose.yml       # Local backend/frontend orchestration
├── .gitignore               # Ignore venv, caches, uploads
└── README.md                # This file
```

---

## Development Notes

- Framework: **FastAPI**
- Server: **Uvicorn**
- Dependencies handled via `requirements.txt`
- Run locally with `--reload` for auto-restart
- Default CORS enabled for ports 5173 and 3000 (frontend dev)

---