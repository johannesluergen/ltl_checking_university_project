# LTL Conformance Checking

A prototype platform for evaluating Linear Temporal Logic (LTL) rules on process-mining event logs. The stack currently consists of:

- **FastAPI** backend that accepts `.xes` and `.csv` event log uploads and exposes several endpoints.
- **Vue 3 + Vite** frontend scaffold that provides a placeholder UI for uploading logs and navigating a set of (future) features.

The project is under active development, hence several components are still stubs or placeholders.

---

## Project Structure

```
ltl/
├── .dockerignore                # Docker build ignore rules
├── .gitattributes               # Force LF for Husky scripts (cross-platform safety)
├── .gitignore                   # Git ignore rules
├── .flake8                      # Backend linting rules
├── pyproject.toml               # Black + isort config for backend
├── README.md                    # This document
├── docker-compose.yml           # Docker Compose config (frontend + backend)
├── docker-stack.yml             # Docker Swarm stack config
├── docs/
│   ├── images/
│   └── user_manual.md           # Draft user documentation
├── backend/
│   ├── Dockerfile               # Backend container image
│   ├── api/
│   │   ├── eventlog.py          # Event log upload, mapping, and preview endpoints
│   │   ├── evaluate.py          # Evaluate endpoint (filtering functionality)
│   │   └── filter_rule.py       # filter rule endpoints, overview, getting and setting
│   ├── services/
│   │   ├── __init__.py          # Placeholder for future LTL evaluation logic
│   │   ├── globalstate.py       # stores relevant globally needed and shared data
│   │   ├── filter_rule_structure.py   # defines Filter_Rule class
│   │   └── pm4py_lookup.py      # stores PM4PY lookup table
│   ├── __init__.py              # Marks backend as a Python package
│   ├── main.py                  # FastAPI entry point
│   └── requirements.txt         # Backend Python dependencies
├── frontend/
│   ├── .editorconfig            # Frontend editor settings
│   ├── Dockerfile               # Frontend build + nginx image
│   ├── .prettierrc.json         # Frontend formatting rules
│   ├── eslint.config.js         # ESLint flat configuration
│   ├── index.html               # Vite dev entrypoint
│   ├── package.json
│   ├── package-lock.json
│   ├── public/
│   │   └── index.html
│   ├── src/
│   │   ├── App.vue
│   │   ├── assets/
│   │   │   ├── images/           # User manual screenshots
│   │   │   └── user_manual.md    # User manual content
│   │   ├── main.js
│   │   ├── router/
│   │   │   └── index.js
│   │   ├── components/
│   │   │   ├── AppGuide.vue
│   │   │   ├── AppHeader.vue
│   │   │   ├── AppSidebar.vue
│   │   │   ├── AppVariants.vue
│   │   │   ├── AppVisualization.vue
│   │   │   ├── MapColumns.vue
│   │   │   ├── SwitchButton.vue
│   │   │   ├── TraceViewer.vue
│   │   │   └── UploadWindow.vue
│   │   ├── utils/
│   │   │   └── api.js            # API base URL + request helper
│   │   └── views/
│   │       ├── MainView.vue
│   │       └── UploadView.vue
│   └── vite.config.js
├── nginx/
│   └── default.conf             # Nginx SPA + /api proxy config
├── testing/
│   └──test_files                # some event log files for testing
│   └──integration_tests         # some integration tests of our API
│   └──performance_tests         # some performance testing of our API
├── uploads/                     # Runtime storage for uploaded and mapped event logs
├── .husky/                      # Git hooks (run pre-commit lint and commit-msg checks)
│   ├── pre-commit
│   └── commit-msg
└── .venv/                        # Virtual environment (ignored)
```

---

## System Requirements

Any user or developer of this project needs to have [**Python**](https://www.python.org/downloads/)
and [**Node.js**](https://nodejs.org/en/download) installed on his system.

In addition, developers might need to run 
```bash
npx husky install
```
anywhere inside the git repo in order to update `git config core.hooksPath`, which must not be empty and
instead point to `.husky/_`, so that certain pre-commit tasks can run which ensure code quality attributes
(for more details go to [***linting***](#linting)).

All of the following assumes the current working directory is `ltl` (the project's root directory).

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
   # git bash (UNIX style console) on Windows
   source .venv/Scripts/activate
   ```
2. Install dependencies:
   ```bash
   pip install -r backend/requirements.txt
   ```

### Running the Server

```bash
python -m uvicorn backend.main:app
#or for developers so no manual restart of server necessary when files change
python -m uvicorn backend.main:app --reload
```

The API will be available at **http://127.0.0.1:8000**.

---

### Linting

This project employs automatic linting and formatting via Husky pre-commit hooks to run backend (py_compile, Black, isort, Flake8) and frontend (ESLint, Prettier) checks before each commit. 
Commit messages are validated to match `[type] message` with type one of: feat, fix, chore, docs, refactor, test.
<br>**Important:** One should have the venv activated before committing, because the pre-commit check requires dependencies that are installed in the venv.

---

### Testing

Inside activated venv, running
```bash
python -m pytest testing/integration_tests
# or, for more detailed output:
python -m pytest testing/integration_tests -v -s

# for certain performance measures, run the following (will take a bit longer)
python -m pytest testing/performance_tests -v -s
# for more assessment performance tests (take roughly 4 minutes!) run
python -m pytest testing/assessment_performance_tests -v -s
```
will run currently available automated tests with FastAPI's TestClient, which simulates a running HTTP server (no need for uvicorn here).

---

## Deployment (Docker)

### Compose

```bash
docker compose up --build
```

Frontend: **http://localhost:8080**  
API: **http://localhost:8080/api** (nginx proxies to backend)

In Docker deployments uploads pass through Nginx; if large uploads fail with 413, ensure nginx sets client_max_body_size (e.g., 200m).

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
