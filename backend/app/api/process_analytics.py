"""Read-only internal API for approved process-mining reports."""

import secrets
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import ValidationError

from backend.app.core.analytics import AnalyticsSettings
from backend.app.repositories.process_reports import (
    VISUAL_REPORTS,
    InvalidReport,
    ReportBundle,
    UnknownRun,
)
from backend.app.repositories.safe_svg import sanitize_svg
from backend.app.schemas.analytics import (
    ActivityRow,
    AggregatePage,
    AnalyticsSummary,
    BottleneckRow,
    ConformanceOutcomeRow,
    ConformanceSummary,
    DeviationRow,
    DiscoverySummary,
    HandoffRow,
    ImpactRow,
    LifecycleRow,
    ModelSummary,
    OutcomeImpactRow,
    RepeatRow,
    ReportMetadata,
    ResourceActivityRow,
    RunList,
    TransitionRow,
    VariantRow,
    VisualList,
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


def _page(
    bundle, name, row_type, support_field, scope, offset, limit,
    *, predicate=None, sort_key=None, reverse=False, transform=None,
):
    try:
        # Validate every row, but keep only supported and filtered rows in memory.
        visible = []
        for data in bundle.csv(name):
            row = row_type.model_validate(data)
            if getattr(row, support_field) < MINIMUM_CASE_SUPPORT:
                continue
            if predicate is not None and not predicate(row):
                continue
            visible.append(transform(row) if transform is not None else row)
        if sort_key is not None:
            visible.sort(key=sort_key, reverse=reverse)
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


@router.get("/runs/{run_id}/variants", response_model=AggregatePage[VariantRow])
def variants(
    bundle: Bundle, offset: Offset = 0, limit: Limit = 50,
    activity: Annotated[str | None, Query(min_length=1, max_length=200)] = None,
    sort: Literal["report_order", "case_count_desc", "case_count_asc"] = "report_order",
):
    """Exact observed activity filter; rank only variants with sufficient case support."""
    return _page(
        bundle, "process_variants.csv", VariantRow, "case_count",
        "retrospective_full_log", offset, limit,
        predicate=lambda row: activity is None or activity in row.variant.split(" → "),
        sort_key=(lambda row: row.case_count) if sort != "report_order" else None,
        reverse=sort == "case_count_desc",
    )


@router.get("/runs/{run_id}/transitions", response_model=AggregatePage[TransitionRow])
def transitions(bundle: Bundle, offset: Offset = 0, limit: Limit = 50):
    return _page(bundle, "transition_statistics.csv", TransitionRow, "case_count",
                 "retrospective_full_log", offset, limit)


@router.get("/runs/{run_id}/lifecycle", response_model=AggregatePage[LifecycleRow])
def lifecycle(bundle: Bundle, offset: Offset = 0, limit: Limit = 50):
    return _page(bundle, "lifecycle_statistics.csv", LifecycleRow, "case_count",
                 "retrospective_full_log", offset, limit)


@router.get("/runs/{run_id}/rework", response_model=AggregatePage[RepeatRow])
def rework(
    bundle: Bundle, offset: Offset = 0, limit: Limit = 50,
    kind: Literal["application", "work_schedule"] = "application",
):
    name = "application_repeats.csv" if kind == "application" else "work_schedule_repeats.csv"
    return _page(
        bundle, name, RepeatRow, "affected_cases", "retrospective_full_log", offset, limit,
        predicate=lambda row: row.repeated_cases == 0
        or row.repeated_cases >= MINIMUM_CASE_SUPPORT,
    )


def _redact_small_impact_metrics(row: ImpactRow) -> ImpactRow:
    updates = {}
    if row.tat_observations < MINIMUM_CASE_SUPPORT:
        updates.update(mean_tat_days=None, median_tat_days=None, p90_tat_days=None)
    if row.completed_cases < MINIMUM_CASE_SUPPORT:
        updates["cancellation_rate_pct"] = None
    return row.model_copy(update=updates)


@router.get("/runs/{run_id}/impact", response_model=AggregatePage[ImpactRow])
def impact(
    bundle: Bundle, offset: Offset = 0, limit: Limit = 50,
    feature: Annotated[str | None, Query(min_length=1, max_length=100)] = None,
):
    return _page(
        bundle, "operational_impact.csv", ImpactRow, "total_cases",
        "decision_bounded_cohorts", offset, limit,
        predicate=lambda row: feature is None or row.feature == feature,
        transform=_redact_small_impact_metrics,
    )


@router.get("/runs/{run_id}/impact/by-outcome", response_model=AggregatePage[OutcomeImpactRow])
def impact_by_outcome(
    bundle: Bundle, offset: Offset = 0, limit: Limit = 50,
    feature: Annotated[str | None, Query(min_length=1, max_length=100)] = None,
):
    return _page(
        bundle, "impact_by_outcome.csv", OutcomeImpactRow, "case_count",
        "decision_bounded_cohorts", offset, limit,
        predicate=lambda row: feature is None or row.feature == feature,
    )


@router.get("/runs/{run_id}/resource-handoffs", response_model=AggregatePage[HandoffRow])
def resource_handoffs(bundle: Bundle, offset: Offset = 0, limit: Limit = 50):
    # Do not substitute transition counts for distinct-case support.
    return _page(
        bundle, "resource_handoffs.csv", HandoffRow, "comparable_cases",
        "retrospective_full_log", offset, limit,
        predicate=lambda row: row.handoff_cases == 0
        or row.handoff_cases >= MINIMUM_CASE_SUPPORT,
    )


@router.get("/runs/{run_id}/deviations", response_model=AggregatePage[DeviationRow])
def deviations(bundle: Bundle, offset: Offset = 0, limit: Limit = 50):
    return _page(bundle, "conformance/deviation_patterns.csv", DeviationRow, "case_count",
                 "chronological_test", offset, limit)


@router.get("/runs/{run_id}/metadata", response_model=ReportMetadata)
def metadata(bundle: Bundle) -> ReportMetadata:
    """Metadata only: this does not independently verify all underlying files."""
    return ReportMetadata(
        **bundle.metadata.model_dump(), output_file_count=len(bundle.inventory),
        visual_ids=sorted(VISUAL_REPORTS), minimum_case_support=MINIMUM_CASE_SUPPORT,
    )


@router.get("/runs/{run_id}/visuals", response_model=VisualList)
def visuals(bundle: Bundle) -> VisualList:
    return VisualList(**bundle.metadata.model_dump(), visual_ids=sorted(VISUAL_REPORTS))


@router.get(
    "/runs/{run_id}/visuals/{visual_id}",
    response_class=Response,
    responses={200: {"content": {"image/svg+xml": {}}}},
)
def visual(visual_id: str, bundle: Bundle) -> Response:
    name = VISUAL_REPORTS.get(visual_id)
    if name is None:
        raise HTTPException(status_code=404, detail="Unknown visual")
    try:
        payload = sanitize_svg(bundle.read(name))
    except InvalidReport:
        raise HTTPException(status_code=409, detail="Published report is invalid") from None
    return Response(
        content=payload, media_type="image/svg+xml",
        headers={
            "Cache-Control": "no-store",
            "Content-Security-Policy": "default-src 'none'; sandbox",
            "X-Content-Type-Options": "nosniff",
            "Content-Disposition": f'inline; filename="{visual_id}.svg"',
        },
    )
