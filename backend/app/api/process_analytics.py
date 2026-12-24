"""Read-only internal API for approved process-mining reports."""

import secrets
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import ValidationError

from backend.app.core.analytics import AnalyticsSettings
from backend.app.repositories.process_reports import InvalidReport, ReportBundle, UnknownRun
from backend.app.schemas.analytics import (
    ActivityRow,
    AggregatePage,
    AnalyticsSummary,
    BottleneckRow,
    ConformanceOutcomeRow,
    ConformanceSummary,
    DiscoverySummary,
    ModelSummary,
    ResourceActivityRow,
    RunList,
)

router = APIRouter(prefix="/api/v1/process-mining", tags=["process mining"])
bearer = HTTPBearer(auto_error=False)
MINIMUM_CASE_SUPPORT = 10


def authorized_settings(
    response: Response,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> AnalyticsSettings:
    response.headers["Cache-Control"] = "no-store"
    try:
        settings = AnalyticsSettings.from_env()
    except (ValueError, OSError, RuntimeError):
        raise HTTPException(status_code=503, detail="Analytics is not configured") from None
    if credentials is None or not secrets.compare_digest(
        credentials.credentials.encode("utf-8"), settings.token.encode("utf-8")
    ):
        raise HTTPException(
            status_code=401, detail="Invalid analytics credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return settings


Settings = Annotated[AnalyticsSettings, Depends(authorized_settings)]


def approved_bundle(run_id: str, settings: Settings) -> ReportBundle:
    try:
        return ReportBundle(settings, run_id)
    except UnknownRun:
        raise HTTPException(status_code=404, detail="Unknown run") from None
    except InvalidReport:
        raise HTTPException(status_code=409, detail="Published report is invalid") from None


Bundle = Annotated[ReportBundle, Depends(approved_bundle)]
Offset = Annotated[int, Query(ge=0)]
Limit = Annotated[int, Query(ge=1, le=100)]


@router.get("/runs", response_model=RunList)
def runs(settings: Settings) -> RunList:
    """List operator-approved IDs, not arbitrary filesystem directories."""
    return RunList(run_ids=sorted(settings.run_ids))


@router.get("/runs/{run_id}/summary", response_model=AnalyticsSummary)
def summary(bundle: Bundle) -> AnalyticsSummary:
    try:
        discovery = DiscoverySummary.model_validate(bundle.json("discovery_summary.json"))
        model = ModelSummary.model_validate(bundle.json("models/model_summary.json"))
        replay = ConformanceSummary.model_validate(
            bundle.json("conformance/conformance_summary.json")
        )
        if (
            discovery.total_events - discovery.total_cases != discovery.total_transitions
            or model.training_cases + model.test_cases + model.excluded_crossing_cases
            != model.eligible_completed_cases
            or replay.evaluated_cases != model.test_cases
            or replay.fitting_cases + replay.non_fitting_cases != replay.evaluated_cases
            or replay.cutoff_utc != model.cutoff_utc
        ):
            raise InvalidReport("Report totals disagree")
        return AnalyticsSummary(
            **bundle.metadata.model_dump(), discovery=discovery, model=model, conformance=replay
        )
    except (InvalidReport, ValidationError):
        raise HTTPException(status_code=409, detail="Published report is invalid") from None


def _page(bundle, name, row_type, support_field, scope, offset, limit):
    try:
        rows = [row_type.model_validate(row) for row in bundle.csv(name)]
        # Filter before pagination; totals count only visible rows.
        visible = [row for row in rows if getattr(row, support_field) >= MINIMUM_CASE_SUPPORT]
        return AggregatePage[row_type](
            **bundle.metadata.model_dump(), metric_scope=scope,
            minimum_case_support=MINIMUM_CASE_SUPPORT,
            offset=offset, limit=limit, total=len(visible), items=visible[offset:offset + limit],
        )
    except (InvalidReport, ValidationError):
        raise HTTPException(status_code=409, detail="Published report is invalid") from None


@router.get("/runs/{run_id}/activities", response_model=AggregatePage[ActivityRow])
def activities(bundle: Bundle, offset: Offset = 0, limit: Limit = 50):
    return _page(bundle, "activity_statistics.csv", ActivityRow, "case_count",
                 "retrospective_full_log", offset, limit)


@router.get("/runs/{run_id}/bottlenecks", response_model=AggregatePage[BottleneckRow])
def bottlenecks(bundle: Bundle, offset: Offset = 0, limit: Limit = 50):
    return _page(bundle, "bottleneck_candidates.csv", BottleneckRow, "case_count",
                 "retrospective_full_log", offset, limit)


@router.get("/runs/{run_id}/resource-summary", response_model=AggregatePage[ResourceActivityRow])
def resource_summary(bundle: Bundle, offset: Offset = 0, limit: Limit = 50):
    return _page(bundle, "activity_resources.csv", ResourceActivityRow, "unique_cases",
                 "retrospective_full_log", offset, limit)


@router.get("/runs/{run_id}/conformance", response_model=AggregatePage[ConformanceOutcomeRow])
def conformance(bundle: Bundle, offset: Offset = 0, limit: Limit = 50):
    return _page(bundle, "conformance/conformance_by_outcome.csv", ConformanceOutcomeRow,
                 "total_cases", "chronological_test", offset, limit)
