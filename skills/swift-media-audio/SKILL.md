---
name: swift-media-audio
description: Build, debug, and optimize Apple media-processing features in Swift. Use for AVAudioEngine graphs, recording, playback, real-time audio taps, FFT and vDSP analysis, SoundAnalysis, ShazamKit, Speech, Core MIDI, Core Image filters, image pipelines, audio visualization, session routing, latency, and real-time safety. Use when permissions, device routes, formats, or performance affect media behavior.
---

# Swift Media and Audio

Protect the real-time path and establish media formats before composing the pipeline.

## Workflow

1. Identify platform, device routes, input/output formats, latency constraints, and permission requirements.
2. Read `references/avaudioengine-reference.md` for graph construction and audio-session behavior.
3. Read `references/audio-analysis-reference.md` for FFT, classification, recognition, or transcription.
4. Read `references/coremidi-reference.md` for MIDI transport and timing.
5. Read `references/coreimage-reference.md` for image filters and GPU-backed processing.
6. Use `references/audio-patterns.md` for end-to-end recipes only after selecting the underlying framework.
7. Test interruptions, route changes, denied permission, format mismatch, backgrounding, and device performance.

## Guardrails

- Avoid allocation, locks, logging, and UI mutation on real-time audio callbacks.
- Make audio-session category and mode explicit when behavior depends on them.
- Do not assume simulator audio, Bluetooth latency, or sample rates match a device.
- Reuse expensive contexts and buffers only when their ownership is safe.
