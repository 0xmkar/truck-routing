# Weather-aware truck routing

A driver enters origin, destination, departure, and cargo weight. The app returns up to three truck routes, marks the weather along each one, and recommends the safer drive.

A few miles the rules call no-travel outweigh a longer, calmer road.

## How a route gets picked

![Six steps from the trip request, through HERE and Open-Meteo, to the safest route](images/algo-flow.png)

- **You** send origin, destination, departure, and cargo weight.
- **HERE** returns up to three truck routes: miles, drive time, and the road shape. It uses the departure time you entered.
- **Stops** are placed along each road.
  - Under 100 miles: every 10 miles.
  - 100–300 miles: every 25 miles.
  - Over 300 miles: every 50 miles.
- Arrival at each stop follows HERE’s section times, so a slow stretch stays slow.
- **Open-Meteo** supplies wind, rain, and snow at each arrival, inside the continental United States. Nearby stops share one forecast.
- **Each stop** gets one band. Wind, rain, and snow are scored separately, and the worst one wins. Cargo weight changes the wind band only. A stop with no forecast is unknown.
- **Miles** since the previous stop count toward that band.
- **The recommended route** is the one that sorts best. Lower wins, in this order:
  1. No-travel miles
  2. Severe miles
  3. High miles
  4. Unknown miles
  5. Average risk
  6. Drive time
- One no-travel mile beats a route that is only severe. A remaining tie keeps HERE’s earlier route.

Bands, load cutoffs, and a worked example are in [algo.md](algo.md).

## What you see

- The form is on the left. The map is on the right.
- Cargo weight is the load only. A heavier load makes the same wind a worse band.
- Gusts appear when you open a stop. They stay out of the rating.
- **Find routes** draws up to three options. One is marked **Recommended**.
- Each card shows distance, drive time, arrival, sample spacing, and average risk on miles that had a forecast.
- The selected road is the dark line. The others stay on the map so you can switch.
- Dot color is the weather at the truck’s estimated arrival.

| Color | Band |
| --- | --- |
| Green | Low |
| Orange | Moderate |
| Red | High |
| Dark red | Severe |
| Purple | No-travel |
| Gray | Unknown |

Seattle to Colorado Springs is about 1,400 miles and 21 hours. The recommended road is calm at the truck’s arrival times. A second road sits faintly beside it.

![Recommended route from Seattle to Colorado Springs, with low-risk stops along the drive](images/diff-route-1.jpeg)

The other road picks up trouble in Utah. Those dots turn orange and red, so the app leaves it available and recommends the calmer one.

![The same trip on the other route, with moderate and high risk in Utah](images/diff-route-2.jpeg)

## Looking ahead on the same road

- **Weather on this route** runs from departure out to 48 hours.
- It repaints the selected road hour by hour with the same risk rules.
- The search stays as-is, and the recommended route stays as-is.

Eleven hours after departure, Saturday morning, the road is still mostly calm.

![The same route 11 hours after departure, still mostly low risk](images/slider-example-1.jpeg)

At Saturday 10:00 a.m., 16 hours out, that patch near Denver is a clearer moderate mark.

![The same route 16 hours after departure, with moderate risk near Denver](images/slider-example-2.jpeg)

## Notes in this repo

- [DECISIONS.md](DECISIONS.md) — why HERE, Open-Meteo, and MapLibre, plus miles and ranking.
- [algo.md](algo.md) — sampling, forecast hours, wind / rain / snow tables, and the sort order.
- [PERFORMANCE.md](PERFORMANCE.md) — cached forecasts and redrawing the slider on the same map.

## Run it

React page, Django API. HERE key for routing and places. MapTiler key for the map. Open-Meteo needs no key.

**API** — http://127.0.0.1:8000

```bash
cd backend
uv sync
uv run python manage.py runserver
```

Copy `backend/.env.example` to `backend/.env` and set the HERE key. Docker and endpoints: [backend/README.md](backend/README.md).

**Page** — http://localhost:5173

```bash
cd frontend
npm install
npm run dev
```

Copy `frontend/.env.example` to `frontend/.env` for the API address and the MapTiler key. Details: [frontend/README.md](frontend/README.md).

A public copy on one server: [deploy/README.md](deploy/README.md).
