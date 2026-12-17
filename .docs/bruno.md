# Bruno collections

Workspace: `.bruno-workspace`. Requires the Bruno CLI (`bru`) on the host and the Docker Compose lint image.

```bash
SERVICE_NAME=<service-name> make bruno-sync
```

Generates the schema and merges requests into `collections/<Service name> API`, matching by HTTP method and URL path rather than filename.

- **Updates:** generated examples and parameter descriptions; adds new requests, headers and parameters.
- **Preserves:** configured values, enabled states, auth, bodies, variables, scripts, assertions, settings, existing names/folders and environments.
- **Deletes:** requests whose HTTP method and URL path are absent from the schema.
- **Retains and reports:** parameter/header entries absent from generated requests, for manual review.
- **Folders:** new requests use OpenAPI tags; existing requests stay in their maintained folders. Waste guide endpoints share the `guide` tag.
- **Suffixed path parameters:** URLs such as `/guide/:bag_nummeraanduiding_id.ics` become `/guide/{{bag_nummeraanduiding_id}}.ics`. The path parameter's value moves to the request's **Vars > Pre Request** tab unless that variable already exists. Other local URLs are preserved.

Review the Git diff after syncing. Changed YAML may be reformatted and loses comments.
