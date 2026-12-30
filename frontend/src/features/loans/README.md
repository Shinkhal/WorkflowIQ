# Loan operations UI

Implemented report-backed analytics views live in `frontend/src/features/analytics/`
and render under `/runs/[runId]` using the read-only process-mining aggregate API.

The loan case explorer remains planned and is represented by the `/loans`
roadmap page. It requires authenticated individual identity, role-based
authorization, agreed disclosure controls and a validated case-level API that
does not exist yet. Prediction (`/predictions`) and simulation/optimization
(`/simulations`) pages likewise document planned capabilities without calling
unimplemented endpoints.
