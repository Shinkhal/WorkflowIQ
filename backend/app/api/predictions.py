"""Opt-in operator API for a locally published prediction model."""

import os
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response

from aiml.predictive_monitoring.inference import MAX_EVENTS, load_model, predict_prefix
from backend.app.core.operator_access import OperatorCredentials, operator_token, require_operator
from backend.app.schemas.predictions import PredictionInfo, PrefixPrediction, PrefixRequest
from bigdata.quality.case_semantics import TERMINALS

router = APIRouter(prefix="/api/v1/predictions", tags=["predictions"])


def model_info(model: dict) -> PredictionInfo:
    return PredictionInfo(
        trained_at=model["trained_at"],
        activities=model["activities"],
        decision_activities=list(TERMINALS),
        max_events=MAX_EVENTS,
        next_activity_model=model["next_activity"]["name"],
        remaining_tat_model=model["remaining_tat"]["name"],
        next_activity_holdout=model["next_activity"]["holdout"],
        remaining_tat_holdout=model["remaining_tat"]["holdout"],
    )


def authorized_model(response: Response, credentials: OperatorCredentials) -> dict:
    response.headers["Cache-Control"] = "no-store"
    directory = os.getenv("WORKFLOWIQ_PREDICTION_MODEL_DIR")
    try:
        token = operator_token()
    except ValueError:
        raise HTTPException(status_code=503, detail="Predictions are not configured.") from None
    require_operator(credentials, token)
    if not directory:
        raise HTTPException(status_code=503, detail="Predictions are not configured.")
    try:
        path = Path(directory).resolve() / "model.json"
        stat = path.stat()
        model = load_model(path, stat.st_mtime_ns, stat.st_size)
        model_info(model)
    except (OSError, ValueError, KeyError, TypeError):
        raise HTTPException(status_code=503, detail="The prediction model is unavailable.") from None
    return model


Model = Annotated[dict, Depends(authorized_model)]


@router.get("/model", response_model=PredictionInfo)
def model_metadata(model: Model) -> PredictionInfo:
    return model_info(model)


@router.post("/prefix", response_model=PrefixPrediction)
def prediction(request: PrefixRequest, model: Model) -> PrefixPrediction:
    try:
        return PrefixPrediction(**predict_prefix(
            model, [(event.activity, event.timestamp) for event in request.events],
        ))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
