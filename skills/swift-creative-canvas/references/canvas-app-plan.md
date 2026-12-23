# Building a Procreate-Style Canvas App — Complete Instruction Plan

This document is a step-by-step blueprint for building a GPU-accelerated drawing/painting app with layers, blend modes, brush engine, and 120fps rendering using Metal.

---

## Architecture Overview

```
┌──────────────────────────────────────────────────────┐
│                     SwiftUI App                       │
│  ┌────────────────┐  ┌─────────────────────────────┐ │
│  │  Tool Picker   │  │   Layer Panel (sidebar)     │ │
│  │  (brush, eraser│  │   - thumbnail per layer     │ │
│  │   color, size, │  │   - opacity slider          │ │
│  │   opacity)     │  │   - blend mode picker       │ │
│  └────────────────┘  │   - visibility toggle       │ │
│                      │   - reorder (drag)          │ │
│                      └─────────────────────────────┘ │
│  ┌──────────────────────────────────────────────────┐│
│  │          Metal Canvas View (MTKView)             ││
│  │  ┌────────────────────────────────────────────┐  ││
│  │  │  Layer N  [MTLTexture] ──────────┐         │  ││
│  │  │  Layer 2  [MTLTexture] ──────────┤ Blend   │  ││
│  │  │  Layer 1  [MTLTexture] ──────────┤ Comp.   │  ││
│  │  │  Background [MTLTexture] ────────┘ Shader  │  ││
│  │  │               │                            │  ││
│  │  │               ▼                            │  ││
│  │  │  Output → CAMetalLayer → Screen (120fps)   │  ││
│  │  └────────────────────────────────────────────┘  ││
│  │  Viewport Transform (pinch/zoom/rotate)          ││
│  └──────────────────────────────────────────────────┘│
│  ┌──────────────────────────────────────────────────┐│
│  │  Input Pipeline                                  ││
│  │  UITouch → coalesced → predicted → spline →     ││
│  │  stamp positions → Metal compute → layer texture ││
│  └──────────────────────────────────────────────────┘│
└──────────────────────────────────────────────────────┘
```

---

## Apple SDKs Required

| SDK | Role | Import |
|-----|------|--------|
| **Metal** | GPU rendering: canvas textures, brush compositing, layer blending, display | `import Metal` |
| **MetalKit** | MTKView for display, texture loading | `import MetalKit` |
| **UIKit Touch** | Touch input: force, azimuth, altitude, coalesced/predicted | `import UIKit` |
| **PencilKit** | Optional: turnkey drawing for simple apps | `import PencilKit` |
| **Core Image** | Image filters (blur, sharpen, color adjust) on layers | `import CoreImage` |
| **Core Graphics** | Bezier math, path tessellation, brush stamp generation | `import CoreGraphics` |
| **simd** | Vector/matrix math for transforms | `import simd` |
| **Accelerate** | Bulk pixel operations, color space math | `import Accelerate` |
| **Core Haptics** | Apple Pencil Pro squeeze/roll haptic feedback | `import CoreHaptics` |
| **PhotosUI** | Image import from photo library | `import PhotosUI` |
| **UniformTypeIdentifiers** | Custom file format, document-based app | `import UniformTypeIdentifiers` |

---

## Phase 1: Metal Canvas Foundation

**SDKs:** Metal, MetalKit, UIKit

### Step 1.1 — MTKView + SwiftUI Integration

The canvas is an `MTKView` wrapped for SwiftUI via `UIViewRepresentable`. The MTKView drives the render loop at the display's refresh rate (120fps on ProMotion iPads).

```swift
import SwiftUI
import MetalKit

struct MetalCanvasView: UIViewRepresentable {
    var canvasState: CanvasState

    func makeUIView(context: Context) -> MTKView {
        let mtkView = MTKView()
        mtkView.device = MTLCreateSystemDefaultDevice()
        mtkView.delegate = context.coordinator
        mtkView.preferredFramesPerSecond = 120
        mtkView.enableSetNeedsDisplay = false // continuous rendering
        mtkView.isPaused = false
        mtkView.colorPixelFormat = .bgra8Unorm
        mtkView.clearColor = MTLClearColor(red: 1, green: 1, blue: 1, alpha: 1)

        // Touch handling
        mtkView.isMultipleTouchEnabled = true
        mtkView.isUserInteractionEnabled = true

        context.coordinator.setupMetal(device: mtkView.device!)
        return mtkView
    }

    func updateUIView(_ uiView: MTKView, context: Context) {}

    func makeCoordinator() -> CanvasRenderer {
        CanvasRenderer(canvasState: canvasState)
    }
}
```

### Step 1.2 — Metal Device & Pipeline Setup

Every Metal app needs: device → command queue → pipeline states → textures → render loop.

```swift
class CanvasRenderer: NSObject, MTKViewDelegate {
    var device: MTLDevice!
    var commandQueue: MTLCommandQueue!
    var renderPipelineState: MTLRenderPipelineState!
    var computePipelineState: MTLComputePipelineState!

    let canvasState: CanvasState

    init(canvasState: CanvasState) {
        self.canvasState = canvasState
        super.init()
    }

    func setupMetal(device: MTLDevice) {
        self.device = device
        self.commandQueue = device.makeCommandQueue()!

        let library = device.makeDefaultLibrary()!

        // Render pipeline: draws the final composited image to screen
        let rpd = MTLRenderPipelineDescriptor()
        rpd.vertexFunction = library.makeFunction(name: "vertexPassthrough")
        rpd.fragmentFunction = library.makeFunction(name: "fragmentComposite")
        rpd.colorAttachments[0].pixelFormat = .bgra8Unorm
        // Enable alpha blending on the output
        rpd.colorAttachments[0].isBlendingEnabled = true
        rpd.colorAttachments[0].rgbBlendOperation = .add
        rpd.colorAttachments[0].alphaBlendOperation = .add
        rpd.colorAttachments[0].sourceRGBBlendFactor = .one
        rpd.colorAttachments[0].sourceAlphaBlendFactor = .one
        rpd.colorAttachments[0].destinationRGBBlendFactor = .oneMinusSourceAlpha
        rpd.colorAttachments[0].destinationAlphaBlendFactor = .oneMinusSourceAlpha
        renderPipelineState = try! device.makeRenderPipelineState(descriptor: rpd)

        // Compute pipeline: stamps brush onto layer texture
        let brushFunction = library.makeFunction(name: "brushStampKernel")!
        computePipelineState = try! device.makeComputePipelineState(function: brushFunction)
    }

    // MTKViewDelegate — called every frame
    func draw(in view: MTKView) {
        guard let drawable = view.currentDrawable,
              let rpd = view.currentRenderPassDescriptor else { return }

        let commandBuffer = commandQueue.makeCommandBuffer()!

        // 1. Composite all layers into output
        let encoder = commandBuffer.makeRenderCommandEncoder(descriptor: rpd)!
        encoder.setRenderPipelineState(renderPipelineState)
        // Bind layer textures and draw fullscreen quad
        // ... (see Phase 4: Layers and Compositing)
        encoder.endEncoding()

        commandBuffer.present(drawable)
        commandBuffer.commit()
    }

    func mtkView(_ view: MTKView, drawableSizeWillChange size: CGSize) {
        // Handle resize
    }
}
```

### Step 1.3 — Canvas Texture Creation

Each layer is an offscreen `MTLTexture`. The canvas resolution is independent of the view size (e.g., 4096x4096 canvas displayed in a 1024x1024 view).

```swift
func createCanvasTexture(width: Int, height: Int) -> MTLTexture {
    let descriptor = MTLTextureDescriptor.texture2DDescriptor(
        pixelFormat: .rgba16Float,  // 16-bit float for HDR / precision
        width: width,
        height: height,
        mipmapped: false
    )
    descriptor.usage = [.shaderRead, .shaderWrite, .renderTarget]
    descriptor.storageMode = .private // GPU-only for performance
    return device.makeTexture(descriptor: descriptor)!
}
```

**Pixel format choice:**
- `.rgba8Unorm` — 8-bit per channel, 4 bytes per pixel. Good for most apps.
- `.rgba16Float` — 16-bit float per channel, 8 bytes per pixel. HDR-capable, better for blending precision. Procreate uses this.
- `.rgba32Float` — 32-bit float, 16 bytes per pixel. Overkill for most cases.

**Memory math:** 4096x4096 canvas at rgba16Float = 4096 × 4096 × 8 bytes = **128 MB per layer**. 10 layers = 1.28 GB. This is why memory management matters.

---

## Phase 2: Touch Input Pipeline

**SDKs:** UIKit (UITouch, UIGestureRecognizer)

### Step 2.1 — Capturing Touch Events

Override touch methods on a UIView subclass (or the MTKView itself). The key insight: `coalescedTouches(for:)` gives you ALL touch samples between frames (up to 240Hz on iPad Pro with Apple Pencil), and `predictedTouches(for:)` gives you estimated future points to reduce perceived latency.

```swift
class CanvasTouchView: MTKView {
    var currentStroke: StrokeData?
    weak var strokeDelegate: StrokeDelegate?

    override func touchesBegan(_ touches: Set<UITouch>, with event: UIEvent?) {
        guard let touch = touches.first else { return }
        currentStroke = StrokeData()

        let point = createStrokePoint(from: touch)
        currentStroke?.points.append(point)
        strokeDelegate?.strokeBegan(currentStroke!)
    }

    override func touchesMoved(_ touches: Set<UITouch>, with event: UIEvent?) {
        guard let touch = touches.first, var stroke = currentStroke else { return }

        // Get ALL sub-frame touch samples (240Hz with Apple Pencil)
        let coalescedTouches = event?.coalescedTouches(for: touch) ?? [touch]
        for coalescedTouch in coalescedTouches {
            let point = createStrokePoint(from: coalescedTouch)
            stroke.points.append(point)
        }

        // Get predicted future points for lower latency display
        let predictedTouches = event?.predictedTouches(for: touch) ?? []
        let predictions = predictedTouches.map { createStrokePoint(from: $0) }

        currentStroke = stroke
        strokeDelegate?.strokeMoved(stroke, predicted: predictions)
    }

    override func touchesEnded(_ touches: Set<UITouch>, with event: UIEvent?) {
        guard let stroke = currentStroke else { return }
        strokeDelegate?.strokeEnded(stroke)
        currentStroke = nil
    }

    override func touchesCancelled(_ touches: Set<UITouch>, with event: UIEvent?) {
        currentStroke = nil
        strokeDelegate?.strokeCancelled()
    }

    private func createStrokePoint(from touch: UITouch) -> StrokePoint {
        let location = touch.location(in: self)
        return StrokePoint(
            position: SIMD2<Float>(Float(location.x), Float(location.y)),
            force: Float(touch.force > 0 ? touch.force / touch.maximumPossibleForce : 0.5),
            azimuth: Float(touch.azimuthAngle(in: self)),
            altitude: Float(touch.altitudeAngle),
            timestamp: touch.timestamp,
            type: touch.type // .pencil or .direct (finger)
        )
    }
}

struct StrokePoint {
    var position: SIMD2<Float>
    var force: Float         // 0.0–1.0 normalized
    var azimuth: Float       // radians, 0 = pointing right
    var altitude: Float      // radians, 0 = flat, π/2 = perpendicular
    var timestamp: TimeInterval
    var type: UITouch.TouchType
}

struct StrokeData {
    var points: [StrokePoint] = []
}
```

### Step 2.2 — Smoothing and Stamping

Raw touch points are too sparse and too jittery to draw directly. Fit a curve, then walk it at a fixed spacing and emit one brush stamp per step. Spacing is a fraction of brush diameter — 0.05–0.15 for a solid stroke; larger values give a visibly dotted trail.

```swift
// Catmull-Rom through the last four samples, resampled at fixed arc length
func stamps(for points: [StrokePoint], spacing: Float) -> [StrokePoint] {
    guard points.count >= 4 else { return points }
    var out: [StrokePoint] = []
    var carry: Float = 0

    for i in 1..<(points.count - 2) {
        let (p0, p1, p2, p3) = (points[i-1], points[i], points[i+1], points[i+2])
        let segment = simd_distance(p1.position, p2.position)
        var t = carry

        while t < segment {
            out.append(interpolate(p0, p1, p2, p3, t: t / max(segment, .ulpOfOne)))
            t += spacing
        }
        carry = t - segment          // keep spacing continuous across segments
    }
    return out
}
```

Two rules that matter more than the curve choice:

- **Carry the leftover distance between segments.** Resetting `t` per segment clusters stamps at every sample point and makes the stroke look beaded.
- **Interpolate force, azimuth, and altitude alongside position.** A brush whose width comes from `force` will step visibly if only position is smoothed.

Render coalesced points as committed geometry and predicted points into a scratch texture that you clear and redraw every frame — predictions are revised as the real samples arrive, so they must never be composited into the layer.

---

## Phase 3: Brush Engine

A stamp is a textured quad blended into the active layer's texture. Draw stamps into an **offscreen stroke texture**, not directly into the layer: opacity and blending then apply to the stroke as a whole, so overlapping stamps within one stroke do not darken each other.

```
touch → stamps → [stroke texture] → on touchesEnded → composite into layer
```

```swift
struct StampUniforms {
    var transform: simd_float4x4
    var color: SIMD4<Float>
    var size: Float
    var hardness: Float
    var flow: Float
}
```

- Instance the stamps in a single draw call. One draw call per stamp will not hold 120 Hz.
- Use a premultiplied-alpha pipeline; non-premultiplied blending produces dark fringes on soft brushes.
- The eraser is the same pipeline with a different blend factor (destination alpha minus source alpha), not a white brush.
- Build brush shape from a small grayscale texture sampled with `flow` and `hardness`, so a new brush is an asset rather than a new shader.

---

## Phase 4: Layers and Compositing

This is the phase referenced from Step 1.2.

Each layer owns one `MTLTexture`. Compositing walks them bottom-to-top and blends into the drawable.

```swift
struct Layer: Identifiable {
    let id = UUID()
    var texture: MTLTexture
    var opacity: Float = 1.0
    var blendMode: BlendMode = .normal
    var isVisible: Bool = true
    var isLocked: Bool = false
}
```

```swift
func composite(layers: [Layer], into drawable: CAMetalDrawable, in buffer: MTLCommandBuffer) {
    let encoder = buffer.makeRenderCommandEncoder(descriptor: compositeDescriptor)!
    encoder.setRenderPipelineState(compositePipeline)

    for layer in layers where layer.isVisible && layer.opacity > 0 {
        var uniforms = CompositeUniforms(opacity: layer.opacity, mode: layer.blendMode.rawValue)
        encoder.setFragmentTexture(layer.texture, index: 0)
        encoder.setFragmentBytes(&uniforms, length: MemoryLayout<CompositeUniforms>.stride, index: 0)
        encoder.drawPrimitives(type: .triangleStrip, vertexStart: 0, vertexCount: 4)
    }
    encoder.endEncoding()
}
```

**Blend modes.** Implement them in the fragment shader with a `switch` on the mode index — normal, multiply, screen, overlay, and darken/lighten cover the great majority of real use. Separable modes are a per-channel formula; non-separable modes (hue, saturation, color, luminosity) need the full RGB triple and are worth deferring.

**The memory budget dominates every other decision.** From the figure earlier in this document: 4096×4096 at `rgba16Float` is 128 MB per layer, so ten layers is 1.28 GB — beyond what a phone will tolerate.

Practical consequences:

- Use `rgba8Unorm` unless the app genuinely needs HDR or heavy non-destructive editing. It quarters the footprint.
- Give every layer `storageMode = .private`.
- Cache a composite of all layers *below* the active one and all layers *above* it. Painting then blends three textures per frame instead of N.
- Tile the canvas (512×512 tiles) once documents exceed roughly 4K, and allocate tiles lazily — most tiles of most drawings stay empty.
- Render layer thumbnails on a timer, not every frame.

---

## Phase 5: Undo and Redo

Do not snapshot whole layer textures per stroke; that exhausts memory within a dozen operations.

Record commands instead:

```swift
protocol CanvasCommand {
    func apply(to doc: CanvasDocument)
    func revert(from doc: CanvasDocument)
}

struct StrokeCommand: CanvasCommand {
    let layerID: UUID
    let stroke: StrokeData          // points, not pixels
    let brush: BrushSettings
}
```

Undo of a stroke means: clear the affected region of that layer and replay the remaining strokes that intersect it. Bound the replay cost by keeping a **checkpoint texture** every N strokes (16 is a reasonable start) and replaying only forward from the nearest checkpoint.

Structural operations — add, delete, reorder, opacity, blend-mode changes — are cheap to store literally and need no replay.

`UndoManager` is a workable host for the stack; register each command with its inverse and let it own coalescing.

---

## Phase 6: Document Persistence

Persist the stroke list, not just the flattened pixels. Strokes are small, resolution-independent, and make undo history and re-rendering at export resolution possible.

```
Document.canvasdoc/
  manifest.json          // schema version, canvas size, layer order + metadata
  layers/
    <layer-uuid>.strokes // serialized StrokeData
    <layer-uuid>.raster  // optional flattened cache for fast reopen
  thumbnail.png
```

- **Version `manifest.json` from day one.** A drawing app that cannot open its own older files is unrecoverable for the user.
- Write atomically (`FileWrapper`, or write-to-temp-then-replace); a partial write on a backgrounding kill loses the whole document.
- Save on `scenePhase == .background`, and checkpoint periodically during long sessions.
- Keep the raster cache optional and regenerable — treat the stroke list as the source of truth.
- `UIDocument` / `ReferenceFileDocument` give you conflict handling and iCloud for free; prefer them over hand-rolled file I/O.

---

## Phase 7: Latency and 120 Hz

Order of impact, highest first:

1. **Use predicted touches.** This is the single largest perceived-latency win — it hides roughly one frame.
2. **`preferredFramesPerSecond = 120` and `enableSetNeedsDisplay = false`.** Drive the view from the display link, not from input events.
3. **Never allocate inside the draw loop.** Pre-allocate stamp buffers and reuse them; ring-buffer them across frames in flight.
4. **Keep uniform updates off the critical path.** Use a triple-buffered semaphore rather than blocking on `commandBuffer.waitUntilCompleted()`.
5. **Composite only the dirty region** while a stroke is in progress.

Measure with the Metal System Trace instrument, and measure on hardware that actually runs at 120 Hz — the simulator does not model GPU timing, and a ProMotion budget is 8.3 ms, not 16.6 ms.
