# Local Azure telemetry

Send local telemetry to development Azure Application Insights:

```bash
CONN_STRING='<development-connection-string>' SERVICE_NAME=modules make dev
```

PostgreSQL and Redis remain local. Telemetry is enabled only for the dev container;
without `CONN_STRING`, it stays disabled. Restart without it to disable telemetry.

Use only a development resource and never commit the connection string.
