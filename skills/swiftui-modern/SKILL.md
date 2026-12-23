---
name: swiftui-modern
description: Build, debug, review, and modernize native SwiftUI interfaces across Apple platforms. Use for view composition, layout, navigation, sheets, lists, scrolling, gestures, text formatting, animation, accessibility, performance, state-driven UI, deprecated API review, Human Interface Guidelines, iOS 26 Liquid Glass, and iOS 27 APIs such as reorderable containers, adaptive toolbars and swipe actions outside List. Also use when reviewing SwiftUI code for identity, rendering, or availability problems. Do not use for UIKit-only implementations or non-Apple UI frameworks.
---

# Modern SwiftUI

Apply focused SwiftUI guidance without forcing an architecture or deployment-target upgrade.

## Workflow

1. Inspect the target platforms and minimum OS versions.
2. Read `references/modern-apis.md` for migration work and verify whether an API is actually deprecated or merely less preferred.
3. Read only the references matching the task:
   - Composition and identity: `view-structure.md`, `list-patterns.md`
   - Layout and scrolling: `layout-guide.md`, `scroll-patterns.md`
   - Navigation and presentation: `navigation-sheets.md`
   - Interaction: `gestures-reference.md`, `animation-guide.md`
   - Text and design: `text-formatting.md`, `hig-design.md`
   - iOS 26 appearance: `liquid-glass-reference.md`
   - Building with Xcode 27 or targeting iOS 27: `references/whats-new-27.md`
4. Preserve data flow and architecture unless a change is necessary for correctness.
5. Gate newer APIs with availability checks and provide a fallback when the deployment target requires one.
6. Validate accessibility, Dynamic Type, light/dark appearance, stable identity, and the relevant preview/build.

## Operating rules

- Prefer semantic system APIs, but allow deliberate custom design.
- Use `Button` for button semantics; use gestures when gesture semantics are actually required.
- Treat performance improvements as evidence-based suggestions, not universal rewrites.
- Do not apply Liquid Glass decoratively throughout content; follow the current platform design guidance and the app's deployment target.
- Report uncertainty when a recommendation depends on SDK behavior that cannot be built locally.
