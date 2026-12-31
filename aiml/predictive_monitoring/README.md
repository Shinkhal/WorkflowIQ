# Predictive monitoring

Estimate the next recorded activity and hours to a verified decision from an
ordered prefix of observed loan events. These estimates support workflow
planning. Keep lending decisions outside this workflow.

## Train and evaluate

From the repository root with the existing Python environment:

```bash
python -m pip install -r requirements/prediction.txt
python -m aiml.training.train_predictions \
  --snapshot data/processed/curated-v1-batch-001 \
  --output artifacts/models/aiml2-bpi2017
```

Supply a new output directory for each run. The trainer builds prefixes from the
curated snapshot and groups cases by their first observation time. It reserves
approximately 70% for training, 15% for validation and 15% for testing. Cases
starting at the same timestamp stay in one split. A target in training or
validation must become observable before the next split starts. The global
most-frequent next activity and median remaining hours provide the baselines.
Validation macro F1 and mean absolute error select tree depth or the baseline.
The test set provides the final comparison.

| Output | Purpose |
|---|---|
| `model.json` | Versioned prediction trees or baseline values and aggregate held-out metrics |
| `evaluation.json` | Input checksums, dates, case counts, maturity exclusions, and scores by prefix length and outcome |
| `case_splits.parquet` | Restricted case membership for reproducibility. Keep this file local. |

## Serve a model

Set `WORKFLOWIQ_PREDICTION_MODEL_DIR` to the chosen bundle directory in the
FastAPI process environment and use the same operator token as the dashboard.
Open **Predictions** in the frontend. The backend loads the model for inference
without scikit-learn.

Use bearer authentication for `GET /api/v1/predictions/model` and
`POST /api/v1/predictions/prefix`. Submit observations in order with
timezone-aware timestamps, starting at application creation. An example request:

```json
{
  "events": [
    {"activity": "A_Create Application", "timestamp": "2016-01-01T09:00:00Z"},
    {"activity": "A_Complete", "timestamp": "2016-01-01T14:00:00Z"}
  ]
}
```

The response contains `next_activity` and `remaining_tat_hours`. Cases with a
decision already in the submitted prefix are rejected. Remaining-time evaluation
uses completed cases with a verified decision, so errors measured on that set
describe those historical cases.
