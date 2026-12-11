# Remaining build

HERE geocoding, autosuggest, and truck routing are already integrated. Open-Meteo hourly forecasts are integrated. The routing service already samples a route every 10, 25, or 50 miles and stamps an arrival on each checkpoint. The weather service already picks the forecast hour at or after that arrival. The risk module is only a placeholder. The API still exposes health alone. There is no React app.

Do these in order. Each file is one sitting, and together they are about two and a half hours. Finish the file you are on before opening the next one. The current file is done when its own result exists. The next file only reads that result. Hosting the app and recording the Loom walkthrough come after this sequence.

1. [Risk rules](01-risk-rules.md) — about 20 minutes
2. [Trip assembly](02-trip-assembly.md) — about 40 minutes
3. [Trip API](03-trip-api.md) — about 25 minutes
4. [Trip screen](04-trip-screen.md) — about 30 minutes
5. [Route map](05-route-map.md) — about 35 minutes
6. [Forecast slider](06-forecast-slider.md) — about 30 minutes
