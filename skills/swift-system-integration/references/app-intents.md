# App Intents

Use for Shortcuts, Siri, Spotlight, interactive widgets and Apple Intelligence actions.

## A minimal intent

```swift
struct AddNoteIntent: AppIntent {
    static let title: LocalizedStringResource = "Add Note"
    static let supportedModes: IntentModes = .background

    @Parameter(title: "Text")
    var text: String

    func perform() async throws -> some IntentResult & ProvidesDialog {
        .result(dialog: "Saved.")
    }
}
```

`supportedModes` states where the intent may run. Use `.foreground` when it must show the app, and prefer it over the older `openAppWhenRun`.

## Work longer than 30 seconds (27)

The system stops a background intent after about 30 seconds. `LongRunningIntent` extends that, on one condition: report progress regularly.

```swift
@available(iOS 27, *)
struct ExportIntent: LongRunningIntent {
    static let title: LocalizedStringResource = "Export Library"

    func perform() async throws -> some IntentResult & ReturnsValue<Int> {
        let exported = try await performBackgroundTask {
            progress.totalUnitCount = 50
            for item in 1...50 {
                try Task.checkCancellation()
                try await Task.sleep(for: .milliseconds(100))
                progress.completedUnitCount = Int64(item)
            }
            return 50
        }
        return .result(value: exported)
    }
}
```

An intent that stops updating `progress` can be ended early. Adopt `CancellableIntent` when cleanup depends on whether a person cancelled or the time ran out.

## What else the 27 SDKs add

| Need | API |
|---|---|
| Restrict which process runs an intent | `allowedExecutionTargets` with `IntentExecutionTargets` |
| Pass hundreds of entities without resolving each one | `EntityCollection` |
| Rebuild a Spotlight index on request | `IndexedEntityQuery` |
| Keep an entity's identity across devices | `SyncableEntity` |
| Ask before changing something shared | `OwnershipProvidingEntity` |

`UndoableIntent` is available from iOS 26.

## Checks

- Entity identifiers must stay stable between launches, or saved shortcuts stop working.
- Keep `perform()` free of view code. Move shared logic to a type that both the app and the extension compile.
- Test from the Shortcuts app and from a widget. They can run in different processes.

## Sources

- [App Intents updates](https://developer.apple.com/documentation/updates/appintents)
- [LongRunningIntent](https://developer.apple.com/documentation/appintents/longrunningintent)

Last reviewed: 2026-12-23 with Xcode 27.2.
