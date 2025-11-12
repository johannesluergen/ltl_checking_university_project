# LTL Conformance Checking

A prototype platform for evaluating Linear Temporal Logic (LTL) rules on process-mining event logs. The stack currently consists of:

- **FastAPI** backend that accepts `.xes` event log uploads and exposes health-check endpoints.
- **Vue 3 + Vite** frontend scaffold that provides a placeholder UI for uploading logs and navigating future features.

The project is under active development—several components are still stubs or placeholders.

---

## Project Structure

.gitattributes
.husky/
  pre-commit
  commit-msg
```
ltl/
├── .gitattributes               # Force LF for Husky scripts (cross-platform safety)
├── .gitignore                   # Git ignore rules
├── .flake8                      # Backend linting rules
├── pyproject.toml               # Black + isort config for backend
├── README.md                    # This document
├── package-lock.json            # Node dependency lockfile (root-level)
├── docs/
│   └── user_manual.md           # Draft user documentation
├── backend/
│   ├── api/
│   │   └── eventlog.py          # Event log upload, mapping, and preview endpoints
│   ├── services/
│   │   └── __init__.py          # Placeholder for future LTL evaluation logic
│   ├── __init__.py              # Marks backend as a Python package
│   ├── main.py                  # FastAPI entry point
│   └── requirements.txt         # Backend Python dependencies
├── frontend/
│   ├── .prettierrc.json         # Frontend formatting rules
│   ├── eslint.config.js         # ESLint flat configuration
│   ├── index.html               # Vite dev entrypoint
│   ├── package.json
│   ├── package-lock.json
│   ├── public/
│   │   └── index.html
│   ├── src/
│   │   ├── App.vue
│   │   ├── main.js
│   │   ├── router/
│   │   │   └── index.js
│   │   ├── components/
│   │   │   ├── AppGuide.vue
│   │   │   ├── AppHeader.vue
│   │   │   ├── AppSidebar.vue
│   │   │   ├── SwitchButton.vue
│   │   │   └── UploadWindow.vue
│   │   └── views/
│   │       ├── MainView.vue
│   │       ├── MapColumnsView.vue
│   │       ├── VisualizeView.vue
│   │       └── UploadView.vue
│   └── vite.config.js
├── uploads/                     # Runtime storage for uploaded and mapped event logs
├── .husky/                      # Git hooks (run pre-commit lint and commit-msg checks)
│   ├── pre-commit
│   └── commit-msg
└── venv/                        # Virtual environment (ignored)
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

This project uses Husky to automatically run backend (Black, isort, Flake8) and frontend (ESLint, Prettier) checks before each commit. Commit messages are validated to match `[type] message` with type one of: feat, fix, chore, docs, refactor, test.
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

Linting and formatting also run automatically via Husky pre-commit hooks.
---

## Development Notes & Next Steps

- **Backend roadmap:** Populate `backend/services/` with LTL evaluation logic and PM4Py integration, then expose additional API endpoints for rule management and analysis.
- **Frontend roadmap:** Replace placeholder components with production-ready UI, hook the upload widget to the backend API, and build out rule authoring / results visualization flows.
- **Documentation:** Flesh out `docs/user_manual.md` with real instructions, examples, and screenshots.
- **Testing:** Introduce automated tests (unit, integration) for both backend and frontend modules.
