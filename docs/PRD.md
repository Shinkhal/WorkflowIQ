# WorkflowIQ product requirements (draft)
## Users
Loan operations managers and banking process analysts investigating processing delays and rework.
## P0 acceptance criteria
- Import loan event logs with validation and rejected-record reporting.
- Discover loan process variants and visualize transitions with counts.
- Report TAT, transition delays, rework and throughput with explicit definitions.
- Predict next activity and remaining TAT from observed loan case prefixes; compare against baselines on held-out cases.
- Flag deviations from a documented reference model; distinguish deviations from confirmed violations.
- Provide a loan case explorer and operational dashboard.
## P1
Replay loan events, maintain case state, estimate configurable SLA risk, analyse resource workloads, simulate loan workflow changes and compare resource allocation scenarios.
## P2
Evidence-grounded AI assistant and uncertainty-aware predictions.
## Non-goals
Credit scoring, automated approval or rejection, fraud detection, repayments, core banking, automated staffing decisions and guaranteed real-world cost savings.
See [loan domain](LOAN_DOMAIN.md) for metric definitions and validation gates.
