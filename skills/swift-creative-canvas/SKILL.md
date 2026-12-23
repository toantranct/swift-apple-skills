---
name: swift-creative-canvas
description: Design, implement, and optimize drawing, painting, handwriting, and creative-canvas apps on Apple platforms. Use for PencilKit, Apple Pencil and Pencil Pro input, UIKit touch coalescing and prediction, PKCanvasView bridging, handwriting recognition, Metal brush rendering, layers, blend modes, undo/redo, tiled canvases, stroke persistence, latency, 120 Hz rendering, and Procreate-style app architecture.
---

# Swift Creative Canvas

Choose the rendering and input stack from product requirements rather than starting with a custom engine.

## Workflow

1. Identify required platforms, Pencil features, latency target, canvas size, layer count, export formats, and editing model.
2. Read `references/pencil-touch-reference.md` for input pipelines and PencilKit tradeoffs.
3. Read `references/canvas-app-plan.md` for a custom Metal-backed architecture.
4. Prefer PencilKit when its rendering and data model satisfy the product; adopt a custom Metal engine only for requirements PencilKit cannot meet.
5. Separate input sampling, stroke modeling, rendering, persistence, and SwiftUI controls.
6. Validate latency, memory, undo behavior, background/foreground transitions, and large documents on target hardware.

## Guardrails

- Keep high-frequency input and rendering away from broad SwiftUI invalidation.
- Make coordinate transforms, scale, zoom, and document-space storage explicit.
- Use recoverable, versioned document persistence before adding advanced brushes.
- Measure 120 Hz behavior on hardware that supports it.
