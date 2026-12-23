---
name: swift-apple-platforms
description: Route native Apple platform development tasks to the most relevant focused skill. Use for broad, ambiguous, or multi-domain Swift requests spanning iOS, iPadOS, macOS, watchOS, tvOS, or visionOS; architecture planning; choosing between SwiftUI, SwiftData, concurrency, MapKit, WeatherKit, AVFoundation, RealityKit, Vision, WidgetKit, Foundation Models, or creative-canvas workflows. Do not use for Android, Kotlin, Flutter, React Native, web-only, or server-only tasks.
---

# Swift Apple Platforms

Route the request before loading detailed guidance. Prefer a focused companion skill when one domain clearly owns the task.

## Routing workflow

1. Identify the target platforms, minimum deployment version, Xcode/Swift version, and whether the request is implementation, debugging, review, migration, or design.
2. Select the smallest set of companion skills from `references/domain-map.md`.
3. For a cross-domain task, establish ownership boundaries before combining guidance. Example: `swift-location-weather` owns authorization and weather data; `swiftui-modern` owns presentation.
4. Preserve the project's existing architecture unless the user asks for a migration.
5. Treat version-sensitive guidance as a hypothesis until confirmed against the installed SDK or primary Apple/Swift documentation.
6. Validate changes with the narrowest available build and tests. State clearly when Xcode or device validation is unavailable.

## Guardrails

- Ask for or inspect deployment targets before recommending an availability-gated API.
- Distinguish compiler deprecation from a preferred modern alternative.
- Prefer feature detection for hardware- and entitlement-dependent APIs.
- Never invent entitlements, Info.plist keys, framework availability, or App Store requirements.
- Keep UI state on the appropriate actor; do not blanket-annotate all model types with `@MainActor`.
- Do not load every companion reference for a single-domain request.
