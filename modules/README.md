# Swiftype-voorbeelden (archief)

Voorbeelden van calls naar het oude Swiftype-zoekendpoint. Vastgelegd vóór de
IProx-naar-Drupal-migratie van 7 december 2026, als referentie voor het migratie-hoofdstuk van het
afstudeertraject.

## Wat ligt hier?

| Bestand | Inhoud |
|---------|--------|
| `request-*.md` | Endpoint, params, headers en context per call |
| `response-*.json` | Ruwe response zoals Swiftype die leverde |
| `response-merged-*.json` | Output van het eigen zoekendpoint (modules + Swiftype gemerged) |

## Benodigde variabelen

De calls zijn alleen te reproduceren met de juiste configuratie:

| Variabele | Waar gebruikt | Waar staat die |
|-----------|---------------|----------------|
| `SWIFTYPE_URL` | Basis-URL van het endpoint | Root-`.env`, gelezen door docker-compose |
| `ENGINE_KEY` | Key van de zoek-engine | Root-`.env`, gelezen door docker-compose |
| `apiKey` | Naam van de engine key in Bruno | Bruno-environment (lokaal, niet gecommit) |

## Endpoint-varianten

- **Public API** (gebruikt in deze voorbeelden):
  `GET https://search-api.swiftype.com/api/v1/public/engines/search.json`
  Authenticatie via param `engine_key`. Geen Authorization-header.
- **Eigen endpoint** (merged):
  `GET http://127.0.0.1:8000/modules/api/v1/search?q=...`
  Alleen de param `q`. De engine key en URL staan in de Django-settings/env en zijn
  van buitenaf niet zichtbaar.

## Opmerkingen

- Zelfde zoekterm op het public endpoint kan een 200 retourneren met een lege
  resultset (`record_count: 0`). Dit is wel correct gedrag: een zoekopdracht zonder
  treffers is geen fout.
- Het eigen endpoint retourneert `{results: [{url, description}]}`. Het veld
  `record_count` bestaat alleen in de ruwe Swiftype-response.
- Opgenomen op: 06-12-2026
