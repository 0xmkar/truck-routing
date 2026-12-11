# Truck routing UI

React workspace for the weather-aware truck routing app. The screen plans a trip and draws the routes the API returns.

```bash
cd frontend
npm install
npm test
npm run dev
```

The dev server is http://localhost:5173. Copy `.env.example` to `.env` for the API origin and the MapTiler key. The page calls Django only. It does not call HERE or Open-Meteo.
