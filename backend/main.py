from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.evaluate import router as evaluate_router
from backend.api.eventlog import router as eventlog_router
from backend.api.filter_rule import router as filter_rule_router

app = FastAPI(title="LTL Backend")

# Enable CORS for local frontend ports
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers
app.include_router(eventlog_router)
app.include_router(evaluate_router)
app.include_router(filter_rule_router)


@app.get("/")
def root():
    return {"service": "ltl-backend"}
