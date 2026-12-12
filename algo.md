# Route recommendation algorithm

How `recommended_route` is chosen. Implementation: `backend/apps/trips/services.py` (assembly), `backend/apps/routing/services.py` (checkpoints and ETAs), `backend/apps/risk/services.py` (labels and ranking), `backend/apps/weather/services.py` (forecast alignment). Provider choices and units are in [DECISIONS.md](DECISIONS.md).

The **48-hour forecast slider** (`POST /api/v1/corridors/`) uses the same risk labels on a hourly series. It does **not** re-rank routes.

## Pipeline

1. **Input** — Origin, destination, timezone-aware `departure`, `load_weight_lb` (cargo only).
2. **HERE** — One `fast` truck request with two alternatives → up to three routes. Vehicle = fixed tractor-trailer; weight = `35_000 + load_weight_lb` lb (gross cap 80,000). HERE gets `departureTime`.
3. **Checkpoints** — Sample each route at 0 mi, then every 10 / 25 / 50 mi (&lt;100 / 100–300 / &gt;300 mi span). ETA at each point walks HERE section length and duration (not even spread by distance). Origin owns **0 mi**; each later checkpoint owns miles since the previous one.
4. **Open-Meteo** — Per checkpoint: wind, rain, snow at that **arrival** (lower 48 only). Coordinates rounded to 0.01° share one download.
5. **Label** — One risk band per checkpoint from wind, liquid rain, and snow; load affects wind only.
6. **Summarize** — Mile totals per band + mile-weighted average (unknown miles excluded from average).
7. **Recommend** — Lexicographic sort on summaries; return **index** into HERE’s route list (order unchanged).

## Weather alignment

| Field | Rule | Used as |
|-------|------|---------|
| Wind | Nearest hourly row; tie → earlier; &gt;30 min away → missing | `wind_mph` (gusts ignored) |
| Rain / snow | First forecast hour **at or after** arrival (ceil in forecast offset) | `rain_in + showers_in`, `snow_in` |

Missing measurement does not vote. All three missing → `unknown`.

## Checkpoint label (`label`)

Take the **worst** band among wind, rain, and snow (order: no-travel → severe → high → moderate → low).

**Wind (mph, sustained)** — load is `load_weight_lb`:

| mph | Default | load &gt; 40,000 | 45–54.99 &amp; load &gt; 30,000 |
|-----|---------|----------------|------------------------------|
| &lt; 25 | low | | |
| 25–34.99 | moderate | | |
| 35–44.99 | high | severe | |
| 45–54.99 | severe | | no-travel |
| ≥ 55 | no-travel | | |

**Rain (in/h, liquid)** — &lt;0.10 low · 0.10–0.24 moderate · 0.25–0.49 high · 0.50–1.00 severe · &gt;1.00 no-travel.

**Snow (in/h)** — &lt;0.5 low · 0.5–0.99 moderate · 1.0–1.99 high · 2.0–3.0 severe · &gt;3.0 no-travel.

Examples: `wind=10, rain=0.60, snow=0.1` → **severe** (rain wins). `wind=45, load=30_001` → **no-travel**. `rain=0.06+0.06` → **moderate**.

## Route summary

Sum **owned miles** into `no_travel_mi`, `severe_mi`, `high_mi`, `moderate_mi`, `low_mi`, `unknown_mi`.

Average (known bands only): scores low=1, moderate=2, high=3, severe=4, no-travel=5.

Example: 10 mi low + 30 mi moderate + 100 mi unknown → `average_risk = (10×1 + 30×2) / 40 = 1.75`.

## Ranking (`recommend`)

Lower is better, in order:

1. `no_travel_mi`  
2. `severe_mi`  
3. `high_mi`  
4. `unknown_mi`  
5. `average_risk` (no average sorts last)  
6. `duration_s`  
7. Lower route index (HERE order; ties keep the earlier route)

One mile no-travel beats any amount of severe-only miles.

**Mocked trip example** (Chicago → Denver, three routes): winds at last checkpoint 60 / 50 / 10 mph → risks no-travel / severe / low → **`recommended_route = 2`** even if route 2 has the longest `duration_s`.

## API shape (trip)

- `recommended_route` — 0-based index.  
- Each route: `summary`, `checkpoints[]` with `miles`, `arrival`, `risk`, `wind_mph`, `rain_in`, `snow_in`, `segment`.  
- Map dots use **risk at ETA**; slider recolors the corridor by hour 0–48 at the same rules.