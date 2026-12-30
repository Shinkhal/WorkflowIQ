import type { MetricScope } from "@/lib/types";

export interface ScopeCopy {
  label: string;
  description: string;
  className: string;
  dotClassName: string;
}

export const scopeCopy: Record<MetricScope, ScopeCopy> = {
  retrospective_full_log: {
    label: "Retrospective full log",
    description:
      "Computed from the complete historical event log, including events after the decision endpoint. This describes observed history, not a prediction.",
    className: "border-indigo-200 bg-indigo-50/70 text-indigo-900",
    dotClassName: "bg-indigo-500",
  },
  decision_bounded_cohorts: {
    label: "Decision-bounded cohorts",
    description:
      "Uses events observed only up to the decision endpoint and groups historical cases by features. Associations are observational, not causal effects.",
    className: "border-sky-200 bg-sky-50/70 text-sky-900",
    dotClassName: "bg-sky-500",
  },
  chronological_test: {
    label: "Chronological holdout",
    description:
      "Evaluates a model trained on earlier cases against completed cases that start at or after the recorded cutoff. This is not a future-accuracy guarantee.",
    className: "border-emerald-200 bg-emerald-50/70 text-emerald-900",
    dotClassName: "bg-emerald-500",
  },
};

export interface VisualMeta {
  label: string;
  shortLabel: string;
  description: string;
  group: "discovery" | "model";
}

export const visualCatalog: Record<string, VisualMeta> = {
  "frequency-dfg": {
    label: "Frequency directly-follows map",
    shortLabel: "Frequency DFG",
    description:
      "Observed transition counts across the retrospective full event log.",
    group: "discovery",
  },
  "performance-dfg": {
    label: "Performance directly-follows map",
    shortLabel: "Performance DFG",
    description:
      "Observed elapsed durations between directly-following activities across the retrospective full log.",
    group: "discovery",
  },
  "application-dfg": {
    label: "Application-state DFG",
    shortLabel: "Application DFG",
    description:
      "Application-state projection of observed directly-follows transitions.",
    group: "discovery",
  },
  "lifecycle-dfg": {
    label: "Lifecycle DFG",
    shortLabel: "Lifecycle DFG",
    description:
      "Directly-follows transitions with lifecycle detail across recorded events.",
    group: "discovery",
  },
  "application-bpmn": {
    label: "Application-state BPMN",
    shortLabel: "BPMN",
    description:
      "BPMN export of the Inductive Miner application-state process model.",
    group: "model",
  },
  "application-petri-net": {
    label: "Application-state Petri net",
    shortLabel: "Petri net",
    description:
      "Petri net of the application-state model learned from training cases only.",
    group: "model",
  },
  "application-process-tree": {
    label: "Application-state process tree",
    shortLabel: "Process tree",
    description:
      "Process tree representation of the application-state model.",
    group: "model",
  },
};

export const dfgVisualIds = [
  "frequency-dfg",
  "performance-dfg",
  "application-dfg",
  "lifecycle-dfg",
] as const;

export const modelVisualIds = [
  "application-bpmn",
  "application-petri-net",
  "application-process-tree",
] as const;

export function visualLabel(id: string): string {
  return visualCatalog[id]?.shortLabel ?? id;
}
