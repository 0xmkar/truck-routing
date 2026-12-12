# Performance

- Requested three forecast days and only the weather fields the score and popup use.
- Cached forecasts so the corridor and a route switch reuse the search. - not redis, a process-wide dictionary is used a cache
- Fetched one forecast for checkpoints that share a rounded coordinate.
- Resolved origin and destination together.
- Shared one HTTP client for HERE and Open-Meteo.
- Waited longer between retries of a busy or failed vendor.
- Simplified route lines for the map without changing miles or ETAs.
- Recolored one set of map geometry when the forecast slider moves.
