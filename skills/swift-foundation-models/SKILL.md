---
name: swift-foundation-models
description: Implement and review on-device Apple intelligence features with the Foundation Models framework and related local ML APIs. Use for SystemLanguageModel availability, LanguageModelSession, guided generation, @Generable schemas, streaming, tool calling, session lifecycle, refusal and error handling, Private Cloud Compute, image prompts, dynamic profiles, custom LanguageModel providers, Apple Intelligence eligibility, privacy, and iOS 26 and 27 availability gating. Also use to decide when Vision or Core ML is a better fit than a language model.
---

# Swift Foundation Models

Design for model unavailability and constrained on-device behavior before designing the happy path.

## Workflow

1. Confirm OS availability, Apple Intelligence eligibility, device support, language support, and the offline requirement.
2. Read `references/foundation-models-reference.md` for the iOS 26 API and patterns. Read `references/foundation-models-27.md` when the project builds with Xcode 27, handles `GenerationError`, sends images, or needs a model other than the on-device one.
3. Prefer guided generation for structured output and constrain tool permissions to the minimum required.
4. Define UI states for unavailable, downloading/not ready, responding, refused, canceled, and failed outcomes.
5. Keep private data on device unless an explicitly separate network path is designed and disclosed.
6. Validate availability and behavior on supported hardware; do not rely on a simulator-only result.

## Guardrails

- Gate every framework use by deployment availability and runtime model availability.
- Do not claim the on-device model has live web knowledge.
- Keep prompts and generated content within product safety and privacy requirements.
- Re-test prompts on each major OS release: the on-device model changes with the OS.
- Use Vision/Core ML for deterministic perception or custom-model tasks when they fit better.
