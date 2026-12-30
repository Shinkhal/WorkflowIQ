export type MetricScope =
  | "retrospective_full_log"
  | "decision_bounded_cohorts"
  | "chronological_test";

export interface RunList {
  run_ids: string[];
}

export interface RunMetadata {
  run_id: string;
  report_contract_version: string;
  generated_at_utc: string;
}

export interface DiscoverySummary {
  total_events: number;
  total_cases: number;
  unique_activities: number;
  unique_lifecycle_transitions: number;
  unique_variants: number;
  unique_transitions: number;
  total_transitions: number;
  average_events_per_case: number;
}

export interface ModelSummary {
  cutoff_utc: string;
  algorithm: string;
  activity_projection: string;
  noise_threshold: number;
  eligible_completed_cases: number;
  training_cases: number;
  test_cases: number;
  excluded_crossing_cases: number;
  excluded_open_cases: number;
  training_events: number;
  petri_net_places: number;
  petri_net_transitions: number;
  petri_net_arcs: number;
  visible_transitions: number;
  silent_transitions: number;
}

export interface ConformanceSummary {
  evaluated_cases: number;
  fitting_cases: number;
  non_fitting_cases: number;
  fitting_cases_pct: number;
  average_trace_fitness: number;
  log_fitness: number;
  precision: number;
  total_missing_tokens: number;
  total_remaining_tokens: number;
  total_consumed_tokens: number;
  total_produced_tokens: number;
  cases_without_a_complete: number;
  evaluation_split: MetricScope;
  cutoff_utc: string;
  activity_projection: string;
}

export interface AnalyticsSummary extends RunMetadata {
  discovery: DiscoverySummary;
  model: ModelSummary;
  conformance: ConformanceSummary;
}

export interface AggregatePage<Row> extends RunMetadata {
  metric_scope: MetricScope;
  minimum_case_support: number;
  offset: number;
  limit: number;
  total: number;
  items: Row[];
}

export interface ActivityRow {
  activity: string;
  event_count: number;
  case_count: number;
}

export interface BottleneckRow {
  activity: string;
  next_activity: string;
  frequency: number;
  case_count: number;
  mean_hours: number;
  median_hours: number;
  p90_hours: number;
  max_hours: number;
  aggregate_elapsed_hours: number;
  median_delay_rank: number;
  p90_delay_rank: number;
}

export interface ResourceActivityRow {
  activity: string;
  event_count: number;
  assigned_events: number;
  unique_resources: number;
  unique_cases: number;
}

export interface ConformanceOutcomeRow {
  terminal_activity: string;
  total_cases: number;
  fitting_cases: number;
  average_fitness: number;
  fitting_rate_pct: number;
}

export interface VariantRow {
  variant: string;
  case_count: number;
  percentage: number;
  activity_count: number;
}

export interface TransitionRow {
  activity: string;
  next_activity: string;
  frequency: number;
  case_count: number;
  mean_hours: number;
  median_hours: number;
  p90_hours: number;
  max_hours: number;
}

export interface LifecycleRow {
  activity: string;
  lifecycle: string | null;
  event_count: number;
  case_count: number;
}

export interface RepeatRow {
  activity: string;
  affected_cases: number;
  total_occurrences: number;
  repeated_cases: number;
  extra_occurrences: number;
  max_occurrences: number;
  repeat_rate_pct: number;
}

export interface ImpactRow {
  feature: string;
  cohort: string;
  total_cases: number;
  completed_cases: number;
  open_cases: number;
  tat_observations: number;
  mean_tat_days: number | null;
  median_tat_days: number | null;
  p90_tat_days: number | null;
  cancelled_cases: number;
  denied_cases: number;
  pending_cases: number;
  cancellation_rate_pct: number | null;
}

export interface OutcomeImpactRow {
  feature: string;
  cohort: string;
  case_status: string;
  case_count: number;
  mean_tat_hours: number | null;
  median_tat_hours: number | null;
  p90_tat_hours: number | null;
}

export interface HandoffRow {
  activity: string;
  next_activity: string;
  comparable_transitions: number;
  handoff_count: number;
  comparable_cases: number;
  handoff_cases: number;
  handoff_rate_pct: number;
}

export interface DeviationRow {
  terminal_activity: string;
  variant: string;
  case_count: number;
  mean_fitness: number;
  missing_tokens: number;
  remaining_tokens: number;
}

export interface VisualList extends RunMetadata {
  visual_ids: string[];
}

export interface ReportMetadata extends RunMetadata {
  output_file_count: number;
  visual_ids: string[];
  minimum_case_support: number;
}
