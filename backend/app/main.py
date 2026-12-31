from fastapi import FastAPI

from backend.app.api.predictions import router as predictions_router
from backend.app.api.process_analytics import router as analytics_router

app = FastAPI(title="WorkflowIQ", version="0.1.0")
app.include_router(analytics_router)
app.include_router(predictions_router)


@app.get("/health", tags=["system"])
def health() -> dict[str, str]:
    return {"status": "ok", "service": "workflowiq-api"}
