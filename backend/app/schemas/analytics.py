"""Public response models: only explicit aggregate fields are exposed."""

from typing import Annotated, Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field

Count = Annotated[int, Field(ge=0)]
Nonnegative = Annotated[float, Field(ge=0)]
Fraction = Annotated[float, Field(ge=0, le=1)]
Percentage = Annotated[float, Field(ge=0, le=100)]


class AggregateModel(BaseModel):
    model_config = ConfigDict(strict=True, extra="ignore", allow_inf_nan=False)


class RunList(AggregateModel):
    run_ids: list[str]


class RunMetadata(AggregateModel):
    run_id: str
    report_contract_version: Literal["1.0"]
    generated_at_utc: str


class DiscoverySummary(AggregateModel):
    total_events: Count
    total_cases: Count
    unique_activities: Count
    unique_lifecycle_transitions: Count
    unique_variants: Count
    unique_transitions: Count
    total_transitions: Count
    average_events_per_case: Nonnegative


class ModelSummary(AggregateModel):
    cutoff_utc: str
    algorithm: str
    activity_projection: Literal["A_*"]
    noise_threshold: Fraction
    eligible_completed_cases: Count
    training_cases: Count
    test_cases: Count
    excluded_crossing_cases: Count
    excluded_open_cases: Count
    training_events: Count
    petri_net_places: Count
    petri_net_transitions: Count
    petri_net_arcs: Count
    visible_transitions: Count
    silent_transitions: Count


class ConformanceSummary(AggregateModel):
    evaluated_cases: Count
    fitting_cases: Count
    non_fitting_cases: Count
    fitting_cases_pct: Percentage
    average_trace_fitness: Fraction
    log_fitness: Fraction
    precision: Fraction
    total_missing_tokens: Count
    total_remaining_tokens: Count
    total_consumed_tokens: Count
    total_produced_tokens: Count
    cases_without_a_complete: Count
    evaluation_split: Literal["chronological_test"]
    cutoff_utc: str
    activity_projection: Literal["A_*"]


class AnalyticsSummary(RunMetadata):
    discovery: DiscoverySummary
    model: ModelSummary
    conformance: ConformanceSummary


class ActivityRow(AggregateModel):
    activity: str
    event_count: Count
    case_count: Count


class BottleneckRow(AggregateModel):
    activity: str
    next_activity: str
    frequency: Count
    case_count: Count
    mean_hours: Nonnegative
    median_hours: Nonnegative
    p90_hours: Nonnegative
    max_hours: Nonnegative
    aggregate_elapsed_hours: Nonnegative
    median_delay_rank: Count
    p90_delay_rank: Count


class ResourceActivityRow(AggregateModel):
    activity: str
    event_count: Count
    assigned_events: Count
    unique_resources: Count
    unique_cases: Count


class ConformanceOutcomeRow(AggregateModel):
    terminal_activity: str
    total_cases: Count
    fitting_cases: Count
    average_fitness: Fraction
    fitting_rate_pct: Percentage


Row = TypeVar("Row", bound=AggregateModel)


class AggregatePage(RunMetadata, Generic[Row]):
    metric_scope: Literal[
        "retrospective_full_log", "decision_bounded_cohorts", "chronological_test"
    ]
    minimum_case_support: Count
    offset: Count
    limit: Count
    total: Count
    items: list[Row]


class VariantRow(AggregateModel):
    variant: str
    case_count: Count
    percentage: Percentage
    activity_count: Count


class TransitionRow(AggregateModel):
    activity: str
    next_activity: str
    frequency: Count
    case_count: Count
    mean_hours: Nonnegative
    median_hours: Nonnegative
    p90_hours: Nonnegative
    max_hours: Nonnegative


class LifecycleRow(AggregateModel):
    activity: str
    lifecycle: str | None
    event_count: Count
    case_count: Count


class RepeatRow(AggregateModel):
    activity: str
    affected_cases: Count
    total_occurrences: Count
    repeated_cases: Count
    extra_occurrences: Count
    max_occurrences: Count
    repeat_rate_pct: Percentage


class ImpactRow(AggregateModel):
    feature: str
    cohort: str
    total_cases: Count
    completed_cases: Count
    open_cases: Count
    tat_observations: Count
    mean_tat_days: Nonnegative | None
    median_tat_days: Nonnegative | None
    p90_tat_days: Nonnegative | None
    cancelled_cases: Count
    denied_cases: Count
    pending_cases: Count
    cancellation_rate_pct: Percentage | None


class OutcomeImpactRow(AggregateModel):
    feature: str
    cohort: str
    case_status: str
    case_count: Count
    mean_tat_hours: Nonnegative | None
    median_tat_hours: Nonnegative | None
    p90_tat_hours: Nonnegative | None


class HandoffRow(AggregateModel):
    activity: str
    next_activity: str
    comparable_transitions: Count
    handoff_count: Count
    comparable_cases: Count
    handoff_cases: Count
    handoff_rate_pct: Percentage


class DeviationRow(AggregateModel):
    terminal_activity: str
    variant: str
    case_count: Count
    mean_fitness: Fraction
    missing_tokens: Count
    remaining_tokens: Count


class VisualList(RunMetadata):
    visual_ids: list[str]


class ReportMetadata(RunMetadata):
    output_file_count: Count
    visual_ids: list[str]
    minimum_case_support: Count
