# API contract
Implemented: GET /health returns status and service name. This is a liveness endpoint, not dependency readiness.
Proposed routes (not implemented): GET /api/v1/processes, GET /api/v1/processes/{id}/variants, POST /api/v1/predictions, POST /api/v1/simulations, POST /api/v1/optimizations. Define request/response schemas after data audit. Long-running simulations should use asynchronous jobs. Authentication and authorization are required before external deployment.
