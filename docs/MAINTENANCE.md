# Maintenance and source policy

Apple platform guidance becomes stale quickly. Treat each Xcode, Swift, and OS release as a content-review event.

## Source priority

Use sources in this order:

1. Installed SDK declarations and compiler diagnostics.
2. Apple Developer Documentation and current Xcode documentation.
3. The Swift Programming Language, Swift.org migration guides, and accepted Swift Evolution proposals.
4. WWDC sessions and Apple sample code.
5. Community material only when primary sources do not explain observed behavior; label it as experience-based guidance.

Do not copy Apple documentation verbatim. Summarize the behavior and link to the primary source.

## Release audit

For every toolchain release:

1. Update the reviewed date and supported-version statement in `README.md`.
2. Search references for `deprecated`, `always`, `never`, explicit OS versions, and build-setting names.
3. Check API availability against the installed SDK.
4. Compile representative snippets for each changed framework on a macOS runner.
5. Test hardware-dependent behavior on the relevant physical devices.
6. Add routing cases for new skills or changed trigger boundaries.
7. Run `python scripts/validate_repository.py` and `python3 scripts/typecheck_snippets.py`. Update `DEVELOPER_DIR` in `.github/workflows/snippets.yml` first.

## Claim language

- Use **deprecated** only when the SDK/compiler marks an API deprecated.
- Use **preferred** for design or maintainability recommendations.
- Use **required** only for documented platform, compiler, signing, or protocol invariants.
- State deployment-target and hardware assumptions beside version-sensitive code.
- Provide a fallback or explicitly state that no fallback is supported.

## Baseline

Reviewed on 2026-12-23 with Xcode 27.2 and Swift 6.4. Examples target iOS 18 and later, and mark APIs that need iOS 26 or iOS 27. This statement is not a substitute for checking the user's installed toolchain.
