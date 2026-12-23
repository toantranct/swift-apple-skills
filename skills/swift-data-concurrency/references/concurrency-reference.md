# Swift concurrency reference

Baseline: Swift 6 data-race safety. Confirm the project's language mode and build settings before applying a diagnostic fix.

## First-pass project inspection

Check these settings because they change compiler behavior:

| Concern | SwiftPM | Xcode |
|---|---|---|
| Language mode | `swiftLanguageModes` / `-swift-version` | Swift Language Version |
| Strict checking | upcoming/experimental feature settings | `SWIFT_STRICT_CONCURRENCY` |
| Default isolation | `.defaultIsolation(...)` | `SWIFT_DEFAULT_ACTOR_ISOLATION` |
| Approachable Concurrency | individual features | `SWIFT_APPROACHABLE_CONCURRENCY` |

Capture the exact diagnostic, the declaration that owns the data, and the isolation boundary before editing.

## Isolation decision guide

- Use immutable `Sendable` values for data that crosses isolation boundaries.
- Use an actor for shared mutable state that is accessed by multiple tasks.
- Use `@MainActor` for UI state and APIs that must execute on the main actor.
- Keep computation nonisolated when it does not need actor-owned state.
- Do not add `@MainActor` to an entire service merely to silence one diagnostic.
- Do not use `nonisolated(unsafe)` or `@unchecked Sendable` without a documented synchronization invariant.

```swift
actor ImageCache {
    private var storage: [URL: Data] = [:]

    func value(for url: URL) -> Data? {
        storage[url]
    }

    func insert(_ data: Data, for url: URL) {
        storage[url] = data
    }
}
```

Actor isolation serializes access to the actor's mutable state. It does not mean every actor method runs on a dedicated thread.

## UI-bound observable state

Annotate the type when its state is inherently owned by the UI:

```swift
import Observation

@MainActor
@Observable
final class SearchModel {
    var query = ""
    var results: [ResultItem] = []

    func replaceResults(with values: [ResultItem]) {
        results = values
    }
}
```

For a reusable service that performs non-UI work, keep the service independent of `MainActor` and return sendable values to the UI layer.

## Structured tasks

Prefer `async let` for a fixed number of child operations:

```swift
async let profile = loadProfile()
async let activity = loadActivity()
return try await Dashboard(profile: profile, activity: activity)
```

Prefer a throwing task group for dynamic fan-out:

```swift
func loadAll(_ urls: [URL]) async throws -> [Data] {
    try await withThrowingTaskGroup(of: Data.self) { group in
        for url in urls {
            group.addTask {
                try Task.checkCancellation()
                return try await download(url)
            }
        }

        var values: [Data] = []
        for try await value in group {
            values.append(value)
        }
        return values
    }
}
```

Child tasks inherit cancellation and cannot outlive the task-group scope. Result order is completion order unless explicitly restored.

## Unstructured tasks

`Task {}` is appropriate at an ownership boundary such as a user action or framework callback. Store and cancel long-lived task handles.

```swift
@MainActor
final class Loader {
    private var task: Task<Void, Never>?

    func start() {
        task?.cancel()
        task = Task { [weak self] in
            guard let self else { return }
            let value = try? await fetchValue()
            guard !Task.isCancelled, let value else { return }
            self.apply(value)
        }
    }

    func stop() {
        task?.cancel()
        task = nil
    }

    private func apply(_ value: Value) {}
}
```

Use `Task.detached` only when actor/context inheritance is deliberately unwanted and every captured value is safe to transfer.

## Cancellation

Cancellation is cooperative:

- Call `Task.checkCancellation()` before or during expensive loops.
- Check `Task.isCancelled` when throwing is not appropriate.
- Propagate `CancellationError`; do not convert it into a user-facing failure by default.
- Cancel tasks when their owning view model, controller, or operation no longer needs them.

## Sendable

`Sendable` describes values that can cross concurrency domains safely.

```swift
struct SearchRequest: Sendable {
    let query: String
    let limit: Int
}
```

Actors are implicitly sendable. A sendable class normally needs to be `final` with immutable sendable storage. Use `@unchecked Sendable` only when manual locking or another invariant actually makes the type safe, and document that invariant beside the conformance.

## Continuations

Use checked continuations to bridge a callback API that has no async alternative:

```swift
func value() async throws -> Value {
    try await withCheckedThrowingContinuation { continuation in
        legacyLoad { result in
            continuation.resume(with: result)
        }
    }
}
```

Resume exactly once on every callback path. Do not use a continuation to wrap an API that already exposes async/await.

## Diagnostic strategy

For each compiler error:

1. Identify the value crossing an isolation boundary.
2. Decide whether the correct owner is an actor, `MainActor`, a single task, or an immutable value.
3. Move work or data to that boundary; do not silence the checker first.
4. Build again before addressing a different error category.
5. Add a focused test for cancellation or actor behavior when practical.

## Primary sources

- [The Swift Programming Language: Concurrency](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/concurrency/)
- [Swift 6 migration guide](https://www.swift.org/migration/)
- [Apple Swift concurrency documentation](https://developer.apple.com/documentation/swift/concurrency)
- [Apple Sendable documentation](https://developer.apple.com/documentation/swift/sendable)

Last reviewed: 2026-07-21. Recheck version-specific behavior against the installed toolchain.
