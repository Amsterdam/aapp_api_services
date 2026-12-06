# Swiftype call: query "idontexist"

## Request

**Endpoint**
GET https://search-api.swiftype.com/api/v1/public/engines/search.json

**Headers**: geen — authenticatie loopt via de param engine_key


**Params**
| Naam | Waarde |
|------|--------|
| q | idontexist |
| engine_key | {{apiKey}} |



## Response

- **Status:** 200 OK
- **Responstijd:** 331 ms
- **Volledige response:** zie `response-idontexist.json`
- **Resultaten:** 20

## Context

- Directe call naar de oude Swiftype public API, buiten Django om
- Vergelijkbaar met de interne call vanuit het zoekendpoint (`modules/api/v1/search?q=...`)
- Engine key via env-var `apiKey` in Bruno, niet committen
- Opgenomen: 06-12-2026