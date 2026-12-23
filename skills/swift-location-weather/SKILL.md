---
name: swift-location-weather
description: Build and debug Apple maps, location, geocoding, and weather features. Use for MapKit maps, annotations, overlays, search, directions, camera state, Core Location authorization and live updates, geofencing, background location, WeatherKit forecasts and attribution, and map-plus-sheet weather interfaces. Use when simulator, device, entitlement, privacy-key, or availability differences affect these APIs.
---

# Swift Location and Weather

Design authorization, accuracy, battery, and UI behavior as one workflow.

## Workflow

1. Identify the target platform, hardware, requested precision, background behavior, and minimum OS.
2. Read `references/corelocation-reference.md` for authorization and update strategy.
3. Read `references/mapkit-reference.md` for maps, search, overlays, or directions.
4. Read `references/weatherkit-reference.md` for forecasts, attribution, and service configuration.
5. Read `references/weather-patterns.md` only for combined weather-map presentation recipes.
6. Prefer the least-privileged authorization and least expensive accuracy that satisfy the feature.
7. Test denied, restricted, approximate, unavailable, offline, and real-device paths.

## Guardrails

- Do not request Always authorization unless the feature genuinely operates in the background.
- Keep Info.plist privacy strings separate from entitlements and service configuration.
- Feature-detect services and hardware; do not assume simulator behavior matches a device.
- Preserve Apple Weather attribution requirements where applicable.
