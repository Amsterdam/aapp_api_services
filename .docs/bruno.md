# Bruno collections

Workspace: `.bruno-workspace`. Requires the Bruno CLI (`bru`) on the host and the Docker Compose lint image.

```bash
SERVICE_NAME=<service-name> make bruno-sync
```

Generates the schema and merges requests into `collections/<Service name> API`, matching by HTTP method and URL path rather than filename.

- **Updates:** generated examples and parameter descriptions; adds new requests, headers and parameters.
- **Preserves:** configured values, enabled states, URLs, auth, bodies, variables, scripts, assertions, settings, existing names/folders and environments.
- **Retains and reports:** requests and parameter/header entries absent from the schema, for manual review.

Review the Git diff after syncing. Changed YAML may be reformatted and loses comments.
