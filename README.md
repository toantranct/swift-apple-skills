<p align="center">
  <img src="assets/logo.png" alt="Swift Apple Skills logo" width="150">
</p>

<h1 align="center">Swift Apple Skills</h1>

<p align="center">
  Ten agent skills that help coding agents write current Swift for Apple platforms.<br>
  <b>Checked against the iOS 27 SDK.</b>
</p>

<p align="center">
  <a href="https://github.com/toantranct/swift-apple-skills/actions/workflows/snippets.yml"><img alt="Swift snippets" src="https://github.com/toantranct/swift-apple-skills/actions/workflows/snippets.yml/badge.svg"></a>
  <a href="https://github.com/toantranct/swift-apple-skills/actions/workflows/validate.yml"><img alt="Validate skills" src="https://github.com/toantranct/swift-apple-skills/actions/workflows/validate.yml/badge.svg"></a>
  <img alt="Swift 6.4" src="https://img.shields.io/badge/Swift-6.4-F05138?logo=swift&logoColor=white">
  <img alt="Xcode 27.2" src="https://img.shields.io/badge/Xcode-27.2-147EFB?logo=xcode&logoColor=white">
  <img alt="iOS 18 to 27" src="https://img.shields.io/badge/iOS-18_to_27-000000?logo=apple&logoColor=white">
  <a href="LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/license-MIT-blue"></a>
</p>

<p align="center">
  <a href="#install">Install</a> ·
  <a href="#skills">Skills</a> ·
  <a href="#new-in-the-27-sdks">New in 27</a> ·
  <a href="#how-it-is-checked">How it is checked</a> ·
  <a href="CONTRIBUTING.md">Contribute</a>
</p>

---

Coding agents learn Apple APIs from old code. They suggest calls that are deprecated, miss new ones, or invent names that do not exist. These skills give the agent short, current guidance for the framework at hand, and it loads only the files the task needs.

They follow the open Agent Skills format and work with Claude Code, Codex, Cursor and other agents that support it.

## Install

**Claude Code**

```text
/plugin marketplace add toantranct/swift-apple-skills
/plugin install swift-apple-skills@swift-apple-skills
```

**Any agent, with the skills CLI**

```bash
npx skills add toantranct/swift-apple-skills
```

Add `--skill swiftui-modern` to install a single skill.

**By hand**

Copy the folders you want from `skills/` into your agent's skills directory. Each one stands alone.

## Skills

| | Skill | Use it for |
|:-:|---|---|
| <img src="assets/icons/swiftui.svg" width="26" alt=""> | [`swiftui-modern`](skills/swiftui-modern/SKILL.md) | Views, layout, navigation, animation, accessibility, Liquid Glass |
| <img src="assets/icons/data.svg" width="26" alt=""> | [`swift-data-concurrency`](skills/swift-data-concurrency/SKILL.md) | SwiftData, Observation, async/await, actors, Swift 6 migration, calendar days |
| <img src="assets/icons/models.svg" width="26" alt=""> | [`swift-foundation-models`](skills/swift-foundation-models/SKILL.md) | On-device and Private Cloud Compute models, guided generation, tools, image prompts |
| <img src="assets/icons/system.svg" width="26" alt=""> | [`swift-system-integration`](skills/swift-system-integration/SKILL.md) | Widgets, App Intents, entitlements, signing, performance, Xcode 27 migration |
| <img src="assets/icons/location.svg" width="26" alt=""> | [`swift-location-weather`](skills/swift-location-weather/SKILL.md) | MapKit, Core Location, geocoding, WeatherKit |
| <img src="assets/icons/media.svg" width="26" alt=""> | [`swift-media-audio`](skills/swift-media-audio/SKILL.md) | AVAudioEngine, audio analysis, speech, MIDI, Core Image |
| <img src="assets/icons/spatial.svg" width="26" alt=""> | [`swift-spatial-intelligence`](skills/swift-spatial-intelligence/SKILL.md) | ARKit, RealityKit, RoomPlan, camera, Vision, Core ML |
| <img src="assets/icons/games.svg" width="26" alt=""> | [`swift-games`](skills/swift-games/SKILL.md) | RealityKit games: characters, physics, performance |
| <img src="assets/icons/canvas.svg" width="26" alt=""> | [`swift-creative-canvas`](skills/swift-creative-canvas/SKILL.md) | PencilKit, Apple Pencil, handwriting, Metal brush engines |
| <img src="assets/icons/route.svg" width="26" alt=""> | [`swift-apple-platforms`](skills/swift-apple-platforms/SKILL.md) | Picks the right skills when a task spans several areas |

## Try it

```text
Review this SwiftUI list for unstable identity and VoiceOver problems.
My UIKit app crashes at launch on iOS 27 after updating Xcode.
Fix these Swift 6 Sendable errors without silencing the compiler.
Group this SwiftData list into sections by category.
```

## New in the 27 SDKs

- **SwiftUI**: reordering and swipe actions outside `List`, toolbars that adapt to width, alerts driven by data or an error. [Read](skills/swiftui-modern/references/whats-new-27.md)
- **SwiftData**: sectioned queries and live results outside views. [Read](skills/swift-data-concurrency/references/swiftdata-reference.md)
- **Foundation Models**: image prompts, Private Cloud Compute, dynamic profiles and the new error types. [Read](skills/swift-foundation-models/references/foundation-models-27.md)
- **App Intents**: background work longer than 30 seconds. [Read](skills/swift-system-integration/references/app-intents.md)
- **Migration**: what stops an app from building or launching after the move to Xcode 27. [Read](skills/swift-system-integration/references/xcode-27-migration.md)

Older targets still matter. Guidance states the OS version an API needs, and what to use before it.

## How it is checked

- **Against the real SDK.** CI type-checks every Swift snippet, more than 550 of them, with Xcode 27.2. The build fails when a snippet uses an API that the SDK does not have or has deprecated.
- **What that covers.** About half of the snippets compile on their own or with types from the same page. The rest are fragments that need your app around them. For those the check ignores missing context and reports the SDK errors it can still see.
- **What it does not cover.** Nothing is run, so behaviour, performance and hardware features still need a test on your side.
- **Structure.** A second check validates links between files, code blocks, manifests and routing cases.

Run it yourself on a Mac:

```bash
python3 scripts/validate_repository.py
python3 scripts/typecheck_snippets.py --only swiftui-modern
```

## Contribute

Found an API that changed or a snippet that misled your agent? [Open an issue](https://github.com/toantranct/swift-apple-skills/issues) with the diagnostic and your Xcode version. See [CONTRIBUTING.md](CONTRIBUTING.md) and the [source policy](docs/MAINTENANCE.md).

## License

[MIT](LICENSE) © 2026 Toan Tran. Not affiliated with Apple. Swift, SwiftUI, Xcode and iOS are trademarks of Apple Inc.
