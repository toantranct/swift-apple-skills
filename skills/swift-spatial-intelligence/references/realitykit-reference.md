# RealityKit — The Rendering Layer
RealityKit is Apple's high-level 3D engine using an Entity-Component-System (ECS) architecture. Handles rendering, physics, audio, and animations. SceneKit is in maintenance mode (critical-bug-only fixes as of WWDC25) — use RealityKit for all new projects.

## Core Architecture: Entity-Component System (ECS)
```
Entity (container)
├── TransformComponent  — position, rotation, scale in 3D space
├── ModelComponent     — mesh + materials = visible object
├── CollisionComponent — physics collision shape
├── PhysicsBodyComponent — mass, forces, physics simulation
└── Custom components   — your own behaviors
```

Key entity types:

- Entity — base container, invisible by default
- ModelEntity — has a mesh and materials (visible)
- AnchorEntity — attaches to real-world anchor (plane, image, face, etc.)

## Setting Up an AR Scene

### ARView (UIKit / UIViewRepresentable)
```swift
import SwiftUI
import RealityKit
import ARKit

struct ARViewContainer: UIViewRepresentable {
    func makeUIView(context: Context) -> ARView {
        let arView = ARView(frame: .zero)

        let config = ARWorldTrackingConfiguration()
        config.planeDetection = [.horizontal, .vertical]
        config.environmentTexturing = .automatic
        arView.session.run(config)

        return arView
    }
    func updateUIView(_ uiView: ARView, context: Context) {}
}
```

### RealityView (SwiftUI-native)
Newer SwiftUI-native way to host 3D content. The make closure runs once; the update closure reruns when SwiftUI state changes.

```swift
import SwiftUI
import RealityKit

struct My3DView: View {
    @State private var scale: Float = 1.0

    var body: some View {
        RealityView { content in
            let sphere = ModelEntity(
                mesh: .generateSphere(radius: 0.1),
                materials: [SimpleMaterial(color: .blue, isMetallic: true)]
            )
            sphere.name = "sphere"
            content.add(sphere)
        } update: { content in
            if let sphere = content.entities.first(where: { $0.name == "sphere" }) {
                sphere.transform.scale = SIMD3<Float>(repeating: scale)
            }
        }
    }
}
```

- content.add(entity) / content.remove(entity) to manage scene
- update closure is NOT frame-based — only fires when referenced `@State` changes
- Supports placeholder: for loading states and attachments: for SwiftUI overlays on entities

## Programmatic 3D Shapes (No USDZ Required)
```swift
// Box
let box = MeshResource.generateBox(size: 0.1, cornerRadius: 0.005)

// Sphere
let sphere = MeshResource.generateSphere(radius: 0.05)

// Plane (flat rectangle)
let plane = MeshResource.generatePlane(width: 0.2, depth: 0.2)

// 3D Text
let text = MeshResource.generateText("Hello AR",
extrusionDepth: 0.01,
font: .systemFont(ofSize: 0.05),
containerFrame: .zero,
alignment: .center,
lineBreakMode: .byWordWrapping)

// Create visible entity
let material = SimpleMaterial(color: .blue, roughness: 0.3, isMetallic: true)
let entity = ModelEntity(mesh: box, materials: [material])
```

- Available generators: generateBox, generateSphere, generatePlane, generateText, generateCylinder, generateCone
- NOT available built-in: pyramid, torus (need USDZ or custom mesh)

## Custom/Procedural Meshes (RealityKit 2+)
```swift
var descr = MeshDescriptor(name: "customMesh")
descr.positions = MeshBuffer([
    SIMD3<Float>(0, 0, 0),
    SIMD3<Float>(1, 0, 0),
    SIMD3<Float>(0.5, 1, 0)
])
descr.primitives = .triangles([0, 1, 2])
descr.normals = MeshBuffer([
    SIMD3<Float>(0, 0, 1),
    SIMD3<Float>(0, 0, 1),
    SIMD3<Float>(0, 0, 1)
])
descr.textureCoordinates = MeshBuffer([
    SIMD2<Float>(0, 0),
    SIMD2<Float>(1, 0),
    SIMD2<Float>(0.5, 1)
])

let mesh = try MeshResource.generate(from: [descr])
let entity = ModelEntity(mesh: mesh, materials: [SimpleMaterial(color: .orange, isMetallic: false)])
```

## Materials

| Material Type | Description | Use Case |
| --- | --- | --- |
| SimpleMaterial | Basic PBR material (color, roughness, metallic) | Quick prototyping |
| UnlitMaterial | No lighting, flat color/texture | UI overlays, indicators |
| OcclusionMaterial | Invisible but hides objects behind it | Real-world occlusion |
| PhysicallyBasedMaterial | Full PBR (base color, normal, roughness, metallic, emission, etc.) | Realistic objects |
| VideoMaterial | Plays video on a surface | AR screens, displays |
| ShaderGraphMaterial | Custom MaterialX shaders (Reality Composer Pro) | Advanced effects |

```swift
// Simple colored material
var material = SimpleMaterial()
material.color = .init(tint: .red, texture: nil)
material.roughness = .float(0.3)
material.metallic = .float(0.8)

// Physically-based with texture
var pbrMaterial = PhysicallyBasedMaterial()
pbrMaterial.baseColor = .init(tint: .white, texture: .init(try await TextureResource(named: "texture")))
pbrMaterial.roughness = .init(floatLiteral: 0.5)

// Occlusion (invisible object that hides things behind it)
let occlusionMaterial = OcclusionMaterial()
```

## Anchoring (Connecting Virtual to Real)
```swift
// Detected horizontal plane
let anchor = AnchorEntity(.plane(.horizontal, classification: .table, minimumBounds: [0.2, 0.2]))

// Specific world position
let anchor = AnchorEntity(world: SIMD3<Float>(0, 0, -1))

// Detected face
let anchor = AnchorEntity(.face)

// Detected image
let anchor = AnchorEntity(.image(group: "AR Resources", name: "poster"))

// Detected body
let anchor = AnchorEntity(.body)

// Add content and register
anchor.addChild(myModelEntity)
arView.scene.addAnchor(anchor)
```

## Gestures & Interaction
```swift
// Make entity interactive
entity.generateCollisionShapes(recursive: true)
arView.installGestures([.translation, .rotation, .scale], for: entity)

// Custom tap handling
let tapGesture = UITapGestureRecognizer(target: self, action: #selector(handleTap))
arView.addGestureRecognizer(tapGesture)

@objc func handleTap(_ sender: UITapGestureRecognizer) {
    guard let arView = sender.view as? ARView else { return }
    let location = sender.location(in: arView)
    if let entity = arView.entity(at: location) {
        // Tapped on an entity
    }
}
```

Built-in gestures: .translation (drag), .rotation (two-finger rotate), .scale (pinch to zoom)

## ManipulationComponent (visionOS only — WWDC25)
Higher-level natural interaction — combined move/rotate/scale with one or two hands.

```swift
let entity = ModelEntity(mesh: .generateBox(size: 0.2),
                     materials: [SimpleMaterial(color: .orange, isMetallic: true)])
ManipulationComponent.configureEntity(entity,
collisionShapes: [.generateBox(width: 0.2, height: 0.2, depth: 0.2)])
content.add(entity)
```

Customizable behaviors:

- releaseBehavior — reset to original transform or stay
- dynamics.translationBehavior — enable/disable movement
- dynamics.primaryRotationBehavior — single-hand rotation
- dynamics.scalingBehavior — pinch-to-scale
- dynamics.inertia — momentum after release

## Physics
```swift
// Static body (doesn't move, but others collide with it)
let floor = ModelEntity(mesh: .generatePlane(width: 2, depth: 2))
floor.physicsBody = PhysicsBodyComponent(massProperties: .default, material: .default, mode: .static)
floor.generateCollisionShapes(recursive: true)

// Dynamic body (affected by gravity and forces)
let ball = ModelEntity(mesh: .generateSphere(radius: 0.05),
materials: [SimpleMaterial(color: .red, isMetallic: false)])
ball.physicsBody = PhysicsBodyComponent(massProperties: .default, material: .default, mode: .dynamic)
ball.generateCollisionShapes(recursive: true)
ball.position = [0, 1, 0]  // Drop from 1 meter
```

Physics body modes:

- `.dynamic` — affected by gravity and forces, interacts with other bodies
- `.static` — immovable, other bodies collide with it
- `.kinematic` — controlled programmatically, still interacts with dynamic bodies

## Collision Detection
In a RealityView make closure, use content.subscribe:

```swift
// RealityView (SwiftUI) — store subscription in @State
let subscription = content.subscribe(to: CollisionEvents.Began.self) { event in
    let entityA = event.entityA
    let entityB = event.entityB
}

// Also available: CollisionEvents.Updated, CollisionEvents.Ended
```

## Animations
```swift
// Simple transform animation
var transform = entity.transform
transform.translation = SIMD3<Float>(0, 0.5, 0)
entity.move(to: transform, relativeTo: entity.parent, duration: 2.0, timingFunction: .easeInOut)

// Orbit / rotation
let rotation = Transform(rotation: simd_quatf(angle: .pi * 2, axis: [0, 1, 0]))
entity.move(to: rotation, relativeTo: entity, duration: 3.0)
```

## Playing USDZ Animations
```swift
// Entity(named:) keeps the animations. Entity.loadModel() drops them.
let entity = try await Entity(named: "animated_character")
for anim in entity.availableAnimations {
    entity.playAnimation(anim.repeat(duration: .infinity),
        transitionDuration: 0.5,
        startsPaused: false)
}

// Listen for animation completion (in RealityView make closure)
let subscription = content.subscribe(to: AnimationEvents.PlaybackCompleted.self, on: entity) { event in
    // Animation finished
}
```

## Loading USDZ Models

### From app bundle
```swift
let entity = try await Entity(named: "toy_car")
anchor.addChild(entity)
```

### From a remote URL
Entity(contentsOf:) only accepts local file URLs. Download and cache first:

```swift
func downloadModel(from url: URL) async throws -> URL {
    let cache = FileManager.default.urls(for: .cachesDirectory, in: .userDomainMask)[0]
    let local = cache.appendingPathComponent(url.lastPathComponent)
    if FileManager.default.fileExists(atPath: local.path),
    let attrs = try? FileManager.default.attributesOfItem(atPath: local.path),
    let size = attrs[.size] as? Int, size > 0 {
        return local
    }
    let (temp, response) = try await URLSession.shared.download(from: url)
    guard let http = response as? HTTPURLResponse, (200...299).contains(http.statusCode) else {
        throw URLError(.badServerResponse)
    }
    try? FileManager.default.removeItem(at: local)
    try FileManager.default.moveItem(at: temp, to: local)
    return local
}
```

Handle asynchronous loading errors explicitly in `RealityView`, and provide a placeholder while assets load:

```swift
RealityView { content in
    if let localURL = try? await downloadModel(from: remoteURL),
    let entity = try? await Entity(contentsOf: localURL) {
        content.add(entity)
    }
} placeholder: {
    ProgressView()
}
```

## Video Textures
```swift
let url = Bundle.main.url(forResource: "video", withExtension: "mp4")!
let player = AVPlayer(url: url)
let videoMaterial = VideoMaterial(avPlayer: player)
let screen = ModelEntity(mesh: .generatePlane(width: 0.8, height: 0.45), materials: [videoMaterial])
player.play()
```

## Spatial Audio
```swift
let audioSource = Entity()
audioSource.spatialAudio = SpatialAudioComponent(gain: -5)

let resource = try await AudioFileResource(
    named: "ambient_rain",
    configuration: .init(shouldLoop: true)
)
audioSource.playAudio(resource)
anchor.addChild(audioSource)

// Ambient (non-directional) audio
let ambientSource = Entity()
ambientSource.ambientAudio = AmbientAudioComponent()
let ambientResource = try await AudioFileResource(named: "background_music")
ambientSource.playAudio(ambientResource)
```

## Custom ECS System
```swift
struct FloatingSystem: System {
    static let query = EntityQuery(where: .has(FloatingComponent.self))

    init(scene: RealityKit.Scene) {}

    func update(context: SceneUpdateContext) {
        for entity in context.entities(matching: Self.query, updatingSystemWhen: .rendering) {
            var transform = entity.transform
            transform.translation.y += sin(Float(Date().timeIntervalSince1970)) * 0.001
            entity.transform = transform
        }
    }
}

struct FloatingComponent: Component {}

// Register
FloatingSystem.registerSystem()
FloatingComponent.registerComponent()
```

## Scene Understanding (LiDAR Physics + Occlusion)
Enable the LiDAR mesh as a physics/occlusion surface so virtual objects interact with real geometry:

```swift
// Enable scene understanding on ARView
arView.environment.sceneUnderstanding.options.insert(.physics)    // virtual objects collide with real walls/floor
arView.environment.sceneUnderstanding.options.insert(.occlusion)  // real objects hide virtual ones behind them
arView.environment.sceneUnderstanding.options.insert(.collision)   // collision shapes from mesh
```

Also enable scene reconstruction in the ARKit config:

```swift
let config = ARWorldTrackingConfiguration()
config.sceneReconstruction = .meshWithClassification
config.environmentTexturing = .automatic
arView.session.run(config)
```

Requires: LiDAR device. Check ARWorldTrackingConfiguration.supportsSceneReconstruction(.mesh).

## EnvironmentBlendingComponent (visionOS — WWDC25)
Controls how virtual objects blend with the real-world environment for more natural integration (visionOS only).

```swift
entity.components.set(EnvironmentBlendingComponent())
```

## MeshInstancesComponent (WWDC25)
Efficient rendering of many repeated objects (e.g. forest of trees, array of furniture). Instead of one draw call per entity, instances share geometry.

```swift
let mesh = MeshResource.generateBox(size: 0.05)
let material = SimpleMaterial(color: .green, isMetallic: false)
let prototype = ModelEntity(mesh: mesh, materials: [material])

// Create instance transforms
var instances: [MeshInstancesComponent.Instance] = []
for i in 0..<100 {
    let transform = Transform(translation: SIMD3<Float>(Float(i % 10) * 0.1, 0, Float(i / 10) * 0.1))
    instances.append(.init(transform: transform.matrix))
}
prototype.components.set(MeshInstancesComponent(instances: instances))
```

Big performance win for repeated geometry — use instead of duplicating entities.

## Scene Events (Render Loop)
```swift
arView.scene.subscribe(to: SceneEvents.Update.self) { event in
    let deltaTime = event.deltaTime
    // Update game logic, animations, etc.
}
```

## Custom Metal Shaders
```swift
let device = MTLCreateSystemDefaultDevice()!
let library = device.makeDefaultLibrary()!
let surfaceShader = CustomMaterial.SurfaceShader(named: "mySurfaceShader", in: library)
let geometryModifier = CustomMaterial.GeometryModifier(named: "myGeometryModifier", in: library)

var material = try CustomMaterial(
    surfaceShader: surfaceShader,
    geometryModifier: geometryModifier,
    lightingModel: .lit
)
// Pass data: only 4-component vector or texture
material.custom.value = [1.0, 0.5, 0.0, 1.0]
```

Metal shader file (.metal):

```metal
#include <metal_stdlib>
#include <RealityKit/RealityKit.h>
using namespace metal;

[[visible]]
void mySurfaceShader(realitykit::surface_parameters params) {
half3 color = half3(params.uniforms().custom_parameter()[0],
                    params.uniforms().custom_parameter()[1],
                    params.uniforms().custom_parameter()[2]);
params.surface().set_base_color(color);
params.surface().set_roughness(0.3);
params.surface().set_metallic(0.9);
}

[[visible]]
void myGeometryModifier(realitykit::geometry_parameters params) {
float3 offset = params.geometry().normal() * 0.01;
params.geometry().set_model_position_offset(offset);
}
```
