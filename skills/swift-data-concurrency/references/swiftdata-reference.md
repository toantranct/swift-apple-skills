# SwiftData Reference

Apple's native persistence framework using @Model classes and declarative @Query in SwiftUI. Built on Core Data, designed for SwiftUI.

## @Model Definition

@Model classes do not need final. On iOS 26+, @Model supports class inheritance. On iOS 18, subclassing @Model classes is not supported — keep them standalone.

```swift
import SwiftData

@Model
class TodoItem {
    var title: String
    var isCompleted: Bool
    var createdAt: Date
    var notes: String?

    init(title: String, isCompleted: Bool = false, notes: String? = nil) {
        self.title = title
        self.isCompleted = isCompleted
        self.createdAt = Date()
        self.notes = notes
    }
}
```

## @Attribute Options

```swift
@Model
class User {
    @Attribute(.unique) var email: String
    @Attribute(.externalStorage) var profileImage: Data?
    @Attribute(.transformable(by: "ColorTransformer")) var favoriteColor: UIColor?
    @Attribute(.spotlight) var name: String
    @Attribute(.preserveValueOnDeletion) var deletedAt: Date?

    init(email: String, name: String) {
        self.email = email
        self.name = name
    }
}
```

| Attribute | Effect |
|---|---|
| .unique | Upsert on conflict (NOT supported with CloudKit) |
| .externalStorage | Store large data (images) as separate file |
| .spotlight | Index for Spotlight search |
| .preserveValueOnDeletion | Keep value in history after delete (iOS 18+) |
| .originalName("oldName") | Rename property without migration |
| .codable | Store any `Codable` type through its own encoding, including types you do not control (27 SDKs) |

## @Transient — Excluded from Persistence

```swift
@Model
class Item {
    var name: String
    @Transient var isSelected: Bool = false    // Not saved to disk

    init(name: String) { self.name = name }
}
```

## Model Inheritance (iOS 26+)

Subclass @Model classes for shared properties. Each subclass needs its own `@available` line, even when the app already targets iOS 26:

```swift
@Model
class MediaItem {
    var title: String
    var dateAdded: Date

    init(title: String) {
        self.title = title
        self.dateAdded = Date()
    }
}

@available(iOS 26, *)
@Model
class Song: MediaItem {
    var artist: String
    var duration: TimeInterval

    init(title: String, artist: String, duration: TimeInterval) {
        self.artist = artist
        self.duration = duration
        super.init(title: title)
    }
}

@available(iOS 26, *)
@Model
class Podcast: MediaItem {
    var host: String
    var episodeNumber: Int

    init(title: String, host: String, episodeNumber: Int) {
        self.host = host
        self.episodeNumber = episodeNumber
        super.init(title: title)
    }
}
```

Register all model types explicitly — subclasses are NOT included automatically:

```swift
.modelContainer(for: [MediaItem.self, Song.self, Podcast.self])
```

Query by base class returns all subclasses. Query by subclass returns only that type.

## Relationships

### One-to-Many

```swift
@Model
class Folder {
    var name: String
    @Relationship(deleteRule: .cascade) var notes: [Note] = []

    init(name: String) {
        self.name = name
    }
}

@Model
class Note {
    var title: String
    var content: String
    var folder: Folder?    // Inverse is automatic

    init(title: String, content: String, folder: Folder? = nil) {
        self.title = title
        self.content = content
        self.folder = folder
    }
}
```

### Delete Rules

| Rule | Behavior |
|---|---|
| .cascade | Delete parent → delete all children |
| .nullify | Delete parent → set children's reference to nil (default) |
| .deny | Prevent deletion if children exist |
| .noAction | Delete parent, leave orphaned children |

### Many-to-Many

```swift
@Model
class Tag {
    var name: String
    var items: [Item] = []

    init(name: String) { self.name = name }
}

@Model
class Item {
    var title: String
    var tags: [Tag] = []

    init(title: String) { self.title = title }
}
```

## #Unique — Compound Unique Constraints (iOS 18+)

```swift
@Model
class Flight {
    #Unique<Flight>([\.airline, \.flightNumber, \.date])

    var airline: String
    var flightNumber: Int
    var date: Date
    var gate: String?

    init(airline: String, flightNumber: Int, date: Date) {
        self.airline = airline
        self.flightNumber = flightNumber
        self.date = date
    }
}
```

On conflict, SwiftData upserts (updates existing record instead of inserting a duplicate).

## ModelContainer Setup

### In SwiftUI App

```swift
@main
struct MyApp: App {
    var body: some Scene {
        WindowGroup {
            ContentView()
        }
        .modelContainer(for: [TodoItem.self, Folder.self, Note.self])
    }
}
```

### Custom Configuration

```swift
let config = ModelConfiguration(
    "MyStore",
    schema: Schema([TodoItem.self]),
    isStoredInMemoryOnly: false,
    allowsSave: true,
    groupContainer: .identifier("group.com.myapp.shared")
)
let container = try ModelContainer(for: TodoItem.self, configurations: config)
```

### In-Memory for Previews

```swift
#Preview {
    ContentView()
        .modelContainer(for: TodoItem.self, inMemory: true)
}
```

## @Query in SwiftUI

### Basic Query

```swift
struct TodoItemListView: View {
    @Query var items: [TodoItem]

    var body: some View {
        List(items) { item in
            TodoItemRow(item: item)
        }
    }
}
```

### Sorted Query

```swift
@Query(sort: \TodoItem.createdAt, order: .reverse) var items: [TodoItem]

// Multiple sort descriptors
@Query(sort: [
    SortDescriptor(\TodoItem.isCompleted),
    SortDescriptor(\TodoItem.createdAt, order: .reverse)
]) var items: [TodoItem]
```

### Filtered Query with #Predicate

```swift
@Query(filter: #Predicate<TodoItem> { !$0.isCompleted })
var activeItems: [TodoItem]

// With parameter — use init
struct FolderNotesView: View {
    @Query var notes: [Note]

    init(folder: Folder) {
        let folderName = folder.name
        _notes = Query(
            filter: #Predicate<Note> { $0.folder?.name == folderName },
            sort: \Note.title
        )
    }
}
```

### #Expression — Reusable Predicate Components (iOS 18+)

```swift
let isActive = #Expression<TodoItem, Bool> { item in
    !item.isCompleted
}

let activeItems = #Predicate<TodoItem> { item in
    isActive.evaluate(item)
}
```

### Animation

```swift
@Query(sort: \TodoItem.createdAt, animation: .default) var items: [TodoItem]
```

### Sectioned Query (27 SDKs)

`sectionBy` groups results without a second pass in the view. The result type is `SectionedResults`.

```swift
@Model
final class Recipe {
    var name: String
    var cuisine: String

    init(name: String, cuisine: String) {
        self.name = name
        self.cuisine = cuisine
    }
}

@available(iOS 27, *)
struct RecipeList: View {
    @Query(sort: \Recipe.name, sectionBy: \Recipe.cuisine)
    private var recipes: SectionedResults<Recipe, String>

    var body: some View {
        List {
            ForEach(recipes) { section in
                Section(section.title) {
                    ForEach(section) { recipe in
                        Text(recipe.name)
                    }
                }
            }
        }
    }
}
```

The section key becomes the first sort key, so sections appear in key order and each one is contiguous.

## ModelContext Operations

### Insert

```swift
@Environment(\.modelContext) private var modelContext

func addItem(title: String) {
    let item = TodoItem(title: title)
    modelContext.insert(item)
}
```

### Delete

```swift
func deleteItem(_ item: TodoItem) {
    modelContext.delete(item)
}
```

### Fetch with Descriptor

```swift
func fetchActiveItems() throws -> [TodoItem] {
    let descriptor = FetchDescriptor<TodoItem>(
        predicate: #Predicate { !$0.isCompleted },
        sortBy: [SortDescriptor(\.createdAt, order: .reverse)]
    )
    return try modelContext.fetch(descriptor)
}

// With limit
var descriptor = FetchDescriptor<TodoItem>()
descriptor.fetchLimit = 10
descriptor.fetchOffset = 20
```

### Batch Delete

```swift
func deleteCompleted() throws {
    try modelContext.delete(model: TodoItem.self, where: #Predicate { $0.isCompleted })
    try modelContext.save()    // Batch delete requires explicit save
}
```

Note: Unlike single-object delete(), batch deletion only applies to the database after save() is called. Only batch delete is supported natively — no batch insert or update.

### Count Without Fetching

```swift
let count = try modelContext.fetchCount(FetchDescriptor<TodoItem>(
    predicate: #Predicate { !$0.isCompleted }
))
```

### Enumerate for Large Datasets

Use enumerate() to process large result sets in batches without loading all objects at once:

```swift
let descriptor = FetchDescriptor<TodoItem>()
try modelContext.enumerate(descriptor, batchSize: 500) { item in
    if item.isCompleted { totalCompleted += 1 }
}
```

Parameters: batchSize (default 5000), allowEscapingMutations: true to permit changes during enumeration.

## #Index — Faster Queries (iOS 18+)

```swift
@Model
class Note {
    #Index<Note>([\.createdAt], [\.title, \.createdAt])

    var title: String
    var createdAt: Date

    init(title: String, createdAt: Date = .now) {
        self.title = title
        self.createdAt = createdAt
    }
}
```

Add #Index on properties used frequently in #Predicate or SortDescriptor.

## History Tracking (iOS 18+)

Track inserts, updates, and deletions across transactions:

```swift
var historyDescriptor = HistoryDescriptor<DefaultHistoryTransaction>()
if let lastToken {
    historyDescriptor.predicate = #Predicate { transaction in
        transaction.token > lastToken
    }
}
let transactions = try modelContext.fetchHistory(historyDescriptor)

for transaction in transactions {
    for change in transaction.changes {
        let modelID = change.changedPersistentIdentifier

        switch change {
        case .insert(_ as DefaultHistoryInsert<TodoItem>):
            print("Inserted: \(modelID)")
        case .update(_ as DefaultHistoryUpdate<TodoItem>):
            print("Updated: \(modelID)")
        case .delete(_ as DefaultHistoryDelete<TodoItem>):
            print("Deleted: \(modelID)")
        default: break
        }
    }
}

// Save token for next fetch
if let newToken = transactions.last?.token {
    // persist newToken for incremental history fetching
}
```

Use with .preserveValueOnDeletion to access property values after deletion.

## Observing Outside SwiftUI (27 SDKs)

`@Query` works only in views. `ResultsObserver` gives a view model or a controller the same live results, and replaces re-fetching after every save.

```swift
@Model
final class Reminder {
    var title: String
    var isDone: Bool

    init(title: String, isDone: Bool = false) {
        self.title = title
        self.isDone = isDone
    }
}

@available(iOS 27, *)
@MainActor
@Observable
final class ReminderModel {
    private let observer: ResultsObserver<Reminder, Never>

    init(context: ModelContext) throws {
        observer = try ResultsObserver<Reminder, Never>(
            filterBy: #Predicate { !$0.isDone },
            sortBy: [SortDescriptor(\.title)],
            modelContext: context
        )
    }

    var openCount: Int { observer.results.count }
}
```

Use `HistoryObserver` when only changes from elsewhere matter, such as a widget, an extension or CloudKit. It increments `eventCounter` when relevant history arrives.

## Preventing N+1 Queries

```swift
// ❌ SLOW: 1 query + N queries for each relationship access
let notes = try modelContext.fetch(FetchDescriptor<Note>())
for note in notes {
    print(note.folder?.name)    // Separate query each time
}

// ✅ FAST: Prefetch relationships
var descriptor = FetchDescriptor<Note>()
descriptor.relationshipKeyPathsForPrefetching = [\.folder]
let notes = try modelContext.fetch(descriptor)
```

## CloudKit Integration

### Enable Sync

```swift
let config = ModelConfiguration(
    cloudKitDatabase: .automatic
)
let container = try ModelContainer(for: TodoItem.self, configurations: config)
```

### CloudKit Constraints

Every property needs a default value or must be optional:

```swift
// ❌ Won't sync — non-optional without default
@Model class Item {
    var name: String
}

// ✅ Works with CloudKit
@Model class Item {
    var name: String = ""
    var count: Int = 0
    var details: String?

    init() {}
}
```

Unique constraints (@Attribute(.unique)) are NOT supported with CloudKit sync.

## Crossing Isolation Boundaries — @ModelActor

This is where SwiftData and Swift 6 strict concurrency collide, and it is the most common source of hard-to-fix diagnostics.

**Two rules to internalize:**

1. **`ModelContext` is not `Sendable`.** It belongs to exactly one isolation domain. Never capture a view's `@Environment(\.modelContext)` inside a `Task.detached`, pass it to another actor, or store it in a non-isolated type.
2. **`@Model` classes are not `Sendable` either.** A fetched model object cannot cross an isolation boundary. What *can* cross is its `PersistentIdentifier`, which is `Sendable` — hand off the ID and re-fetch on the other side.

### When you need background work

Use `@ModelActor`. The macro gives the actor its own executor and a private `ModelContext` bound to that actor, plus an `init(modelContainer:)`.

```swift
@ModelActor
actor ImportActor {
    func importItems(_ titles: [String]) throws {
        for title in titles {
            modelContext.insert(TodoItem(title: title))
        }
        try modelContext.save()
    }
}

// Call site — pass the CONTAINER, never a context
let importer = ImportActor(modelContainer: container)
try await importer.importItems(titles)
```

`ModelContainer` **is** `Sendable`, so passing it across isolation domains is safe. That is the intended hand-off.

### Returning results

Do not return `@Model` objects from an actor method — that is exactly the boundary violation the checker flags. Return `PersistentIdentifier` values or plain `Sendable` structs.

```swift
@ModelActor
actor SearchActor {
    // ❌ won't compile: TodoItem is not Sendable
    // func find(_ text: String) throws -> [TodoItem]

    // ✅ PersistentIdentifier is Sendable
    func findIDs(matching text: String) throws -> [PersistentIdentifier] {
        let descriptor = FetchDescriptor<TodoItem>(
            predicate: #Predicate { $0.title.contains(text) }
        )
        return try modelContext.fetch(descriptor).map(\.persistentModelID)
    }
}

// Back on the main actor, re-fetch through the local context
@MainActor
func resolve(_ ids: [PersistentIdentifier], in context: ModelContext) -> [TodoItem] {
    ids.compactMap { context.model(for: $0) as? TodoItem }
}
```

### Do not reach for escape hatches

`@unchecked Sendable` on a model, `nonisolated(unsafe)` on a context, or `@preconcurrency import SwiftData` will silence the compiler and leave a real data race in place. If the checker reports a context or model crossing a boundary, the boundary is the bug — move the work into a `@ModelActor` instead of suppressing the diagnostic.

### When you do *not* need this

An app whose writes all happen from SwiftUI does not need a `@ModelActor` at all. `@Query` plus the main-actor `modelContext` is correct and simpler. Reach for `@ModelActor` when there is genuine background work: bulk import, migration passes, sync, or long-running batch operations.

## Schema Migration

`SKILL.md` treats persisted-schema changes as migrations, not ordinary refactors. Additive changes (new optional property, new property with a default) are handled by lightweight migration automatically. Anything else — renaming, changing a type, splitting or merging models, adding a uniqueness constraint — needs an explicit plan.

```swift
enum SchemaV1: VersionedSchema {
    static let versionIdentifier = Schema.Version(1, 0, 0)
    static var models: [any PersistentModel.Type] { [TodoItem.self] }

    @Model final class TodoItem {
        var title: String = ""
        init(title: String) { self.title = title }
    }
}

enum SchemaV2: VersionedSchema {
    static let versionIdentifier = Schema.Version(2, 0, 0)
    static var models: [any PersistentModel.Type] { [TodoItem.self] }

    @Model final class TodoItem {
        var title: String = ""
        var priority: Int = 0          // additive → lightweight
        init(title: String) { self.title = title }
    }
}

enum TodoMigrationPlan: SchemaMigrationPlan {
    static var schemas: [any VersionedSchema.Type] { [SchemaV1.self, SchemaV2.self] }
    static var stages: [MigrationStage] {
        [.lightweight(fromVersion: SchemaV1.self, toVersion: SchemaV2.self)]
    }
}

let container = try ModelContainer(
    for: SchemaV2.TodoItem.self,
    migrationPlan: TodoMigrationPlan.self
)
```

Use `.custom(fromVersion:toVersion:willMigrate:didMigrate:)` when data has to be transformed — for example deduplicating rows before adding a uniqueness constraint. `@Attribute(.originalName:)` handles a plain property rename inside a lightweight stage; it does not remove the need for a versioned schema once the app has shipped.

## Common Patterns

### ViewModel with SwiftData

```swift
@MainActor
@Observable
final class TodoItemViewModel {
    private let modelContext: ModelContext

    var searchText = ""

    init(modelContext: ModelContext) {
        self.modelContext = modelContext
    }

    func addItem(title: String) {
        let item = TodoItem(title: title)
        modelContext.insert(item)
    }

    func deleteItem(_ item: TodoItem) {
        modelContext.delete(item)
    }
}
```

### Passing ModelContext to ViewModel

```swift
struct ContentView: View {
    @Environment(\.modelContext) private var modelContext
    @State private var viewModel: TodoItemViewModel?

    var body: some View {
        Group {
            if let viewModel {
                TodoEditor(viewModel: viewModel)
            }
        }
        .onAppear {
            viewModel = TodoItemViewModel(modelContext: modelContext)
        }
    }
}
```

## Anti-Patterns

| Anti-Pattern | Fix |
|---|---|
| Creating ModelContainer in every view | Create once at app root with .modelContainer(for:) |
| Using @Query in ViewModel | @Query is SwiftUI-only. Use modelContext.fetch() in ViewModels |
| Forgetting default values for CloudKit | All properties need defaults or optionals |
| Explicit modelContext.save() everywhere | SwiftData auto-saves. Only call save() for batch ops or when you need immediate persistence |
| @Attribute(.unique) with CloudKit | Not supported. Use manual deduplication |
| Heavy computation in #Predicate | Keep predicates simple. Filter complex logic in Swift after fetch |
| Always marking @Model as final | Not required. Omit final if you need inheritance (iOS 26+) |
