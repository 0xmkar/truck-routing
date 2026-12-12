# **API Choosing decisions**

### **1. Routing API — HERE Routing vs Google Maps Routes**

- **HERE (chosen):** Dedicated truck routing with vehicle weight, dimensions, axle restrictions and alternative routes.
- **Google (alternative):** Also supports large-vehicle routing, but its truck-routing capabilities have limited-access considerations. HERE is the more straightforward choice for this prototype.

### **2. Geocoding API — HERE vs Google Geocoding**

- **HERE (chosen):** Reliable address-to-coordinate conversion and integrates directly with our HERE routing service.
- **Google (alternative):** Equally established and reliable, but using HERE for both simplifies provider integration and API management.

### **3. Weather API — Open-Meteo vs Visual Crossing**

- **Open-Meteo (chosen):** Provides hourly, coordinate-based forecasts for wind, rain and snowfall, with a simple API and no key required for eligible free usage.
- **Visual Crossing (alternative):** Offers hourly forecasts and blended weather models, but adds another commercial API dependency. Open-Meteo is sufficient for this assessment.
- **Units:** The client requests Open-Meteo's defaults and converts them: km/h to mph, millimeters to inches, and Celsius to Fahrenheit. Snowfall arrives in centimeters and is converted to inches.
- **Hour alignment:** Rain and snow use the forecast timestamp at or after arrival. An exact hour stays on that timestamp. Wind uses the nearest timestamp, and a tie stays on the earlier one. A wind row more than 30 minutes away does not vote.
- **Spacing:** Under 100 miles, sample every 10. From 100 through 300, sample every 25. Over 300, sample every 50. The length is the sampled span.

### **4. Map Rendering — MapLibre + MapTiler vs Google Maps**

- **MapLibre + MapTiler (chosen):** Gives us flexible custom layers for route visualization, risk markers and weather heatmaps, with greater control over the UI.
- **Google Maps (alternative):** Mature mapping solution with built-in map features, but less flexibility for custom heatmap styling and adds tighter coupling to Google's ecosystem.

### **5. Risk, miles, and route order**

- **Wind:** The label uses sustained wind (`wind_mph`). Gusts do not change it.
- **Rain:** The label uses `rain_in + showers_in`. Open-Meteo reports those as separate liquid amounts. Snow is not added into rain.
- **Load:** The driver's cargo pounds, not the 35,000 lb empty combination and not HERE's gross weight.
- **Miles:** A checkpoint owns the road since the previous checkpoint. The origin owns 0. Those miles are what the totals and the colored segments use, so a wider spacing still counts as more road.
- **Ranking:** Fewest no-travel miles, then fewest severe miles, then fewest high miles, then fewest unknown miles, then lowest mile-weighted average, then shortest duration. No-travel is worse than severe, so a no-travel route does not win on zero severe miles. Unknown miles stay out of the average, and fewer of them win before that average, so a mostly unmeasured route does not look safer than a measured one. Routes stay in HERE's order; `recommended_route` is an index. One `fast` request with two alternatives. HERE is given the driver's departure time. Checkpoint arrival walks each section's length and duration instead of spreading the whole drive evenly by distance.