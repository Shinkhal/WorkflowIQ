# WorkflowIQ eight-week roadmap

WorkflowIQ analyzes the loan application workflow in BPI Challenge 2017. Start with the [team assignments](TEAM_TASKS.md), which name each owner, their first task, and the handoff expected at each milestone.

| Week | Deliverable | Lead owners | Exit criteria |
|---|---|---|---|
| 1 | Dataset audit, first ingestion, and shared definitions | BDA 1, BDA 2, all AIML | One command regenerates validated event Parquet. The team reviews counts, source mappings, terminal events and the observation cutoff. |
| 2 | Repeatable batch ingestion, process discovery, and predictive baselines | BDA 1, BDA 2, AIML 1, AIML 2 | Batch runs emit validation results. The first process map and variant counts are available. Next-activity and remaining-TAT baselines run against a documented case-level split. |
| 3 | Curated tables, model development, and API design | BDA 2, AIML 1, AIML 2 | Event and case tables reconcile with ingestion. Prefix features use only information available at prediction time. Example API requests and responses agree with the dashboard's data needs. |
| 4 | Model evaluation and loan operations dashboard | AIML 1, AIML 2, all | Held-out results compare models with baselines. The dashboard shows variants, turnaround time (TAT), bottlenecks and case detail with consistent metric definitions. |
| 5 | Historical streaming replay and simulation baseline | BDA 1, BDA 2, AIML 3 | Kafka and Spark replay a bounded slice with reproducible event totals. The simulation reproduces selected historical duration and throughput summaries within documented differences. |
| 6 | Scenario optimization and integration | AIML 3, all | The demo connects curated analytics, prediction and historical replay. A feasible resource scenario is compared with the calibration baseline under explicit assumptions. |
| 7 | End-to-end checks and optional read-only AI assistant | All | Tests cover raw-to-dashboard flow and replay restart behavior. If the core demo passes, the assistant can explain a flagged case or pipeline alert with source evidence. |
| 8 | Final evaluation, documentation, and demo | All | A teammate follows the setup and demo guide from a fresh checkout. The team records results, limitations, and the inputs needed to reproduce them. |

## Team checkpoints

- At the end of Week 1, review handoffs and rebalance work around any blocked dependencies.
- At the end of Week 4, review the offline workflow end to end. Use the same event and metric definitions for the replay demo.
- At the end of Week 7, freeze the demo path and assign any remaining fixes before rehearsal.

See the [product requirements](PRD.md) for P0, P1 and P2 scope. The initial ingestion handoff is the first P0 task. The remaining offline analytics and prediction work also belongs to P0.
