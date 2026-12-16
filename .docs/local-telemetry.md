# Local Azure telemetry

Local services do not send telemetry to Azure Application Insights by default.
To enable telemetry for a local run, supply the connection string of the
development Application Insights resource:

```bash
CONN_STRING='<development-connection-string>' SERVICE_NAME=modules make dev
```

The service still uses local settings, PostgreSQL and Redis. Logs, request traces
and other enabled telemetry use the same OpenTelemetry setup as Azure deployments,
with the service role name `api-<service-name>` (for example, `api-city-pass`).
Azure Monitor's automatic HTTPX instrumentation is disabled because HTTPX is
instrumented explicitly, just like Django. Each has a single instrumentation owner.

With Django's automatic reloading enabled, OpenTelemetry starts only in the
server process, not in the autoreload supervisor. Restarting the server after a
code change initializes telemetry in the new process. `runserver --noreload`,
other management commands and production servers still initialize telemetry
normally. The API documentation banner can appear twice because both autoreload
processes execute the management entry point; this does not mean requests or
telemetry are duplicated.

Generate requests against the local API and inspect the development resource in
Application Insights. Health-check requests are excluded from request telemetry.
Allow time for telemetry to arrive.

Only use a development resource: local requests and logs may contain sensitive
data. Do not commit the connection string. Stop the service and restart without
`CONN_STRING` to disable telemetry again.

The connection string is passed only to the development container; test and lint
containers do not inherit it.
