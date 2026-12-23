---
name: swift-spatial-intelligence
description: Build and debug camera, augmented reality, spatial-computing, and visual-intelligence features on Apple platforms. Use for ARKit sessions, RealityKit entities and components, visionOS RealityView, RoomPlan scans, LiDAR and TrueDepth capability checks, camera capture, Vision requests, Core ML inference, object tracking, anchors, scene reconstruction, and camera-plus-particle experiences.
---

# Swift Spatial Intelligence

Separate sensing, inference, rendering, and UI state before writing code.

## Workflow

1. Identify platform, physical hardware, camera permissions, minimum OS, and fallback experience.
2. Read `references/arkit-reference.md` and `references/ar-patterns.md` for session configuration and device constraints.
3. Read `references/realitykit-reference.md` for rendering, entities, components, systems, and visionOS.
4. Read `references/roomplan-reference.md` for room capture and export.
5. Read `references/vision-ml-reference.md` for Vision or Core ML.
6. Read `references/camera-vision-particles.md` only for the combined smart-camera pattern.
7. Test on supported hardware and handle interruption, tracking loss, thermal pressure, and denied permissions.

## Guardrails

- Use capability APIs rather than device-name allowlists.
- Keep heavy inference and asset loading away from frame-critical callbacks.
- Make coordinate-space conversions explicit.
- Treat simulator previews as structural checks, not AR/camera validation.
