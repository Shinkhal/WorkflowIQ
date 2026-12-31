"use client";

import { useEffect, useState, type FormEvent } from "react";
import { Activity, Clock3, Plus, X } from "lucide-react";

import { Button } from "@/components/ui/button";
import { SectionCard } from "@/components/ui/card";
import { PageHeader } from "@/components/ui/page-header";
import { ErrorPanel, LoadingPanel } from "@/components/ui/states";
import { StatCard } from "@/components/ui/stat-card";
import { ApiError, fetchPrediction, toApiError } from "@/lib/api";
import { formatHours, formatNumber, formatPercent } from "@/lib/format";

type ActivityScores = { accuracy: number; macro_f1: number };
type TurnaroundScores = { mae_hours: number; rmse_hours: number };
type Holdout<T> = { prefixes: number; baseline: T; selected: T };
type ModelInfo = {
  activities: string[];
  decision_activities: string[];
  max_events: number;
  next_activity_holdout: Holdout<ActivityScores>;
  remaining_tat_holdout: Holdout<TurnaroundScores>;
};
type Prediction = { next_activity: string; remaining_tat_hours: number };
type EventRow = { id: number; activity: string; elapsed: string };

const START = "A_Create Application";
const SAMPLE_DATE = Date.UTC(2000, 0, 1);

function displayActivity(value: string): string {
  return value.replace(/^[AOW]_/, "").replaceAll("_", " ");
}

export function PredictionsView() {
  const [model, setModel] = useState<ModelInfo>();
  const [configurationError, setConfigurationError] = useState<ApiError>();
  const [requestError, setRequestError] = useState<ApiError>();
  const [loading, setLoading] = useState(false);
  const [reload, setReload] = useState(0);
  const [rows, setRows] = useState<EventRow[]>([{ id: 0, activity: START, elapsed: "0" }]);
  const [nextId, setNextId] = useState(1);
  const [result, setResult] = useState<Prediction>();

  useEffect(() => {
    const controller = new AbortController();
    fetchPrediction<ModelInfo>("model", { signal: controller.signal })
      .then((info) => { if (!controller.signal.aborted) setModel(info); })
      .catch((error: unknown) => {
        if (!controller.signal.aborted) setConfigurationError(toApiError(error));
      });
    return () => controller.abort();
  }, [reload]);

  const choices = model?.activities.filter(
    (activity) => activity !== START && !model.decision_activities.includes(activity),
  ) ?? [];

  function updateRows(next: EventRow[]) {
    setRows(next);
    setResult(undefined);
    setRequestError(undefined);
  }

  async function predict(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const hours = rows.map((row) => Number(row.elapsed));
    if (hours.some((value, index) => (
      !Number.isFinite(value) || value < 0 || (index > 0 && value < hours[index - 1])
    ))) {
      setRequestError(new ApiError("Enter elapsed hours in observation order.", 422));
      return;
    }

    setRequestError(undefined);
    setResult(undefined);
    setLoading(true);
    try {
      const events = rows.map(({ activity }, index) => ({
        activity,
        timestamp: new Date(SAMPLE_DATE + hours[index] * 3_600_000).toISOString(),
      }));
      setResult(await fetchPrediction<Prediction>("prefix", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ events }),
      }));
    } catch (error) {
      setRequestError(toApiError(error));
    } finally {
      setLoading(false);
    }
  }

  return (
    <>
      <PageHeader
        title="Predictions"
        description="Estimate the next recorded activity and the time remaining to a verified decision."
      />
      {configurationError && <ErrorPanel
        error={configurationError}
        title="Prediction model unavailable"
        onRetry={() => { setConfigurationError(undefined); setReload((count) => count + 1); }}
      />}
      {!model && !configurationError && <LoadingPanel rows={4} />}
      {model && (
        <div className="space-y-6">
          <SectionCard
            title="Observed events"
            description="Enter activities in the order they were observed. Use hours since application creation, including equal values for events with the same timestamp."
          >
            <form onSubmit={predict} className="space-y-4">
              <fieldset disabled={loading} className="min-w-0 space-y-3">
                {rows.map((row, index) => (
                  <div key={row.id} className="grid grid-cols-[1fr_auto] items-end gap-2 sm:grid-cols-[1fr_9rem_auto]">
                    <label className="col-span-2 text-sm font-medium text-slate-700 sm:col-span-1">
                      Activity {index + 1}
                      <select
                        className="mt-1 block w-full min-w-0 rounded-lg border border-slate-300 bg-white px-3 py-2"
                        value={row.activity}
                        disabled={index === 0}
                        onChange={(event) => updateRows(rows.map((item) => item.id === row.id
                          ? { ...item, activity: event.target.value } : item))}
                      >
                        {index === 0 ? <option value={START}>{displayActivity(START)}</option>
                          : choices.map((activity) => (
                            <option key={activity} value={activity}>{activity}</option>
                          ))}
                      </select>
                    </label>
                    <label className="text-sm font-medium text-slate-700">
                      Elapsed hours
                      <input
                        className="mt-1 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2"
                        type="number"
                        required
                        min="0"
                        max="1000000"
                        step="any"
                        value={row.elapsed}
                        readOnly={index === 0}
                        onChange={(event) => updateRows(rows.map((item) => item.id === row.id
                          ? { ...item, elapsed: event.target.value } : item))}
                      />
                    </label>
                    {index > 0 && <Button type="button" variant="secondary"
                      aria-label={`Remove activity ${index + 1}`}
                      onClick={() => updateRows(rows.filter(({ id }) => id !== row.id))}
                    >
                      <X className="size-4" aria-hidden="true" />
                    </Button>}
                  </div>
                ))}
              </fieldset>
              <div className="flex flex-wrap gap-2">
                <Button type="button" variant="secondary"
                  disabled={loading || rows.length >= model.max_events || choices.length === 0}
                  onClick={() => {
                    updateRows([...rows, { id: nextId, activity: choices[0], elapsed: rows[rows.length - 1].elapsed }]);
                    setNextId(nextId + 1);
                  }}
                >
                  <Plus className="size-4" aria-hidden="true" /> Add activity
                </Button>
                <Button type="submit" disabled={loading}>{loading ? "Estimating…" : "Predict"}</Button>
              </div>
            </form>
            {requestError && <div className="mt-4"><ErrorPanel error={requestError} /></div>}
          </SectionCard>
          {result && (
            <section aria-live="polite" aria-label="Prediction results" className="grid gap-3 sm:grid-cols-2">
              <StatCard label="Predicted next activity" value={displayActivity(result.next_activity)}
                hint={result.next_activity} icon={<Activity className="size-4" aria-hidden="true" />} tone="indigo" />
              <StatCard label="Estimated time to decision" value={formatHours(result.remaining_tat_hours, 1)}
                hint="Model estimate from the last observed event" icon={<Clock3 className="size-4" aria-hidden="true" />} tone="sky" />
            </section>
          )}
          <SectionCard title="Held-out performance"
            description="Evaluation uses later cases from the historical BPI 2017 snapshot. Estimates support workflow planning only."
          >
            <dl className="grid gap-4 text-sm sm:grid-cols-2">
              <div>
                <dt className="font-semibold text-slate-900">Next activity · accuracy</dt>
                <dd className="mt-1 text-slate-700">
                  {formatPercent(model.next_activity_holdout.selected.accuracy * 100, 1)}
                  {" · baseline "}{formatPercent(model.next_activity_holdout.baseline.accuracy * 100, 1)}
                  {" · "}{formatNumber(model.next_activity_holdout.prefixes)} prefixes
                </dd>
              </div>
              <div>
                <dt className="font-semibold text-slate-900">Time to decision · mean absolute error</dt>
                <dd className="mt-1 text-slate-700">
                  {formatHours(model.remaining_tat_holdout.selected.mae_hours, 1)}
                  {" · baseline "}{formatHours(model.remaining_tat_holdout.baseline.mae_hours, 1)}
                  {" · "}{formatNumber(model.remaining_tat_holdout.prefixes)} prefixes
                </dd>
              </div>
            </dl>
          </SectionCard>
        </div>
      )}
    </>
  );
}
