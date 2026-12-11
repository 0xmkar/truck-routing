# Route map

Show the choice on the road. On the trip screen, draw the three routes with MapLibre and a MapTiler base map, using the geometry and checkpoints the trip response already includes. Mark checkpoints by the risk label they already carry, show which route is recommended, and let the driver select another route to read its summary and ETAs. Drawing is the whole job. The ranking stays the one the trip API already returned. This step is finished when the text result and the map describe the same trip. The forecast slider will paint weather on this corridor afterward.
