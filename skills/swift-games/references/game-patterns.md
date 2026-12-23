# RealityKit Game Patterns — Gotchas, Camera, Lighting, Recipes

Game loop pitfalls, non-AR camera setup, lighting for games, ECS ↔ SwiftUI state bridge, complete mini-game skeleton.

---

## Game Loop Gotchas

### visionOS Systems Stop Ticking

**The #1 trap:** Custom `System.update()` stops being called after ~20 frames on visionOS unless you use the correct API.

```swift
// ❌ WRONG — systems stall after a few frames on visionOS
func update(context: SceneUpdateContext) {
    let entities = context.scene.performQuery(Self.query)
    // ...
}

// ✅ CORRECT — forces continuous updates
func update(context: SceneUpdateContext) {
    for entity in context.entities(matching: Self.query, updatingSystemWhen: .rendering) {
        // ...
    }
}
```

**Alternative workaround** if you can't change the query pattern — subscribe to SceneEvents.Update in your RealityView (even an empty handler forces the render loop to keep ticking):

```swift
RealityView { content in
    // ... setup ...

    // This empty subscription forces systems to keep updating
    _ = content.subscribe(to: SceneEvents.Update.self) { _ in }
}
```

### DeltaTime Clamping

During stalls, `deltaTime` can spike to 0.5s+ which causes objects to teleport through walls.

```swift
func update(context: SceneUpdateContext) {
    let dt = min(Float(context.deltaTime), 1.0 / 30.0)  // clamp to max ~33ms
    // use dt for all physics/movement calculations
}
```

### RealityView `update` is NOT a Game Loop

```swift
RealityView { content in
    // runs ONCE on setup
} update: { content in
    // runs ONLY when @State changes — NOT every frame
    // DO NOT put game logic here
}
```

For per-frame logic, use a custom `System` with `update(context:)`.

---

## Non-AR Camera Setup

For pure 3D games (no camera passthrough), use `.nonAR` mode:

### ARView (UIKit)

```swift
let arView = ARView(frame: .zero, cameraMode: .nonAR, automaticallyConfigureSession: false)

// Lights only work in non-AR mode
let camera = PerspectiveCamera()
camera.camera = PerspectiveCameraComponent(
    near: 0.01,
    far: 100,
    fieldOfViewInDegrees: 60
)
camera.position = [0, 5, 10]
camera.look(at: [0, 0, 0], from: [0, 5, 10], relativeTo: nil)

let anchor = AnchorEntity(world: .zero)
anchor.addChild(camera)
arView.scene.addAnchor(anchor)
```

### RealityView (SwiftUI — visionOS/macOS)

On visionOS, content is always in 3D space (no `.nonAR` mode needed). On macOS/iOS with RealityView, the camera defaults to looking at the origin.

```swift
RealityView { content in
    let camera = PerspectiveCamera()
    camera.camera.fieldOfViewInDegrees = 60
    camera.position = [0, 2, 5]
    camera.look(at: [0, 0, 0], from: [0, 2, 5], relativeTo: nil)
    content.add(camera)

    // Add a directional light (required in non-AR — no environment lighting)
    let sun = DirectionalLight()
    sun.light.intensity = 10000
    sun.shadow = DirectionalLightComponent.Shadow(maximumDistance: 10, depthBias: 1.0)
    sun.look(at: [0, 0, 0], from: [5, 10, 5], relativeTo: nil)
    content.add(sun)
}
```

---

## Lighting for Games

In AR mode, RealityKit auto-estimates lighting from the camera feed. In non-AR / controlled scenes, you must add lights manually.

### SpotLight (Flashlight, Headlight)

```swift
let spotLight = SpotLight()
spotLight.light = SpotLightComponent(
    color: .yellow,
    intensity: 10000,              // lumens
    innerAngleInDegrees: 30,       // bright center cone
    outerAngleInDegrees: 60,       // fading outer cone
    attenuationRadius: 6.0         // range in meters
)
spotLight.shadow = SpotLightComponent.Shadow()  // enable shadow casting
spotLight.look(at: [0, 0, -1], from: [0, 0, 0], relativeTo: parentEntity)
parentEntity.addChild(spotLight)

// Disable shadow casting on specific entities
entity.components.set(DynamicLightShadowComponent(castsShadow: false))
```

### DirectionalLight (Sun)

```swift
let sun = DirectionalLight()
sun.light.intensity = 12000        // lumens/m²
sun.light.color = .white
sun.shadow = DirectionalLightComponent.Shadow(
    maximumDistance: 10,            // shadow render distance from camera
    depthBias: 1.0                 // prevents shadow acne
)
sun.look(at: [0, 0, 0], from: [5, 10, 5], relativeTo: nil)
```

### PointLight (Torch, Lamp)

```swift
let torch = PointLight()
torch.light.intensity = 500000     // lumens
torch.light.color = .orange
torch.light.attenuationRadius = 5  // range in meters
torch.position = [0, 2, 0]
// Point lights CANNOT cast shadows
```

### Image-Based Lighting (Environment)

```swift
// Load HDR environment image (HDR or OpenEXR format)
let envResource = try await EnvironmentResource(named: "studio_lighting.hdr")

// Apply to entity
entity.components.set(ImageBasedLightComponent(source: .single(envResource)))
entity.components.set(ImageBasedLightReceiverComponent(imageBasedLight: entity))

// Or set globally on ARView
arView.environment.lighting.resource = try await EnvironmentResource(named: "outdoor")
arView.environment.lighting.intensityExponent = 1.0  // 10^1 = 10x intensity
```

**Limits:** Max 8 dynamic lights per scene. Only 1 directional light. Only spot + directional cast shadows.

---

## Game State ↔ SwiftUI Bridge

### ECS → SwiftUI (Read game state in UI)

Use `@Observable` and the entity `observable` property to make SwiftUI react to component changes:

```swift
// Score component
struct ScoreComponent: Component {
    var score: Int = 0
    var lives: Int = 3
}

// SwiftUI reads from entity.observable
struct ScoreView: View {
    let gameEntity: Entity

    var body: some View {
        if let score = gameEntity.components[ScoreComponent.self] {
            Text("Score: \(score.score)")
            Text("Lives: \(score.lives)")
        }
    }
}
```

### SwiftUI → ECS (Send input to game)

```swift
@Observable
class GameInput {
    var moveDirection: SIMD3<Float> = .zero
    var wantsJump = false
    var wantsShoot = false
}

// SwiftUI sets input
struct GameControlsView: View {
    @Environment(GameInput.self) var input

    var body: some View {
        VStack {
            Button("Jump") { input.wantsJump = true }
            // ... joystick, etc.
        }
    }
}

// System reads input
struct PlayerSystem: System {
    @MainActor static var input: GameInput?

    init(scene: RealityKit.Scene) {}

    func update(context: SceneUpdateContext) {
        guard let input = Self.input else { return }
        // use input.moveDirection, input.wantsJump, etc.
        if input.wantsJump { input.wantsJump = false }
    }
}
```

---

## Complete Mini-Game Skeleton

A falling-blocks catch game: blocks fall, player moves a paddle, score increments on catch.

```swift
import SwiftUI
import RealityKit

// MARK: - Components

struct PaddleComponent: Component {}
struct BlockComponent: Component { var speed: Float = 1.0 }
struct GameStateComponent: Component {
    var score: Int = 0
    var isRunning: Bool = true
}

// MARK: - Systems

struct BlockSpawnSystem: System {
    static let query = EntityQuery(where: .has(GameStateComponent.self))
    private var timeSinceLastSpawn: Float = 0

    init(scene: RealityKit.Scene) {}

    mutating func update(context: SceneUpdateContext) {
        let dt = min(Float(context.deltaTime), 1.0 / 30.0)
        timeSinceLastSpawn += dt

        guard timeSinceLastSpawn > 1.0 else { return }  // spawn every 1s
        timeSinceLastSpawn = 0

        for entity in context.entities(matching: Self.query, updatingSystemWhen: .rendering) {
            guard let state = entity.components[GameStateComponent.self], state.isRunning else { continue }

            let block = ModelEntity(
                mesh: .generateBox(size: 0.1),
                materials: [SimpleMaterial(color: .random(), isMetallic: false)]
            )
            block.position = SIMD3<Float>(Float.random(in: -0.5...0.5), 1.0, 0)
            block.components.set(BlockComponent(speed: Float.random(in: 0.5...2.0)))
            block.collision = CollisionComponent(shapes: [.generateBox(size: [0.1, 0.1, 0.1])], mode: .trigger)
            entity.addChild(block)
        }
    }
}

struct BlockFallSystem: System {
    static let query = EntityQuery(where: .has(BlockComponent.self))

    init(scene: RealityKit.Scene) {}

    func update(context: SceneUpdateContext) {
        let dt = min(Float(context.deltaTime), 1.0 / 30.0)
        for entity in context.entities(matching: Self.query, updatingSystemWhen: .rendering) {
            guard let block = entity.components[BlockComponent.self] else { continue }
            entity.position.y -= block.speed * dt

            if entity.position.y < -1.0 {
                entity.removeFromParent()
            }
        }
    }
}

// MARK: - View

struct CatchGameView: View {
    @State private var gameRoot = Entity()
    @State private var paddle = ModelEntity()
    @State private var collisionSub: EventSubscription?

    var body: some View {
        RealityView { content in
            // Register systems
            BlockSpawnSystem.registerSystem()
            BlockFallSystem.registerSystem()
            BlockComponent.registerComponent()
            PaddleComponent.registerComponent()
            GameStateComponent.registerComponent()

            // Game root with state
            gameRoot.components.set(GameStateComponent())
            content.add(gameRoot)

            // Floor
            let floor = ModelEntity(mesh: .generatePlane(width: 2, depth: 0.5),
                                    materials: [SimpleMaterial(color: .gray, isMetallic: false)])
            floor.position.y = -0.5
            gameRoot.addChild(floor)

            // Paddle
            paddle = ModelEntity(
                mesh: .generateBox(size: [0.3, 0.05, 0.1]),
                materials: [SimpleMaterial(color: .blue, isMetallic: true)]
            )
            paddle.position = [0, -0.4, 0]
            paddle.components.set(PaddleComponent())
            paddle.collision = CollisionComponent(
                shapes: [.generateBox(size: [0.3, 0.05, 0.1])],
                mode: .trigger
            )
            paddle.components.set(InputTargetComponent())
            gameRoot.addChild(paddle)

            // Collision detection
            collisionSub = content.subscribe(to: CollisionEvents.Began.self, on: paddle) { event in
                if event.entityB.components.has(BlockComponent.self) {
                    event.entityB.removeFromParent()
                    if var state = gameRoot.components[GameStateComponent.self] {
                        state.score += 1
                        gameRoot.components[GameStateComponent.self] = state
                    }
                }
            }
        }
        .gesture(
            DragGesture()
                .onChanged { value in
                    let x = Float(value.location.x / 200 - 1)  // map screen to world
                    paddle.position.x = x.clamped(to: -0.8...0.8)
                }
        )
        .overlay(alignment: .top) {
            if let state = gameRoot.components[GameStateComponent.self] {
                Text("Score: \(state.score)")
                    .font(.largeTitle)
                    .padding()
            }
        }
    }
}

extension Float {
    func clamped(to range: ClosedRange<Float>) -> Float {
        return Swift.min(Swift.max(self, range.lowerBound), range.upperBound)
    }
}

extension UIColor {
    static func random() -> UIColor {
        return UIColor(
            red: CGFloat.random(in: 0.3...1),
            green: CGFloat.random(in: 0.3...1),
            blue: CGFloat.random(in: 0.3...1),
            alpha: 1
        )
    }
}
```

**What this skeleton demonstrates:**
- Custom components + systems (ECS pattern)
- `updatingSystemWhen: .rendering` (visionOS ticking fix)
- DeltaTime clamping
- Trigger collision detection with per-entity subscription
- Entity spawning/removal
- SwiftUI ↔ RealityKit state bridge
- Gesture input controlling entities

---

## Loading Remote 3D Models in Games

`Entity(contentsOf:)` only accepts **local file URLs**. Any USDZ served over HTTP — a CDN, your own asset host, a model-generation service — must be downloaded to disk before RealityKit can load it. Download and cache first:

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

Then load into your game scene. Use `if let ... = try? await` in RealityView (never bare `try await` — errors are silently swallowed). Always add a `placeholder:`:

```swift
RealityView { content in
    if let localURL = try? await downloadModel(from: usdzURL),
       let entity = try? await Entity(contentsOf: localURL) {
        entity.position = [0, 0, -2]
        entity.scale = SIMD3<Float>(repeating: 0.5)
        content.add(entity)
    }
} placeholder: {
    ProgressView()
}
```

Generated models work with all game systems — physics, collisions, gestures, animation playback. Add components as usual after loading.
