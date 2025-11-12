# LTL Conformance Checking

A prototype platform for evaluating Linear Temporal Logic (LTL) rules on process-mining event logs. The stack currently consists of:

- **FastAPI** backend that accepts `.xes` event log uploads and exposes health-check endpoints.
- **Vue 3 + Vite** frontend scaffold that provides a placeholder UI for uploading logs and navigating future features.

The project is under active development—several components are still stubs or placeholders.

---

## Project Structure

```
ltl/
├── backend/
│   ├── api/
│   │   └── heventlog.py        # Event log upload endpoint
│   ├── __init__.py            # Marks backend as a Python package
│   ├── services/
│   │   └── __init__.py        # Placeholder for future business logic
│   ├── main.py                # FastAPI entry point
│   └── requirements.txt       # Backend Python dependencies
├── docs/
│   └── user_manual.md         # Draft user documentation
├── frontend/
│   ├── .prettierrc.json       # Frontend formatting rules
│   ├── eslint.config.js       # ESLint flat configuration
│   ├── index.html             # Vite dev entrypoint
│   ├── package-lock.json
│   ├── package.json
│   ├── public/
│   │   └── index.html
│   ├── src/
│   │   ├── App.vue
│   │   ├── components/
│   │   │  ├── AppGuide.vue
│   │   │  ├── AppHeader.vue
│   │   │  ├── AppSidebar.vue
│   │   │  ├── SwitchButton.vue
│   │   │  └── UploadWindow.vue
│   │   ├── main.js
│   │   ├── router/
│   │   │   └── index.js
│   │   └── views/
│   │       ├── MainView.vue
│   │       ├── MapColumnsView.vue
│   │       ├── VisualizeView.vue
│   │       └── UploadView.vue
│   └── vite.config.js
├── uploads/                   # Runtime storage for uploaded event logs
├── .flake8
├── pyproject.toml
├── .gitignore                 # Git ignore rules
└── README.md                  # This document
```

---

## Backend (FastAPI)

### Environment Setup

1. Create and activate a virtual environment:
   ```bash
   python -m venv .venv
   # Windows
   .venv\Scripts\activate
   # macOS / Linux
   source .venv/bin/activate
   ```
2. Install dependencies:
   ```bash
   pip install -r backend/requirements.txt
   ```

### Running the Server

```bash
uvicorn backend.main:app --reload
```

The API will be available at **http://127.0.0.1:8000**.

### Linting

Run from the project root after installing `backend/requirements.txt`:

```bash
isort backend/
flake8 backend/
black backend/
```
Windows notes:

- If `black`/`isort` aren’t on PATH, use module form:
  ```bash
  python -m black backend
  python -m isort backend
  ```

### Available Endpoints

- `GET /api/health` – Simple health probe returning `{"status": "ok"}`.
- `POST /api/eventlog/upload` – Accepts `.xes` files, stores them under `uploads/`, and responds with storage metadata. Unsupported extensions result in HTTP 400.
- `GET /` – Returns a minimal identifier payload `{"service": "ltl-backend"}`.

---

## Frontend (Vue 3 + Vite)

### Environment Setup

```bash
cd frontend
npm install
# or: pnpm install
```

### Development Server

```bash
npm run dev
```

The Vite dev server runs on **http://127.0.0.1:5173** by default.

### Production Build

```bash
npm run build
```

Compiled assets are emitted to `frontend/dist/` and can be hosted separately or served by the backend in a future iteration.

### Optional Environment Variables

Create a `.env` file in `frontend/` if you want to configure the backend base URL:

```
VITE_API_BASE_URL=http://127.0.0.1:8000/api
```

All HTTP clients should reference this variable when implemented.

### Linting

Run from `frontend/`:

```bash
npm run lint
npm run format
```
---

## Development Notes & Next Steps

- **Backend roadmap:** Populate `backend/services/` with LTL evaluation logic and PM4Py integration, then expose additional API endpoints for rule management and analysis.
- **Frontend roadmap:** Replace placeholder components with production-ready UI, hook the upload widget to the backend API, and build out rule authoring / results visualization flows.
- **Documentation:** Flesh out `docs/user_manual.md` with real instructions, examples, and screenshots.
- **Testing:** Introduce automated tests (unit, integration) for both backend and frontend modules.
