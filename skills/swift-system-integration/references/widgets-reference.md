# Widgets & Live Activities Reference

Widgets are archived snapshots on a timeline, NOT live views. They render once, get archived, and the system displays the snapshot. Use App Groups to share data between app and widget.

## Widget Setup

### 1. Create Widget Target

Add a Widget Extension target. This creates a separate binary — it cannot access main app data directly.

### 2. App Groups (Required for Data Sharing)

Both the main app AND the widget target must have the same App Group entitlement:

```xml
<!-- In both targets' .entitlements file -->
<key>com.apple.security.application-groups</key>
<array>
    <string>group.com.yourapp.shared</string>
</array>
```

See capabilities-entitlements.md for entitlements file setup.

## Basic Widget

```swift
import WidgetKit
import SwiftUI

struct SimpleEntry: TimelineEntry {
    let date: Date
    let title: String
    let value: String
}

struct Provider: TimelineProvider {
    func placeholder(in context: Context) -> SimpleEntry {
        SimpleEntry(date: Date(), title: "Loading...", value: "--")
    }

    func getSnapshot(in context: Context, completion: @escaping (SimpleEntry) -> Void) {
        let entry = SimpleEntry(date: Date(), title: "Tasks", value: "5 remaining")
        completion(entry)
    }

    func getTimeline(in context: Context, completion: @escaping (Timeline<SimpleEntry>) -> Void) {
        let data = UserDefaults(suiteName: "group.com.yourapp.shared")
        let title = data?.string(forKey: "widgetTitle") ?? "Tasks"
        let value = data?.string(forKey: "widgetValue") ?? "0"

        let entry = SimpleEntry(date: Date(), title: title, value: value)
        let nextUpdate = Calendar.current.date(byAdding: .hour, value: 1, to: Date())!
        let timeline = Timeline(entries: [entry], policy: .after(nextUpdate))
        completion(timeline)
    }
}

struct MyWidgetView: View {
    var entry: SimpleEntry

    var body: some View {
        VStack(alignment: .leading) {
            Text(entry.title)
                .font(.headline)
            Text(entry.value)
                .font(.title.bold())
        }
        .containerBackground(.fill.tertiary, for: .widget)
    }
}

@main
struct MyWidget: Widget {
    let kind = "MyWidget"

    var body: some WidgetConfiguration {
        StaticConfiguration(kind: kind, provider: Provider()) { entry in
            MyWidgetView(entry: entry)
        }
        .configurationDisplayName("My Widget")
        .description("Shows current status.")
        .supportedFamilies([.systemSmall, .systemMedium])
    }
}
```

## AppIntentTimelineProvider (iOS 17+)

Async alternative to TimelineProvider — uses async methods and supports App Intents for user configuration:

```swift
import AppIntents

struct MyWidgetIntent: WidgetConfigurationIntent {
    static let title: LocalizedStringResource = "Tasks"

    @Parameter(title: "Category")
    var category: String?
}

struct ConfigurableProvider: AppIntentTimelineProvider {
    func placeholder(in context: Context) -> SimpleEntry {
        SimpleEntry(date: Date(), title: "Loading...", value: "--")
    }

    func snapshot(for configuration: MyWidgetIntent, in context: Context) async -> SimpleEntry {
        SimpleEntry(date: Date(), title: "Tasks", value: "5 remaining")
    }

    func timeline(for configuration: MyWidgetIntent, in context: Context) async -> Timeline<SimpleEntry> {
        let title = configuration.category ?? "All"
        let entry = SimpleEntry(date: Date(), title: title, value: "3 items")
        return Timeline(entries: [entry], policy: .after(Date().addingTimeInterval(3600)))
    }
}
```

Use AppIntentConfiguration instead of StaticConfiguration when using this provider.

## Data Sharing Between App and Widget

```swift
// ✅ In main app — write to shared UserDefaults
let shared = UserDefaults(suiteName: "group.com.yourapp.shared")!
shared.set("5 tasks", forKey: "widgetValue")

// Tell widget to refresh
import WidgetKit
WidgetCenter.shared.reloadAllTimelines()

// ❌ WRONG — Widget CANNOT see this
UserDefaults.standard.set("5 tasks", forKey: "widgetValue")
```

### File Sharing via App Group Container

```swift
let containerURL = FileManager.default.containerURL(
    forSecurityApplicationGroupIdentifier: "group.com.yourapp.shared"
)!
let fileURL = containerURL.appendingPathComponent("data.json")

// Main app writes
try data.write(to: fileURL)

// Widget reads in TimelineProvider
let data = try Data(contentsOf: fileURL)
```

### SwiftData with App Groups

**Prerequisite — shared model types.** The widget is a separate binary, so your `@Model` types must be compiled into *both* targets: put them in a framework or Swift package that both link, or give the model source files membership in both targets. `groupContainer` only points the two processes at the same store file; it does not make the app's model types visible to the widget. Without shared types the widget cannot open the store at all.

```swift
// Compiled into BOTH targets (framework, package, or dual file membership)
@Model final class TodoItem {
    var title: String = ""
    var isDone: Bool = false
    init(title: String) { self.title = title }
}

let config = ModelConfiguration(
    groupContainer: .identifier("group.com.yourapp.shared")
)
let container = try ModelContainer(for: TodoItem.self, configurations: config)
```

**First-launch gotcha.** `groupContainer` places the store under `Library/Application Support/` inside the group container, but a newly created App Group container has no such directory. Create it before opening the store, otherwise the first `ModelContainer(for:configurations:)` logs `NSCocoaErrorDomain 512` ("Failed to create file") and succeeds only via an internal recovery pass.

```swift
if let group = FileManager.default.containerURL(
    forSecurityApplicationGroupIdentifier: "group.com.yourapp.shared"
) {
    try? FileManager.default.createDirectory(
        at: group.appending(path: "Library/Application Support"),
        withIntermediateDirectories: true
    )
}
```

**If you cannot share model types,** share the raw records — not a precomputed view of the current state. A snapshot the app writes for *today* goes stale the moment the day rolls over: the midnight timeline reload re-reads the same file, the widget has no way to recompute, and it renders empty or wrong content until the app is next launched. Write the underlying records (JSON in the group container is fine) and derive the current state inside `getTimeline`, where the code runs at the entry's own date.

## Timeline Refresh Policies

| Policy | Behavior |
|---|---|
| .atEnd | Request new timeline when last entry expires |
| .after(Date) | Request new timeline after specific time |
| .never | Don't auto-refresh (manual only via WidgetCenter) |

```swift
// Refresh every 30 minutes
let timeline = Timeline(entries: entries, policy: .after(
    Date().addingTimeInterval(30 * 60)
))

// Never auto-refresh — only when app calls reloadAllTimelines()
let timeline = Timeline(entries: [entry], policy: .never)
```

### Manual Refresh from App

```swift
// Reload all widgets
WidgetCenter.shared.reloadAllTimelines()

// Reload specific widget
WidgetCenter.shared.reloadTimelines(ofKind: "MyWidget")
```

Widget refreshes are unlimited while the app is in the foreground. Background refreshes have a system-managed budget based on usage patterns.

## Widget Families

```swift
struct TasksWidget: Widget {
    var body: some WidgetConfiguration {
        StaticConfiguration(kind: "Tasks", provider: Provider()) { entry in
            Text(entry.title)
                .containerBackground(.fill.tertiary, for: .widget)
        }
        .supportedFamilies([
            .systemSmall,       // 2×2 grid square
            .systemMedium,      // 4×2 wide rectangle
            .systemLarge,       // 4×4 large square
            .systemExtraLarge,  // iPad only
            .accessoryCircular, // Lock Screen circular
            .accessoryRectangular, // Lock Screen rectangular
            .accessoryInline,   // Lock Screen inline text
        ])
    }
}
```

### Adapting Layout by Family

```swift
struct MyWidgetView: View {
    @Environment(\.widgetFamily) var family
    var entry: SimpleEntry

    var body: some View {
        switch family {
        case .systemSmall:
            CompactView(entry: entry)
        case .systemMedium:
            WideView(entry: entry)
        default:
            FullView(entry: entry)
        }
    }
}
```

### Prevent Background Removal

```swift
// Keep the container background even in StandBy or Smart Stack
.containerBackgroundRemovable(false)
```

## Interactive Widgets (iOS 17+)

Buttons and Toggles work in widgets via App Intents:

```swift
import AppIntents

struct ToggleTaskIntent: AppIntent {
    static var title: LocalizedStringResource = "Toggle Task"

    @Parameter(title: "Task ID")
    var taskID: String

    // The system needs the empty initializer, the widget needs the other one.
    init() {}

    init(taskID: String) {
        self.taskID = taskID
    }

    func perform() async throws -> some IntentResult {
        let shared = UserDefaults(suiteName: "group.com.yourapp.shared")!
        let key = "task_\(taskID)_completed"
        shared.set(!shared.bool(forKey: key), forKey: key)

        WidgetCenter.shared.reloadAllTimelines()
        return .result()
    }
}

// In widget view
Button(intent: ToggleTaskIntent(taskID: task.id)) {
    Image(systemName: task.isCompleted ? "checkmark.circle.fill" : "circle")
}
```

## Live Activities & Dynamic Island

### Required Info.plist key — do this first

Live Activities are **opt-in via Info.plist on the main app target**. Without it, everything below compiles cleanly and silently does nothing: `ActivityAuthorizationInfo().areActivitiesEnabled` is `false` and `Activity.request(...)` throws `ActivityAuthorizationError.attributesNotFound` / `.deniedByUser`. This is the single most common "my Live Activity never appears" cause, and it produces no compiler diagnostic.

```xml
<!-- Main app target's Info.plist (NOT the widget extension's) -->
<key>NSSupportsLiveActivities</key>
<true/>

<!-- Only if you push updates more often than the system budget allows -->
<key>NSSupportsLiveActivitiesFrequentUpdates</key>
<true/>
```

With `GENERATE_INFOPLIST_FILE = YES`, the equivalent build setting is `INFOPLIST_KEY_NSSupportsLiveActivities = YES`. With a checked-in `Info.plist`, add the key to the file — the build setting is ignored.

Always gate on the runtime check as well; the user can disable Live Activities per-app in Settings:

```swift
guard ActivityAuthorizationInfo().areActivitiesEnabled else { return }
```

### Define Attributes

```swift
import ActivityKit

struct DeliveryAttributes: ActivityAttributes {
    public struct ContentState: Codable, Hashable {
        var status: String
        var estimatedArrival: Date
        var driverName: String
    }

    var orderNumber: String    // Static data (set once)
}
```

### Start Activity

```swift
let attributes = DeliveryAttributes(orderNumber: "12345")
let state = DeliveryAttributes.ContentState(
    status: "On the way",
    estimatedArrival: Date().addingTimeInterval(1800),
    driverName: "John"
)

let activity = try Activity.request(
    attributes: attributes,
    content: .init(state: state, staleDate: nil),
    pushType: nil    // Use .token for push updates from server
)

// Get push token for server-driven updates
if let pushToken = activity.pushToken {
    sendTokenToServer(pushToken)
}
```

### Update Activity

```swift
let newState = DeliveryAttributes.ContentState(
    status: "Arriving",
    estimatedArrival: Date().addingTimeInterval(300),
    driverName: "John"
)
await activity.update(.init(state: newState, staleDate: nil))
```

### End Activity

```swift
// Dismissal policies: .default, .immediate, .after(Date)
await activity.end(.init(state: finalState, staleDate: nil), dismissalPolicy: .default)
```

### Observe Active Activities

```swift
// List all active activities of a type
for activity in Activity<DeliveryAttributes>.activities {
    print("Order: \(activity.attributes.orderNumber), state: \(activity.content.state.status)")
}

// Check if Live Activities are enabled
let authInfo = ActivityAuthorizationInfo()
if authInfo.areActivitiesEnabled {
    // Start activity
}
```

### Live Activity View

```swift
struct DeliveryLiveActivity: Widget {
    var body: some WidgetConfiguration {
        ActivityConfiguration(for: DeliveryAttributes.self) { context in
            // Lock Screen / banner view
            VStack {
                Text("Order #\(context.attributes.orderNumber)")
                    .font(.headline)
                Text(context.state.status)
                Text(context.state.estimatedArrival, style: .timer)
            }
            .padding()
        } dynamicIsland: { context in
            DynamicIsland {
                DynamicIslandExpandedRegion(.leading) {
                    Image(systemName: "box.truck.fill")
                }
                DynamicIslandExpandedRegion(.trailing) {
                    Text(context.state.estimatedArrival, style: .timer)
                }
                DynamicIslandExpandedRegion(.bottom) {
                    Text(context.state.status)
                }
            } compactLeading: {
                Image(systemName: "box.truck.fill")
            } compactTrailing: {
                Text(context.state.estimatedArrival, style: .timer)
            } minimal: {
                Image(systemName: "box.truck.fill")
            }
        }
    }
}
```

### Content State Size Limit

Live Activity content state is limited to 4KB encoded. Keep data minimal:

```swift
// ❌ Too much data
struct ContentState: Codable, Hashable {
    var fullOrderDetails: [OrderItem]    // Could exceed 4KB
    var allMessages: [String]
}

// ✅ Minimal data
struct ContentState: Codable, Hashable {
    var status: String
    var eta: Date
    var itemCount: Int
}
```

## Control Center Widgets (iOS 18+)

Buttons and Toggles for Control Center, Lock Screen, and Action button:

```swift
import WidgetKit
import AppIntents

// Toggle control
struct CaffeineControl: ControlWidget {
    var body: some ControlWidgetConfiguration {
        StaticControlConfiguration(kind: "CaffeineToggle") {
            ControlWidgetToggle(
                "Caffeine",
                isOn: CaffeineValueProvider.shared.isEnabled,
                action: ToggleCaffeineIntent()
            ) { isOn in
                Image(systemName: isOn ? "cup.and.saucer.fill" : "cup.and.saucer")
            }
        }
        .displayName("Caffeine Mode")
    }
}

// Button control
struct TimerControl: ControlWidget {
    var body: some ControlWidgetConfiguration {
        StaticControlConfiguration(kind: "StartTimer") {
            ControlWidgetButton(action: StartTimerIntent()) {
                Label("Start Timer", systemImage: "timer")
            }
        }
    }
}
```

## Anti-Patterns

| Anti-Pattern | Fix |
|---|---|
| Network calls in widget view | Fetch data in TimelineProvider.getTimeline() |
| UserDefaults.standard in widget | Use UserDefaults(suiteName: "group.xxx") |
| Missing WidgetCenter.reloadAllTimelines() after data change | Always call after updating shared data |
| Missing .containerBackground | Required for iOS 17+ widgets |
| Heavy images in widget | Keep assets small, use SF Symbols when possible |
| Forgetting App Groups entitlement on widget target | Must be on BOTH main app AND widget extension |
| Live Activity ContentState > 4KB | Keep only essential data in ContentState |
