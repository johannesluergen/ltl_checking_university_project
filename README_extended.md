# Frontend Setup (Vue 3 + Vite)

This section describes how to set up and run the **Vue 3 frontend** for the LTL Conformance Checking project.  
The frontend provides the graphical interface for uploading logs, composing LTL rules, and viewing conformance results.

---

## 💻 Setup Instructions

### 1. Install dependencies
```bash
cd frontend
npm install
# or
pnpm install
```

### 2. Run the development server
```bash
npm run dev
```
The frontend runs on  
👉 **http://127.0.0.1:5173**

### 3. Build for production
```bash
npm run build
```
The built files are located in `frontend/dist/` and can be served via Nginx, Docker, or the backend.

### 4. Environment Configuration
Create a `.env` file in the `frontend/` directory with the backend URL:
```
VITE_API_BASE_URL=http://127.0.0.1:8000/api
```
All Axios requests automatically use this base URL.

---

## 🧩 Updated Project Structure
```
ltl/
├── backend/
│   ├── app/
│   │   ├── main.py          # FastAPI entry point
│   │   ├── api/             # API route files (eventlog, rules, etc.)
│   │   └── services/        # LTL evaluation & PM4Py logic
│   ├── requirements.txt
│   └── Dockerfile
│
├── frontend/
│   ├── src/
│   │   ├── api/ltl.ts       # Axios API client
│   │   ├── stores/          # Pinia state management
│   │   ├── components/      # Dropzone, RuleBuilder, TraceViewer
│   │   ├── pages/           # Upload.vue, Rules.vue, Results.vue
│   │   └── main.ts          # Vue entry point
│   ├── public/
│   ├── package.json
│   ├── vite.config.ts
│   └── Dockerfile
│
├── docs/
│   ├── index.md
│   └── user_manual.md
│
├── uploads/                 # Temporary event log storage
├── docker-compose.yml       # Local full-stack setup
├── .gitignore
└── README.md
```

---

## 🧪 Frontend Notes
- Framework: **Vue 3 (Vite + TypeScript)**
- State: **Pinia**
- HTTP: **Axios**
- UI: **Naive UI**
- Drag & Drop: **vue-draggable-next**
- Testing: **Vitest**
