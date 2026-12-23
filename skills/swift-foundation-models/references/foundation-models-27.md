# Foundation Models in the 27 SDKs

Read together with `foundation-models-reference.md`, which covers the iOS 26 API. Everything here needs iOS 27, macOS 27 or visionOS 27.

## Check first

- **The on-device model changes when a person updates the OS.** A prompt tuned on iOS 26 can answer differently on iOS 27. Keep a small set of prompts with expected results and run it on both.
- `LanguageModelSession.GenerationError` is deprecated. Errors are now split into three types, see below.
- The session is no longer tied to one model: anything that conforms to `LanguageModel` works.

## Choosing a model

| Model | Use when | Cost |
|---|---|---|
| `SystemLanguageModel` | Short, private, offline tasks | None, on device |
| `PrivateCloudComputeLanguageModel` | Longer context or deeper reasoning | Needs a network, has a quota, and Apple must grant the `com.apple.developer.private-cloud-compute` entitlement |
| A `LanguageModel` from a package | Your own server or another provider | Set by that provider. Tell people that data leaves the device |

```swift
import FoundationModels

@available(iOS 27, *)
func makeSession(needsDeepReasoning: Bool) -> LanguageModelSession {
    let cloud = PrivateCloudComputeLanguageModel()
    if needsDeepReasoning, cloud.isAvailable {
        return LanguageModelSession(model: cloud)
    }
    return LanguageModelSession(model: SystemLanguageModel.default)
}
```

Check availability of the model you will use. The on-device model can be ready while Private Cloud Compute is not, and the reverse.

## Errors

| Type | Meaning | Typical response |
|---|---|---|
| `LanguageModelError` | Any model: context too long, refusal, guardrail, rate limit, timeout | Shorten, rephrase or wait |
| `SystemLanguageModel.Error` | On-device model: assets not available | Offer the feature later |
| `LanguageModelSession.Error` | Misuse: concurrent requests, transcript changed while responding | Fix the code |

```swift
import FoundationModels

func message(for error: any Error) -> String {
    if #available(iOS 27, *) {
        switch error {
        case LanguageModelError.contextSizeExceeded: return "That is too long. Try a shorter text."
        case LanguageModelError.refusal, LanguageModelError.guardrailViolation: return "I can't help with that."
        case LanguageModelError.rateLimited: return "Please try again in a moment."
        case SystemLanguageModel.Error.assetsUnavailable: return "The model is still downloading."
        default: return "Something went wrong."
        }
    }
    return "Something went wrong."
}
```

An app that still supports iOS 26 keeps its `GenerationError` handling in the fallback branch.

## Images in a prompt

```swift
import FoundationModels

@available(iOS 27, *)
@Generable
struct FridgeContents {
    @Guide(description: "Food items visible in the photo")
    var items: [String]
}

@available(iOS 27, *)
func readFridge(photo: CGImage) async throws -> [String] {
    let session = LanguageModelSession()
    let response = try await session.respond(generating: FridgeContents.self) {
        "List every food item in this photo."
        Attachment(photo)
    }
    return response.content.items
}
```

- `Attachment` accepts Core Graphics, Core Image and pixel-buffer images, or a file URL. The framework scales and converts them, so do not resize first.
- Pass the orientation for camera images. A sideways photo lowers accuracy.
- Name attachments with `.label("receipt")` when a tool has to refer to one of several.
- For exact text, give the session Vision's `OCRTool`. It does not run in Simulator.

## Changing behaviour during a session

A dynamic profile picks the instructions, tools and options from the current state, without starting a new session and losing the transcript.

```swift
import FoundationModels

@available(iOS 27, *)
struct WritingProfile: LanguageModelSession.DynamicProfile {
    var isBrainstorming: Bool

    var body: some LanguageModelSession.DynamicProfile {
        if isBrainstorming {
            Profile {
                Instructions { "Offer varied, surprising ideas." }
            }
            .temperature(0.9)
        } else {
            Profile {
                Instructions { "Correct grammar. Change nothing else." }
            }
            .temperature(0.1)
            .historyTransform { Array($0.suffix(10)) }
        }
    }
}
```

List tools next to `Instructions` inside the profile, so each mode offers only the tools it needs. `historyTransform` trims what is sent to the model. The session's own transcript stays complete.

## Tool calling mode

`GenerationOptions.ToolCallingMode` is `allowed` by default. `required` forces a tool call, and it needs a way out: switch back to `allowed` after the first call or throw from the tool. Otherwise the model keeps calling tools and never answers.

## Sources

- [Foundation Models updates](https://developer.apple.com/documentation/updates/foundationmodels)
- [Analyzing images with multimodal prompting](https://developer.apple.com/documentation/foundationmodels/analyzing-images-with-multimodal-prompting)
- [Updating prompts for new model versions](https://developer.apple.com/documentation/foundationmodels/updating-prompts-for-new-model-versions)

Last reviewed: 2026-12-23 with Xcode 27.2.
