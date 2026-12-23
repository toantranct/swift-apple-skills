---
name: swift-games
description: Design, implement, debug, and optimize games built with RealityKit on Apple platforms. Use for entity-component-system architecture, character controllers, skeletal animation, physics, collisions, triggers, custom gravity, camera and lighting, game-state bridges to SwiftUI, entity pooling, instancing, LowLevelMesh, frame-time analysis, and device performance.
---

# Swift Games

Keep frame-critical simulation isolated from SwiftUI presentation and asynchronous asset loading.

## Workflow

1. Identify platforms, rendering mode, frame-rate target, input model, and performance budget.
2. Read `references/game-patterns.md` for architecture, cameras, lighting, and state bridges.
3. Read `references/game-characters-reference.md` for animation and controllers.
4. Read `references/game-physics-reference.md` for collision and simulation.
5. Read `references/game-performance-reference.md` for profiling and optimization.
6. Implement correctness before optimization, then measure frame time, draw calls, memory, and thermal behavior on target hardware.

## Guardrails

- Keep stable entity identity and explicit component ownership.
- Avoid per-frame allocation and high-frequency SwiftUI state publication.
- Prefer simple collision shapes unless measurements justify complexity.
- Handle asynchronous loading failures and show a deterministic placeholder or recovery path.
