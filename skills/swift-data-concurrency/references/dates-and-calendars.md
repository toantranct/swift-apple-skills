# Dates, Calendar Days, and Time Zones

Any feature built on "days" — streaks, habit trackers, journals, contribution heat maps, daily goals, reminders — depends on a correct model of what a *calendar day* is. Getting this wrong produces bugs that pass code review, pass a simulator smoke test, and then fail for users in another time zone or on one specific night of the year.

Everything here is verifiable with a unit test that pins `Calendar.timeZone`. Write those tests.

## The three rules

1. **A calendar day is a `Calendar` concept, not an arithmetic one.** Never derive a day boundary from epoch seconds.
2. **Re-derive after every date shift.** Adding a day to a `Date` can land on a non-midnight instant.
3. **Store the day the way you query it.** If you compare with the user's local calendar, normalize with that same calendar on write.

---

## Anti-pattern 1 — flooring epoch seconds to get "midnight"

```swift
// ❌ This is UTC midnight, not the user's midnight
let day = Date(timeIntervalSince1970: floor(date.timeIntervalSince1970 / 86400) * 86400)

// ...then read back with the local calendar
Calendar.current.isDate(day, inSameDayAs: Date())   // false almost everywhere
```

At UTC−7, flooring "now" yields an instant that is **the previous local day at 17:00**. The write and the read disagree, so a "mark complete" never registers, `toggle` can never undo, and every streak reads zero — while any local `@State` checkmark in the row still flips, so the UI looks like it works.

It is also wrong on DST days, where a local day is 23 or 25 hours, not 86400 seconds.

```swift
// ✅ Let Calendar decide where the day starts
let day = Calendar.current.startOfDay(for: date)
```

**Test for this:** run the same logic under `America/Los_Angeles`, `Asia/Tokyo`, and `UTC`. If the results differ, the model is wrong.

---

## Anti-pattern 2 — chaining `date(byAdding:)` without re-normalizing

```swift
// ❌ cursor drifts and never recovers
var cursor = calendar.startOfDay(for: start)
while cursor <= today {
    if completedDays.contains(cursor) { streak += 1 }
    cursor = calendar.date(byAdding: .day, value: 1, to: cursor)!
}
```

`date(byAdding:)` preserves wall-clock time where it can. In regions whose DST transition happens **at midnight** — Santiago, Havana, Beirut, Tehran, and others — 00:00 does not exist on the transition day, so the result is 01:00. Because the result is reused as the next anchor, the cursor stays at 01:00 for every subsequent iteration. Exact-equality lookups (`Set<Date>.contains`) then miss every later day.

```swift
// ✅ re-derive start-of-day on every step
cursor = calendar.startOfDay(for: calendar.date(byAdding: .day, value: 1, to: cursor)!)
```

Better still, compare days semantically rather than by instant equality:

```swift
completions.contains { calendar.isDate($0.day, inSameDayAs: cursor) }
```

---

## Anti-pattern 3 — assuming `Calendar.weekday` is 1 = Monday

`Calendar.component(.weekday, from:)` returns **1 = Sunday** through 7 = Saturday, in the Gregorian calendar, regardless of locale. `Calendar.firstWeekday` affects how weeks are *grouped*, not what `.weekday` returns.

```swift
// ❌ off by one for all seven days
enum DayOfWeek: Int { case monday = 1, tuesday, wednesday, thursday, friday, saturday, sunday }
let today = DayOfWeek(rawValue: calendar.component(.weekday, from: Date()))!
```

A habit scheduled for Monday fires on Sunday, and the widget repeats the same mistake, so app and widget agree while both are wrong.

```swift
// ✅ match Calendar's numbering explicitly
enum Weekday: Int, CaseIterable {
    case sunday = 1, monday, tuesday, wednesday, thursday, friday, saturday

    static func current(_ calendar: Calendar = .current, at date: Date = .now) -> Weekday {
        Weekday(rawValue: calendar.component(.weekday, from: date))!
    }
}
```

For display, take names from the calendar rather than hardcoding them — `calendar.weekdaySymbols` is index 0 = Sunday, and `shortWeekdaySymbols` is already localized. To render a week in the user's preferred order, rotate by `calendar.firstWeekday - 1`.

Sort weekday sets numerically, never alphabetically: `["Mon","Wed","Fri"].sorted()` renders "Fri, Mon, Wed".

---

## Two workable storage models

### A. Store an absolute `Date`, normalized on write

Simplest, and correct as long as write and read use the same calendar.

```swift
@Model final class Completion {
    var day: Date            // always Calendar.current.startOfDay
    init(day: Date, calendar: Calendar = .current) {
        self.day = calendar.startOfDay(for: day)
    }
}
```

Caveat: the stored instant is tied to the time zone in which it was recorded. A user who records a completion in Tokyo and then flies to Los Angeles may see it land on the adjacent calendar day. Acceptable for many apps; not acceptable for streaks the user will scrutinize.

### B. Store the calendar day itself

Immune to time-zone travel and to DST by construction, because there is no instant to drift.

```swift
struct DayKey: Hashable, Codable, Comparable, Sendable {
    let year: Int, month: Int, day: Int

    init(_ date: Date, calendar: Calendar = .current) {
        let c = calendar.dateComponents([.year, .month, .day], from: date)
        (year, month, day) = (c.year!, c.month!, c.day!)
    }

    static var today: DayKey { DayKey(.now) }

    func date(in calendar: Calendar = .current) -> Date {
        calendar.date(from: DateComponents(year: year, month: month, day: day))
            ?? calendar.startOfDay(for: .now)
    }

    /// Re-derives components each step, so it cannot drift across a DST boundary.
    func adding(days: Int, in calendar: Calendar = .current) -> DayKey {
        guard days != 0,
              let shifted = calendar.date(byAdding: .day, value: days, to: date(in: calendar))
        else { return self }
        return DayKey(shifted, calendar: calendar)
    }

    static func < (a: DayKey, b: DayKey) -> Bool {
        (a.year, a.month, a.day) < (b.year, b.month, b.day)
    }
}
```

Prefer B whenever days are the primary unit of meaning. It is also cheap to persist and trivially `Sendable`, so it crosses isolation boundaries and reaches a widget extension without ceremony.

---

## "Today" in a long-lived view

`Date()` read once and stored in `@State` goes stale if the app stays foregrounded past midnight. The user then marks *yesterday* complete.

```swift
// ✅ recompute on activation, and don't cache it deeper than you must
@Environment(\.scenePhase) private var scenePhase

.onChange(of: scenePhase) { _, phase in
    if phase == .active { store.refreshToday() }
}
```

The same applies in a widget: compute "today" inside `getTimeline` from the entry's own date rather than reading a value the app precomputed earlier. A widget that renders a snapshot the app wrote yesterday shows stale content after the midnight reload and cannot recover until the app is next launched.

---

## Heat maps and week grids

- Align the grid to `calendar.firstWeekday`, not to "84 days ago". Otherwise the column headers only match the data when today happens to fall on the first weekday.
- Decide explicitly whether the range ends **today** or **yesterday**; an exclusive `0..<84` range from `now - 12.weeks` silently omits today, so completing a habit appears to do nothing.
- Render cells beyond today as empty placeholders, not as missed days.

---

## Testing

Never test day logic with `Calendar.current` alone — it hides every bug on this page.

```swift
func makeCalendar(_ tz: String) -> Calendar {
    var c = Calendar(identifier: .gregorian)
    c.timeZone = TimeZone(identifier: tz)!
    return c
}

// Minimum matrix worth covering
let zones = [
    "UTC",
    "America/Los_Angeles",   // large negative offset
    "Asia/Tokyo",            // large positive offset
    "Asia/Kathmandu",        // :45 offset
    "America/Santiago",      // DST transition at midnight
    "Australia/Lord_Howe",   // 30-minute DST shift
]
```

Assert on `DayKey`/day-component values, not on `Date` equality.
