---
name: swift-system-integration
description: Configure, debug, review, and optimize Apple platform system integrations. Use for Signing & Capabilities, entitlements, provisioning, Info.plist privacy keys, App Groups, push notifications, iCloud, WeatherKit, HealthKit, network extensions, WidgetKit, timelines, Live Activities, App Intents, performance profiling, Instruments, launch time, memory, scrolling, target configuration, and moving a project to Xcode 27, including the required UIKit scene life cycle.
---

# Swift System Integration

Treat code, target settings, developer-account configuration, and runtime authorization as separate layers.

## Workflow

1. Identify the platform, target, bundle identifier, team, signing mode, configuration, and exact system service.
2. Read `references/capabilities-entitlements.md` for capability and permission setup.
3. Read `references/widgets-reference.md` for WidgetKit, shared data, or timeline behavior.
4. Read `references/app-intents.md` for App Intents, Shortcuts, Siri, and Spotlight actions.
5. Read `references/xcode-27-migration.md` before updating a project to Xcode 27, or when an app fails to launch on iOS 27.
6. Read `references/performance-patterns.md` for measured SwiftUI performance work.
7. Prefer Xcode's Signing & Capabilities editor and automatic signing unless the project deliberately uses manual signing.
8. Verify generated entitlements, provisioning, Info.plist values, extension targets, and developer-account state separately.
9. Reproduce on the relevant device/configuration and capture the actual signing, runtime, or profiling diagnostic.

## Guardrails

- Not every permission or Apple service produces an entitlement; follow the service-specific documentation.
- Never invent entitlement keys or copy a capability list blindly between targets.
- Profile before optimizing and keep private debugging APIs out of release builds.
- Remember that extensions have separate targets, identifiers, signing, and capability requirements.
