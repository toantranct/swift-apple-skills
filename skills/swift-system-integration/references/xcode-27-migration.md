# Moving a project to Xcode 27

Check these before changing any feature code. Baseline: Xcode 27.2, Swift 6.4.

## Blocks the app or the build

| Item | What happens | What to do |
|---|---|---|
| UIKit scene life cycle | Built with the 27 SDK, an app that has not adopted it **fails to launch** on iOS, iPadOS, tvOS, visionOS 27 and Mac Catalyst 27 | Add `UIApplicationSceneManifest`, or implement `application(_:configurationForConnecting:options:)`. SwiftUI `App` projects already comply |
| Host Mac | Xcode 27 runs only on Apple silicon with macOS 26.6 or later | Update CI images too. On GitHub Actions use the `xcode-27` runner |
| `-ld_classic` | The old linker is gone and the flag is rejected | Remove it from `OTHER_LDFLAGS` |
| Duplicate Clang module names | The dependency scanner can now report an error | Rename or remove the vendored module map |
| Property with an `init` accessor and a literal default | No longer compiles if the getter comes first | Declare the `init` accessor before `get` |

### Scene manifest

Test this first on an older UIKit project. iOS 26 logs `UIScene lifecycle will soon be required` for apps that will break.

```xml
<key>UIApplicationSceneManifest</key>
<dict>
    <key>UIApplicationSupportsMultipleScenes</key>
    <false/>
    <key>UISceneConfigurations</key>
    <dict>
        <key>UIWindowSceneSessionRoleApplication</key>
        <array>
            <dict>
                <key>UISceneConfigurationName</key>
                <string>Default Configuration</string>
                <key>UISceneDelegateClassName</key>
                <string>$(PRODUCT_MODULE_NAME).SceneDelegate</string>
            </dict>
        </array>
    </dict>
</dict>
```

```swift
final class SceneDelegate: UIResponder, UIWindowSceneDelegate {
    var window: UIWindow?

    func scene(
        _ scene: UIScene,
        willConnectTo session: UISceneSession,
        options connectionOptions: UIScene.ConnectionOptions
    ) {
        guard let windowScene = scene as? UIWindowScene else { return }
        let window = UIWindow(windowScene: windowScene)
        window.rootViewController = UIViewController()
        window.makeKeyAndVisible()
        self.window = window
    }
}
```

Move work out of the app delegate as well: once scenes are adopted, foreground, background and URL-opening events arrive at the scene delegate.

## Deprecated

| API | Replacement |
|---|---|
| `PreviewProvider` and its modifiers | `#Preview` |
| On Demand Resources, `NSBundleResourceRequest` | Background Assets |

## Build settings

- With `MACOSX_DEPLOYMENT_TARGET` at 27.0, `ARCHS_STANDARD` no longer contains `x86_64`. Add it to `ARCHS` only if the app still ships for Intel. Universal builds work back to macOS 12.

## Tests

- `swift test --maximum-repetitions 20 --repeat-until fail` repeats only the test cases that still match, which makes flaky tests cheap to reproduce.
- An XCTest assertion inside a Swift Testing test, or the reverse, now appears as a runtime issue when it fails. The test plan setting is *Swift Testing and XCTest Interoperability*.
- `XCUIVoiceOverService` drives VoiceOver from UI tests.

## Sources

- [Xcode 27 release notes](https://developer.apple.com/documentation/xcode-release-notes/xcode-27-release-notes)
- [Transitioning to the UIKit scene-based life cycle](https://developer.apple.com/documentation/uikit/transitioning-to-the-uikit-scene-based-life-cycle)

Last reviewed: 2026-12-23.
