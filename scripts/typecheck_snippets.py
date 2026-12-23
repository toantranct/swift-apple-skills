#!/usr/bin/env python3
"""Type-check every Swift snippet in the references against the installed SDK.

Most snippets are fragments, so each one is tried as a file, a type member, a
view body, a view modifier and a function body, on iOS first and then on the
other platforms. The best result is kept. Errors caused by missing context
("cannot find 'viewModel' in scope") are ignored; errors that say the SDK does
not have the API, or has deprecated it, are reported. Missing types come
from the other snippets of the file, other missing names from placeholders.

"// ❌" marks code that is wrong on purpose. "// Before iOS 27" checks the snippet
against iOS 26, for code meant for older deployment targets.

    python3 scripts/typecheck_snippets.py            # report and fail on API errors
    python3 scripts/typecheck_snippets.py --only games --json out.json
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FENCE = re.compile(r"^([ \t]*)```swift[^\n]*\n(.*?)^[ \t]*```", re.S | re.M)
VERSION = os.environ.get("SDK_VERSION", "27.0")

PLATFORMS = {
    "ios": ("iphoneos", f"arm64-apple-ios{VERSION}"),
    "visionos": ("xros", f"arm64-apple-xros{VERSION}"),
    "macos": ("macosx", f"arm64-apple-macosx{VERSION}"),
    "watchos": ("watchos", f"arm64-apple-watchos{VERSION}"),
}
COMMON = ["Foundation", "SwiftUI", "Observation"]
IMPORTS = {
    "swiftui-modern": ["UIKit", "Combine", "Charts"],
    "swift-data-concurrency": ["SwiftData", "Combine", "CoreData"],
    "swift-location-weather": ["MapKit", "CoreLocation", "WeatherKit", "Charts"],
    "swift-media-audio": [
        "AVFoundation", "AVKit", "Accelerate", "SoundAnalysis", "ShazamKit", "Speech", "CoreMIDI",
        "CoreImage", "CoreImage.CIFilterBuiltins", "MetalKit", "UIKit", "Combine", "MediaPlayer",
        "CoreTransferable", "PhotosUI",
    ],
    "swift-spatial-intelligence": [
        "RealityKit", "ARKit", "RoomPlan", "AVFoundation", "Vision", "CoreML", "Combine", "UIKit",
        "QuickLook", "CoreImage", "VisionKit",
    ],
    "swift-games": ["RealityKit", "Combine", "GameController", "simd", "UIKit", "Metal"],
    "swift-foundation-models": ["FoundationModels", "UIKit", "Vision"],
    "swift-system-integration": [
        "WidgetKit", "AppIntents", "ActivityKit", "SwiftData", "UserNotifications", "HealthKit",
        "UIKit", "os",
    ],
    "swift-creative-canvas": ["PencilKit", "UIKit", "Metal", "MetalKit", "QuartzCore", "CoreGraphics"],
}
API_ERROR = re.compile(
    r"has no member|cannot find type '[A-Z]|was deprecated|is deprecated|unavailable|is only available in|"
    r"has been renamed|no exact matches|extra argument|missing argument|incorrect argument label|"
    r"does not conform to protocol|no such module|has no initializers|cannot be constructed|"
    r"cannot convert|is inaccessible|macro",
)
DIAG = re.compile(r"^(.+?):(\d+):(\d+): (error|warning): (.*)$")


def snippets(only: str | None):
    for path in sorted((ROOT / "skills").glob("*/**/*.md")):
        rel = path.relative_to(ROOT).as_posix()
        if only and only not in rel:
            continue
        text = path.read_text(encoding="utf-8")
        for n, m in enumerate(FENCE.finditer(text), 1):
            pad = m.group(1)
            body = "\n".join(l[len(pad):] if l.startswith(pad) else l for l in m.group(2).split("\n"))
            line = text.count("\n", 0, m.start()) + 2
            yield {"id": f"{rel}#{n}", "file": rel, "line": line, "code": body}


def wrong_on_purpose(code: str) -> set[int]:
    marked, wrong = set(), False
    for n, line in enumerate(code.split("\n"), 1):
        if "❌" in line:
            wrong = True
            if not line.strip().startswith("//"):
                marked.add(n)
                wrong = False
        elif "✅" in line:
            wrong = False
        if wrong:
            marked.add(n)
    return marked


def variants(code: str):
    lines = code.split("\n")
    own = [l for l in lines if re.match(r"\s*(@\w+ )?import ", l)]
    rest = "\n".join("" if l in own else l for l in lines)
    yield "file", own, "", rest, ""
    yield "member", own, "struct _Host { ", rest, "\n}"
    yield "viewmember", own, "struct _Host: View { ", rest, "\nvar body: some View { EmptyView() } }"
    yield "statements", own, "@MainActor func _host() async throws { ", rest, "\n}"
    yield "view", own, "@MainActor @ViewBuilder func _host() -> some View { ", rest, "\n}"
    yield "modifier", own, "@MainActor func _host() -> some View { Text(\"\")", "\n" + rest, "\n}"


STUB = """
@dynamicMemberLookup @dynamicCallable
struct _Stub: View, Identifiable, Hashable, @unchecked Sendable {
    nonisolated init() {}
    nonisolated var id: Int { 0 }
    var body: some View { EmptyView() }
    nonisolated subscript(dynamicMember name: String) -> _Stub { _Stub() }
    @discardableResult
    nonisolated func dynamicallyCall(withKeywordArguments arguments: KeyValuePairs<String, Any>) -> _Stub { _Stub() }
}
"""
# With placeholders in play, type mismatches say nothing about the SDK.
CASCADE = re.compile(r"_Stub|type 'Any'|type 'Hashable'|tuple type|value of type '\(|appendInterpolation|cannot convert|no exact matches|missing argument|does not conform|cannot be constructed")
MISSING = re.compile(r"cannot find (type )?'(\w+)' in scope")
MEMBER = re.compile(r"^(@State|@Binding|@Query|@Environment|@Namespace|@GestureState|override |var body)", re.M)
BEFORE = re.compile(r"// Before iOS (\d+)")


def brackets(code: str) -> str:
    code = re.sub(r'"""(.*?)"""', lambda m: "\n" * m.group(1).count("\n"), code, flags=re.S)
    code = re.sub(r"//[^\n]*", "", code)
    return re.sub(r'"(\\.|[^"\\\n])*"', "", code)


def declarations(code: str) -> dict[str, str]:
    """Top-level types a snippet declares, so other snippets of the file can use them."""
    found, lines, bare = {}, code.split("\n"), brackets(code).split("\n")
    start = None
    n = 0
    while n < len(bare):
        line = bare[n]
        if start is None and line.startswith("@"):
            start = n
        m = re.match(r"(?:@\w+(?:\([^)]*\))? )*(?:public |private |final |nonisolated |indirect )*"
                     r"(?:struct|class|enum|actor|protocol) (\w+)", line)
        if m:
            start, depth, end = n if start is None else start, 0, n
            while end < len(bare):
                depth += bare[end].count("{") - bare[end].count("}")
                if depth <= 0 and "{" in "".join(bare[n:end + 1]):
                    break
                end += 1
            found[m.group(1)] = "\n".join(lines[start:end + 1])
            n, start = end, None
        elif line and not line.startswith("@"):
            start = None
        n += 1
    return found


def chunks(code: str):
    """Split a snippet that mixes several fragments at blank lines and comments."""
    part, depth, first = [], 0, 1
    for n, (line, bare) in enumerate(zip(code.split("\n"), brackets(code).split("\n")), 1):
        if depth == 0 and (not line.strip() or line.startswith("//")):
            if part:
                yield first, "\n".join(part)
            part, first = [], n + 1
            continue
        part.append(line)
        depth = max(0, depth + sum(bare.count(c) for c in "{([") - sum(bare.count(c) for c in "})]"))
    if part:
        yield first, "\n".join(part)


def swiftc(source: str, platform: str, tmp: str, mode: str, parse_only=False, version=VERSION):
    sdk, target = PLATFORMS[platform]
    target = target.replace(VERSION, version)
    path = os.path.join(tmp, "Snippet.swift")
    with open(path, "w", encoding="utf-8") as f:
        f.write(source)
    cmd = ["xcrun", "--sdk", sdk, "swiftc", "-parse" if parse_only else "-typecheck", "-target", target,
           "-swift-version", mode, "-parse-as-library", "-module-name", "Snippet",
           "-module-cache-path", os.path.join(tempfile.gettempdir(), "snippet-modules"), path]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=240).stderr
    except subprocess.TimeoutExpired:
        return [(0, "error", "TIMEOUT")]
    found = []
    for line in out.splitlines():
        m = DIAG.match(line)
        if m and "Snippet.swift" in m.group(1):
            found.append((int(m.group(2)), m.group(4), m.group(5)))
    return found


PORTABLE = {
    "visionos": {"RealityKit", "ARKit", "UIKit", "PencilKit", "GameController", "SwiftData", "WidgetKit", "AppIntents",
                 "FoundationModels", "Combine", "AVFoundation", "CoreML", "Vision", "MapKit", "CoreLocation", "simd"},
    "macos": {"RealityKit", "SwiftData", "WidgetKit", "AppIntents", "FoundationModels", "Combine", "AVFoundation",
              "CoreML", "Vision", "MapKit", "CoreLocation", "WeatherKit", "simd", "Metal", "MetalKit"},
    "watchos": {"SwiftData", "WidgetKit", "AppIntents", "Combine", "MapKit", "CoreLocation", "WeatherKit", "simd"},
}


def typecheck(shape, platform, base, types, tmp, mode, version):
    """Type-check one shape, supplying missing names until only real findings are left."""
    name, own, head, body, tail = shape
    mods = [m for m in base if platform == "ios" or m in COMMON or m in PORTABLE[platform]]
    prelude = "\n".join([f"import {m}" for m in mods] + own)
    offset, length = prelude.count("\n") + 1, (head + body + tail).count("\n") + 1
    extra, known = "", set()
    for _ in range(5):
        diags = swiftc(prelude + "\n" + head + body + tail + "\n" + extra, platform, tmp, mode, version=version)
        needed = {m.group(2) for _, _, t in diags for m in [MISSING.search(t)] if m} - known
        if not needed:
            break
        known |= needed
        for missing in sorted(needed):
            if missing in types:
                extra += "\n" + types[missing]
            elif not missing.startswith("_"):
                if "struct _Stub" not in extra:
                    extra += STUB
                extra += f"\nnonisolated(unsafe) let {missing} = _Stub()"
    diags = [(l - offset, k, t) for l, k, t in diags if offset < l <= offset + length]
    return diags, bool(extra)


def check_code(code, base, types, tmp, mode):
    before = BEFORE.search(code)
    # There is no iOS 19 to 25.
    version = {"26": "18.0"}.get(before.group(1), f"{int(before.group(1)) - 1}.0") if before else VERSION
    skip = wrong_on_purpose(code)
    shapes = []
    for shape in variants(code):
        errors = swiftc("".join(shape[2:]), "ios", tmp, mode, True, version)
        if not any(k == "error" for _, k, _ in errors):
            shapes.append(shape)
    if not shapes:
        return None
    # Code that declares its own types is a file. Trying other shapes could hide its errors.
    if shapes[0][0] == "file" and declarations(code) and not MEMBER.search(brackets(code)):
        shapes = shapes[:1]
    best = None
    for platform in PLATFORMS:
        if before and platform != "ios":
            break
        for shape in shapes:
            diags, supplied = typecheck(shape, platform, base, types, tmp, mode, version)
            diags = [d for d in diags if d[0] not in skip]
            api = [d for d in diags if API_ERROR.search(d[2]) and not MISSING.search(d[2])
                   and not (supplied and CASCADE.search(d[2]))]
            errors = sum(k == "error" for _, k, _ in diags)
            no_module = any("no such module" in d[2] for d in diags)
            score = (no_module, errors > 0, errors, len(api), supplied)
            if best is None or score < best[0]:
                best = (score, shape[0], platform, diags, api, supplied)
        if not best[4]:
            break
    score, name, platform, diags, api, supplied = best
    status = "api" if api else "context" if score[1] else "ok"
    return {"shape": name, "platform": platform, "diags": diags, "api": api, "status": status}


def check(item, mode, types):
    skill = item["file"].split("/")[1]
    base = COMMON + IMPORTS.get(skill, [])
    code = re.sub(r"\{ *\.\.\. *\}", "{ }", item["code"])
    types = {k: v for k, v in types.items() if k not in declarations(code)}
    with tempfile.TemporaryDirectory() as tmp:
        result = check_code(code, base, types, tmp, mode)
        if result:
            return {**item, **result}
        skip, merged = wrong_on_purpose(code), []
        for first, part in chunks(code):
            if first in skip:
                continue
            result = check_code(part, base, types, tmp, mode)
            if result is None:
                errors = swiftc(part, "ios", tmp, mode, True)
                return {**item, "shape": None, "platform": None, "status": "syntax", "api": [],
                        "diags": [(l + first - 1, k, t) for l, k, t in errors] or [(first, "error", "does not parse")]}
            for key in ("diags", "api"):
                result[key] = [(l + first - 1, k, t) for l, k, t in result[key]]
            merged.append(result)
        if not merged:
            return {**item, "shape": "skipped", "platform": None, "status": "ok", "api": [], "diags": []}
        order = ["ok", "context", "api"]
        return {**item, "shape": "parts", "platform": merged[0]["platform"],
                "status": max((m["status"] for m in merged), key=order.index),
                "api": sum((m["api"] for m in merged), []), "diags": sum((m["diags"] for m in merged), [])}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only")
    ap.add_argument("--json")
    ap.add_argument("--shard", default="1/1")
    ap.add_argument("--swift-version", default="5")
    ap.add_argument("--verbose", action="store_true", help="also list errors caused by missing context")
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 3)
    args = ap.parse_args()
    k, n = map(int, args.shard.split("/"))
    everything = list(snippets(args.only))
    types: dict[str, dict[str, str]] = {}
    for s in everything:
        for name, text in declarations(s["code"]).items():
            types.setdefault(s["file"], {}).setdefault(name, text)
    items = [s for i, s in enumerate(everything) if i % n == k - 1]
    with cf.ThreadPoolExecutor(args.jobs) as pool:
        results = list(pool.map(lambda s: check(s, args.swift_version, types.get(s["file"], {})), items))
    counts: dict[str, int] = {}
    for r in results:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
        if r["status"] in ("api", "syntax"):
            print(f"\n{r['file']}:{r['line']} [{r['status']}, {r['shape']}, {r['platform']}]")
            for line, kind, text in (r.get("api") or r["diags"])[:8]:
                print(f"  line {r['line'] + max(line, 1) - 1}: {kind}: {text}")
        elif args.verbose and r["status"] == "context":
            print(f"\n{r['file']}:{r['line']} [context, {r['shape']}, {r['platform']}]")
            for line, kind, text in [d for d in r["diags"] if d[1] == "error"][:3]:
                print(f"  ~ {r['line'] + max(line, 1) - 1}: {text[:160]}")
    print("\nSummary:", ", ".join(f"{v} {k}" for k, v in sorted(counts.items())))
    if args.json:
        Path(args.json).write_text(json.dumps(results, indent=1), encoding="utf-8")
    return 1 if counts.get("api") or counts.get("syntax") else 0


if __name__ == "__main__":
    sys.exit(main())
