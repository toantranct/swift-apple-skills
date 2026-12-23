# Domain map

Select the smallest skill set that owns the request.

| Skill | Primary ownership |
|---|---|
| `swiftui-modern` | SwiftUI views, layout, navigation, animation, accessibility, HIG, Liquid Glass |
| `swift-data-concurrency` | Observation, state ownership, SwiftData, async/await, actors, Sendable, Swift 6 migration |
| `swift-location-weather` | MapKit, Core Location, geocoding, WeatherKit, weather-map interfaces |
| `swift-media-audio` | AVAudioEngine, analysis, MIDI, Core Image, real-time media pipelines |
| `swift-spatial-intelligence` | ARKit, RealityKit, RoomPlan, camera, Vision, Core ML |
| `swift-games` | RealityKit game architecture, characters, physics, performance |
| `swift-foundation-models` | Apple on-device language models, guided generation, tool calling |
| `swift-system-integration` | Capabilities, entitlements, signing, widgets, App Intents, profiling, target configuration, Xcode 27 migration |
| `swift-creative-canvas` | PencilKit, Apple Pencil, Metal drawing engines, creative document architecture |

## Common combinations

- SwiftData-backed SwiftUI app: `swift-data-concurrency` + `swiftui-modern`
- Weather map: `swift-location-weather` + `swiftui-modern`
- Camera inference overlay: `swift-spatial-intelligence` + `swiftui-modern`
- Audio visualizer: `swift-media-audio` + `swiftui-modern`
- Drawing app with widgets or shared storage: `swift-creative-canvas` + `swift-system-integration`
- Foundation Models tool that reads app data: `swift-foundation-models` + `swift-data-concurrency`

The domain skill owns framework correctness. `swiftui-modern` owns presentation. `swift-system-integration` owns target configuration and signing.
