# Backend

Keep transport, business rules and storage in the owning domain. A route authenticates, validates, calls one use case and maps the outcome. Services accept dependencies explicitly. Persistence adapters map rows to domain values. Compose the app once at startup. Avoid internal re-export layers and additional abstractions for single-use helpers.

For long-running services configure timeouts, proxy trust and CORS for the actual deployment. A request ID should connect safe logs to a generic failure response. On shutdown stop accepting traffic, let active requests finish within a bound and close pools. Make scheduled jobs idempotent and coordinate ownership across replicas.

Separate liveness from dependency readiness. Bound queues and outbound requests. Simulate a dependency timeout and confirm the caller receives a stable error while the service releases its resources. Verify a shutdown with an active request and a repeated job after partial completion.
