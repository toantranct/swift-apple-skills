# SwiftUI in the 27 SDKs

Read this when the project builds with Xcode 27 or targets iOS 27, or when a review asks whether custom code can be replaced by a system API. Everything marked **27** needs `if #available(iOS 27, *)` on a lower deployment target.

## What changes just by building with Xcode 27

| Change | Effect |
|---|---|
| `@State` is a macro instead of a property wrapper | A class stored in `@State` is created once, not on every view init. Works at any deployment target |
| `ContentBuilder` | Alias of `ViewBuilder` that also builds toolbar and command content. Back-deploys to iOS 13 |
| `alert(_:item:actions:)`, `alert(error:actions:)`, `confirmationDialog(_:item:…)` | Item- and error-driven presentation that back-deploys to iOS 15 |
| `PreviewProvider` | Deprecated. Use `#Preview` |
| UIKit scene life cycle | Required. An app without it fails to launch on iOS 27, see `xcode-27-migration.md` in `swift-system-integration` |

## Alerts from data or an error

Replaces the pair of a Boolean and an optional that can disagree with each other.

```swift
struct SaveFailure: Identifiable {
    let id = UUID()
    let fileName: String
}

struct SaveButton: View {
    @State private var failure: SaveFailure?

    var body: some View {
        Button("Save") { failure = SaveFailure(fileName: "Notes") }
            .alert("Could not save", item: $failure) { failure in
                Button("Try Again") { }
                Button("Cancel", role: .cancel) { }
            } message: { failure in
                Text("\(failure.fileName) was not written to disk.")
            }
    }
}
```

`alert(error:)` takes a `LocalizedError` and uses `errorDescription` as the title, so write that text for people, not for logs.

## Reordering outside List (27)

`onMove` only works in `List`. `reorderable()` works in stacks, grids and custom layouts. It needs two modifiers: one on the `ForEach`, one on the container.

```swift
struct Track: Identifiable {
    let id: UUID
    var title: String
}

@available(iOS 27, *)
struct TrackGrid: View {
    @State private var tracks: [Track] = []

    var body: some View {
        ScrollView {
            LazyVGrid(columns: [GridItem(.adaptive(minimum: 120))]) {
                ForEach(tracks) { track in
                    Text(track.title)
                }
                .reorderable()
            }
            .reorderContainer(for: Track.self) { difference in
                move(difference.sources, to: difference.destination.position)
            }
        }
    }

    private func move(
        _ ids: [Track.ID],
        to position: ReorderDifference<Track.ID, ReorderableSingleCollectionIdentifier>.Destination.Position
    ) {
        let moved = ids.compactMap { id in tracks.first { $0.id == id } }
        tracks.removeAll { ids.contains($0.id) }
        switch position {
        case .before(let id):
            let index = tracks.firstIndex { $0.id == id } ?? tracks.endIndex
            tracks.insert(contentsOf: moved, at: index)
        case .end:
            tracks.append(contentsOf: moved)
        @unknown default:
            tracks.append(contentsOf: moved)
        }
    }
}
```

- The difference carries identifiers, not indices. Look items up by ID so a sync that lands mid-drag does not move the wrong row.
- `Item.ID` must be `Sendable`.
- Sections that exchange items need `reorderable(collectionID:)` and `reorderContainer(for:in:…)`.

## Swipe actions outside List (27)

```swift
@available(iOS 27, *)
struct MessageStack: View {
    @State private var messages = ["Hello", "Welcome"]

    var body: some View {
        ScrollView {
            LazyVStack {
                ForEach(messages, id: \.self) { message in
                    Text(message)
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .padding()
                        .swipeActions {
                            Button("Delete", systemImage: "trash", role: .destructive) {
                                messages.removeAll { $0 == message }
                            }
                        }
                }
            }
        }
        .swipeActionsContainer()
    }
}
```

Without `swipeActionsContainer()` several rows can stay open at once. In a `List` the modifier does nothing, because the list already coordinates its rows.

## Toolbars that adapt to width (27)

```swift
@available(iOS 27, *)
struct EditorScreen: View {
    var body: some View {
        NavigationStack {
            ScrollView { Text("Document") }
                .navigationTitle("Draft")
                .toolbar {
                    ToolbarItem(placement: .topBarTrailing) {
                        Button("Format", systemImage: "textformat") { }
                    }
                    .visibilityPriority(.high)

                    ToolbarItem(placement: .topBarPinnedTrailing) {
                        Button("Done") { }
                    }

                    ToolbarOverflowMenu {
                        Button("Archive", systemImage: "archivebox") { }
                        Button("Delete", systemImage: "trash", role: .destructive) { }
                    }
                }
                .toolbarMinimizationBehavior(.onScrollDown, for: .navigationBar)
        }
    }
}
```

| Need | API |
|---|---|
| Keep an action visible as space shrinks | `.visibilityPriority(.high)` |
| Fix an action to the trailing edge | `.topBarPinnedTrailing` |
| Always put an action in the overflow menu | `ToolbarOverflowMenu` |
| Hide the bar while scrolling | `.toolbarMinimizationBehavior(_:for:)`, navigation bar only |

Do not hand-build an ellipsis menu for the same purpose: the system overflow menu merges with items that no longer fit.

## Prominent tab (27)

```swift
@available(iOS 27, *)
struct RootTabs: View {
    var body: some View {
        TabView {
            Tab("Library", systemImage: "books.vertical") { Text("Library") }
            Tab("Record", systemImage: "mic", role: .prominent) { Text("Record") }
        }
    }
}
```

Only one tab gets the prominent treatment. With no explicit prominent tab, a `.search` tab may receive it.

## Images with requests and caching (27)

`AsyncImage(request:)` takes a `URLRequest`, so headers and cache policy no longer require a custom loader.

```swift
@available(iOS 27, *)
struct Avatar: View {
    let url: URL
    let session: URLSession

    var body: some View {
        AsyncImage(request: URLRequest(url: url, cachePolicy: .returnCacheDataElseLoad)) { image in
            image.resizable().scaledToFill()
        } placeholder: {
            ProgressView()
        }
        .asyncImageURLSession(session)
    }
}
```

Create the session once and pass it down. A session created in `body` starts with an empty cache each time.

## Sheets that fade in (27)

```swift
@available(iOS 27, *)
struct QuickLookButton: View {
    @State private var isShown = false

    var body: some View {
        Button("Preview") { isShown = true }
            .sheet(isPresented: $isShown) {
                Text("Preview")
                    .presentationDetents([.medium])
                    .navigationTransition(.crossFade)
            }
    }
}
```

## Gesture input kinds (27)

Gestures can be limited to a finger, a pencil or a pointer, for example a canvas that draws with the pencil and scrolls with a finger. See `GestureInputKinds` and the matching gesture initializers.

## Parameterized previews

```swift
#Preview("Sizes", arguments: [DynamicTypeSize.medium, .accessibility3]) { size in
    Text("Hello")
        .dynamicTypeSize(size)
}
```

The canvas shows one preview per argument.

## Sources

- [SwiftUI updates](https://developer.apple.com/documentation/updates/swiftui)
- [Reordering items in lists, stacks, grids, and custom layouts](https://developer.apple.com/documentation/swiftui/reordering-items-in-lists-stacks-grids-and-custom-layouts)
- [Xcode 27 release notes](https://developer.apple.com/documentation/xcode-release-notes/xcode-27-release-notes)

Last reviewed: 2026-12-23 with Xcode 27.2.
