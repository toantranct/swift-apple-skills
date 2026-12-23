---
name: swift-data-concurrency
description: Design, implement, migrate, and debug Swift state, persistence, and concurrency. Use for SwiftData models, ModelContainer, @Query, sectioned queries, ResultsObserver, schema migration, Observation and @Observable, SwiftUI property-wrapper selection, async/await, Task lifecycle, actors, MainActor isolation, Sendable diagnostics, data races, cancellation, task groups, continuations, and Swift 6 concurrency migration. Do not use for general database systems outside Apple/Swift projects.
---

# Swift Data and Concurrency

Resolve ownership, isolation, and persistence boundaries before proposing code.

## Workflow

1. Inspect the Swift language mode, strict-concurrency setting, default actor isolation, platform targets, and persistence configuration.
2. For UI state and ownership, read `references/state-management.md`.
3. For persistence, read `references/swiftdata-reference.md` and identify schema, relationship, migration, and CloudKit constraints.
4. For async or compiler diagnostics, read `references/concurrency-reference.md` and capture the exact diagnostic before editing.
5. When the feature models calendar days — streaks, journals, schedules, heat maps, daily goals — read `references/dates-and-calendars.md` before designing the storage type.
6. Choose the smallest safe fix. Avoid `@unchecked Sendable`, `nonisolated(unsafe)`, detached tasks, or blanket `@MainActor` as convenience escapes.
7. Build after each diagnostic category during a Swift 6 migration; test cancellation, persistence, and cross-actor behavior.

## Operating rules

- `@Observable` is a modern default when Observation and deployment targets allow it; `ObservableObject` remains valid for compatible or Combine-based code.
- Annotate UI-bound state with `@MainActor`; do not assume every observable model is UI-bound.
- Prefer structured concurrency and propagate cancellation.
- Treat persisted-schema changes as migrations, not ordinary refactors.
- Derive calendar days from `Calendar`, never from epoch arithmetic; test day logic under more than one time zone.
- `ModelContext` and `@Model` types are not `Sendable`. Move background persistence into a `@ModelActor` and hand off `PersistentIdentifier`, not model objects.
- Confirm CloudKit restrictions before recommending uniqueness or relationship changes.
