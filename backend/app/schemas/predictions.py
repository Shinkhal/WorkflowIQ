"""Requests and responses for internal prefix-based prediction."""

from typing import Annotated

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints

from aiml.predictive_monitoring.inference import MAX_EVENTS

Activity = Annotated[str, StringConstraints(min_length=1, max_length=128)]
Score = Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]
Hours = Annotated[float, Field(ge=0, allow_inf_nan=False)]


class ObservedEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    activity: Activity
    timestamp: AwareDatetime


class PrefixRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    events: list[ObservedEvent] = Field(min_length=1, max_length=MAX_EVENTS)


class PrefixPrediction(BaseModel):
    next_activity: Activity
    remaining_tat_hours: Hours


class ActivityScores(BaseModel):
    accuracy: Score
    macro_f1: Score


class TurnaroundScores(BaseModel):
    mae_hours: Hours
    rmse_hours: Hours


class ActivityEvaluation(BaseModel):
    prefixes: int = Field(ge=1)
    baseline: ActivityScores
    selected: ActivityScores


class TurnaroundEvaluation(BaseModel):
    prefixes: int = Field(ge=1)
    baseline: TurnaroundScores
    selected: TurnaroundScores


class PredictionInfo(BaseModel):
    trained_at: AwareDatetime
    activities: list[Activity]
    decision_activities: list[Activity]
    max_events: int
    next_activity_model: str
    remaining_tat_model: str
    next_activity_holdout: ActivityEvaluation
    remaining_tat_holdout: TurnaroundEvaluation
