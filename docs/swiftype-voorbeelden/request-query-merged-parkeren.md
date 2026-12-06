# Swiftype call: query "parkeren"

## Request

**Endpoint**
GET http://127.0.0.1:8000/modules/api/v1/search?q=parkeren

**Headers**: geen — authenticatie loopt via de param engine_key

**Params**
| Naam | Waarde |
|------|--------|
| q | parkeren |

## Note

Dit endpoint (`modules/api/v1/search?q=parkeren`) retourneert de gemergde resultaten van de modules en Swiftype. De engine key en de Swiftype-URL staan in de Django-settings/env en zijn van buitenaf niet zichtbaar.

Het endpoint is future-proof: de IProx-Drupal/Swiftype-overgang kan achter dezelfde URL doorgaan zonder dat de afnemers van het endpoint iets hoeven aan te passen.

## Response

- **Status:** 200 OK
- **Responstijd:** 636 ms
- **Volledige response:** zie `response-merged-parkeren.json`
- **Resultaten:** NVT [^1]

## Context

- Directe call naar de merged module en Swiftype public API, via Django
- Opgenomen: 06-12-2026

[^1]: Eigen endpoint retourneert `{results: [{url, description}]}`; `record_count` bestaat alleen in de ruwe Swiftype-response.