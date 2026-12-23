# Camera + Vision + Particle Effects — Building "Smart Camera" UIs

How to build camera screens where floating particles react to detected objects — the "phone understands what it sees" effect. Combines AVFoundation camera, Vision/CoreML detection, and animated particle overlay.

## Architecture Overview

```
┌─────────────────────────────────────┐
│  SwiftUI View (ZStack)              │
│  ┌───────────────────────────────┐  │
│  │ Camera Preview Layer (bottom) │  │
│  │ AVCaptureVideoPreviewLayer    │  │
│  ├───────────────────────────────┤  │
│  │ Particle Overlay (top)        │  │
│  │ TimelineView + Canvas         │  │
│  │ OR SpriteKit SKView           │  │
│  └───────────────────────────────┘  │
└─────────────────────────────────────┘
```

Data flow:

```
Camera frames → AVCaptureVideoDataOutput → Vision/CoreML → detected regions
                    ↓
Particle system ← attraction points
```

## 1. Camera Preview in SwiftUI

```swift
import SwiftUI
import AVFoundation

class CameraManager: NSObject {
    let captureSession = AVCaptureSession()
    private let sessionQueue = DispatchQueue(label: "cameraQueue")
    private let videoOutput = AVCaptureVideoDataOutput()

    var frameHandler: ((CMSampleBuffer) -> Void)?

    func configure() {
        sessionQueue.async { [weak self] in
            self?.setupSession()
        }
    }

    private func setupSession() {
        captureSession.beginConfiguration()
        captureSession.sessionPreset = .high

        guard let camera = AVCaptureDevice.default(.builtInWideAngleCamera, for: .video, position: .back),
        let input = try? AVCaptureDeviceInput(device: camera) else { return }

        if captureSession.canAddInput(input) {
            captureSession.addInput(input)
        }

        videoOutput.setSampleBufferDelegate(self, queue: DispatchQueue(label: "videoQueue"))
        if captureSession.canAddOutput(videoOutput) {
            captureSession.addOutput(videoOutput)
        }
        videoOutput.connection(with: .video)?.videoRotationAngle = 90  // portrait

        captureSession.commitConfiguration()
        captureSession.startRunning()
    }

    func stop() {
        sessionQueue.async { [weak self] in
            self?.captureSession.stopRunning()
        }
    }
}

extension CameraManager: AVCaptureVideoDataOutputSampleBufferDelegate {
    func captureOutput(_ output: AVCaptureOutput, didOutput sampleBuffer: CMSampleBuffer,
        from connection: AVCaptureConnection) {
            frameHandler?(sampleBuffer)
        }
}

struct CameraPreview: UIViewRepresentable {
    let session: AVCaptureSession

    func makeUIView(context: Context) -> UIView {
        let view = UIView(frame: .zero)
        let previewLayer = AVCaptureVideoPreviewLayer(session: session)
        previewLayer.videoGravity = .resizeAspectFill
        view.layer.addSublayer(previewLayer)
        context.coordinator.previewLayer = previewLayer
        return view
    }

    func updateUIView(_ uiView: UIView, context: Context) {
        context.coordinator.previewLayer?.frame = uiView.bounds
    }

    func makeCoordinator() -> Coordinator { Coordinator() }

    class Coordinator {
        var previewLayer: AVCaptureVideoPreviewLayer?
    }
}
```

## 2. Real-Time Object Detection with Vision

Two approaches for detecting food/objects in camera frames:

### Approach A: CoreML Food Classifier

Classifies what the food IS (apple, pizza, salad). Use a food-specific model like Food101 or MobileNetV2 fine-tuned on food.

```swift
import Vision
import CoreML

@Observable
class FoodDetector {
    var detectedFood: String = ""
    var confidence: Float = 0

    @ObservationIgnored private lazy var classificationRequest: VNCoreMLRequest? = {
        // Add a .mlmodel file to your project (e.g. Food101.mlmodel)
        guard let model = try? VNCoreMLModel(for: MobileNetV2().model) else { return nil }
        let request = VNCoreMLRequest(model: model) { [weak self] request, error in
            guard let results = request.results as? [VNClassificationObservation],
            let top = results.first else { return }
            Task { @MainActor in
                self?.detectedFood = top.identifier
                self?.confidence = top.confidence
            }
        }
        request.imageCropAndScaleOption = .centerCrop
        return request
    }()

    func classify(sampleBuffer: CMSampleBuffer) {
        guard let pixelBuffer = CMSampleBufferGetImageBuffer(sampleBuffer),
        let request = classificationRequest else { return }
        let handler = VNImageRequestHandler(cvPixelBuffer: pixelBuffer, orientation: .right)
        try? handler.perform([request])
    }
}
```

### Approach B: Saliency Detection (No Custom Model Needed)

Finds "interesting regions" in the frame — objects that stand out. Works with any content, no training needed.

```swift
import Vision

@Observable
class SaliencyDetector {
    var salientRegions: [CGRect] = []

    func detectSaliency(sampleBuffer: CMSampleBuffer) {
        guard let pixelBuffer = CMSampleBufferGetImageBuffer(sampleBuffer) else { return }

        let request = VNGenerateObjectnessBasedSaliencyImageRequest { [weak self] request, error in
            guard let results = request.results as? [VNSaliencyImageObservation],
            let observation = results.first,
            let objects = observation.salientObjects else { return }

            let rects = objects.map { $0.boundingBox }
            Task { @MainActor in
                self?.salientRegions = rects
            }
        }

        let handler = VNImageRequestHandler(cvPixelBuffer: pixelBuffer, orientation: .right)
        try? handler.perform([request])
    }
}
```

### Approach C: Full Object Detection with Bounding Boxes

Detects AND localizes objects in the frame with bounding rectangles.

```swift
import Vision

@Observable
class ObjectDetector {
    var detectedObjects: [DetectedObject] = []

    struct DetectedObject {
        let label: String
        let confidence: Float
        let boundingBox: CGRect  // normalized 0-1, origin bottom-left
    }

    @ObservationIgnored private lazy var detectionRequest: VNCoreMLRequest? = {
        guard let model = try? VNCoreMLModel(for: YOLOv3().model) else { return nil }
        let request = VNCoreMLRequest(model: model) { [weak self] request, error in
            guard let results = request.results as? [VNRecognizedObjectObservation] else { return }
            let objects = results.compactMap { obs -> DetectedObject? in
                guard let label = obs.labels.first else { return nil }
                return DetectedObject(
                    label: label.identifier,
                    confidence: label.confidence,
                    boundingBox: obs.boundingBox
                )
            }
            Task { @MainActor in
                self?.detectedObjects = objects
            }
        }
        return request
    }()

    func detect(sampleBuffer: CMSampleBuffer) {
        guard let pixelBuffer = CMSampleBufferGetImageBuffer(sampleBuffer),
        let request = detectionRequest else { return }
        let handler = VNImageRequestHandler(cvPixelBuffer: pixelBuffer, orientation: .right)
        try? handler.perform([request])
    }
}
```

## Converting Vision Coordinates to Screen

Vision uses normalized coordinates (0-1, origin bottom-left). Convert to screen coordinates:

```swift
func visionRectToScreen(_ visionRect: CGRect, in viewSize: CGSize) -> CGRect {
    CGRect(
        x: visionRect.origin.x * viewSize.width,
        y: (1 - visionRect.origin.y - visionRect.height) * viewSize.height,
        width: visionRect.width * viewSize.width,
        height: visionRect.height * viewSize.height
    )
}
```
