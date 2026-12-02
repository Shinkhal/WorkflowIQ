# Loan operations domain

WorkflowIQ focuses exclusively on banking loan application workflows, from recorded application creation to the observed terminal state. Approval, cancellation and rejection are operational outcomes, not recommendations. Disbursement is outside the measured lifecycle unless supported by the source log.

## Operational measures
- Turnaround time (TAT): elapsed time from case creation to a documented terminal event; incomplete cases are censored or reported separately.
- Remaining TAT: time from the observed prefix cutoff to the terminal event for completed cases.
- SLA risk: likelihood of exceeding a configurable operational deadline; no actual bank SLA is assumed.
- Bottlenecks: long observed transition delays, queue proxies and rework; elapsed time is not necessarily service time.
- Resource workload: observed assignments and activity counts; utilization requires reliable service durations and availability calendars.

## Scope boundaries
No credit scoring, automated lending decisions, fraud detection, repayment servicing or core banking integration. Resource recommendations are advisory and simulation-based. Do not expose applicant or employee identifiers unnecessarily.

## Dataset validation gate
Confirm actual activity names, terminal states, lifecycle pairing, timestamp semantics, case attributes and resource coverage before implementing features. A discovered process is not an approved policy model. Costs, staffing calendars and SLA thresholds must be explicitly configured if unavailable.
