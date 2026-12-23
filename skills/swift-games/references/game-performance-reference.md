# RealityKit Game Performance — Instancing, LowLevelMesh, Optimization

MeshInstancesComponent, LowLevelMesh, entity pooling, particles, triangle budgets, draw call reduction.

---

## MeshInstancesComponent (WWDC25)

Draw one mesh many times with a single entity. Massive performance win for repeated geometry (trees, asteroids, coins, decorations).

```swift
// Load the mesh to instance
let prototype = try await Entity(named: "tree")
guard let model = prototype.components[ModelComponent.self] else { return }

// Create instance data
let instanceCount = 200
let instanceData = try LowLevelInstanceData(instanceCount: instanceCount)

// Populate transforms for each instance
instanceData.withMutableTransforms { transforms in
    for i in 0..<instanceCount {
        let angle = Float(i) / Float(instanceCount) * .pi * 2
        let radius: Float = Float.random(in: 3...8)
        let x = cos(angle) * radius
        let z = sin(angle) * radius
        let scale = Float.random(in: 0.8...1.2)

        var transform = float4x4(1.0)  // identity
        transform.columns.3 = SIMD4<Float>(x, 0, z, 1)  // position
        // Apply scale
        transform.columns.0 *= scale
        transform.columns.1 *= scale
        transform.columns.2 *= scale
        transforms[i] = transform
    }
}

// Attach to entity
let instancesComponent = try MeshInstancesComponent(
    mesh: model.mesh,
    modelID: model.mesh.contents.models.first?.id,
    instances: instanceData
)
prototype.components.set(instancesComponent)
```

**Key considerations:**
- All instances share the same mesh + materials — can't vary per instance without `LowLevelBuffer` + `CustomMaterial`
- For large areas, split into multiple entities with separate `MeshInstancesComponent` — enables frustum culling
- Uses more CPU than a single merged mesh, but far less memory than individual entities
- Works with `LowLevelBuffer` on iOS/macOS/tvOS to pass per-instance data to `CustomMaterial` shaders

---

## LowLevelMesh (iOS 18+ / visionOS 2+)

Custom vertex buffer layout. Update mesh contents at runtime from CPU or GPU (Metal compute). Use instead of `MeshDescriptor` when mesh changes every frame.

### CPU-Updated LowLevelMesh

```swift
// Define vertex structure (must match Metal shader if using one)
struct GameVertex {
    var position: SIMD3<Float>
    var normal: SIMD3<Float>
    var uv: SIMD2<Float>
}

// Define attributes — tell RealityKit how to read vertex data
let attributes: [LowLevelMesh.Attribute] = [
    .init(semantic: .position, format: .float3, offset: 0),
    .init(semantic: .normal, format: .float3,
          offset: MemoryLayout.offset(of: \GameVertex.normal)!),
    .init(semantic: .uv0, format: .float2,
          offset: MemoryLayout.offset(of: \GameVertex.uv)!)
]

let layouts: [LowLevelMesh.Layout] = [
    .init(bufferIndex: 0, bufferStride: MemoryLayout<GameVertex>.stride)
]

// Pre-allocate capacity (cannot grow after creation)
let maxVertices = 10000
let maxIndices = 60000

let descriptor = LowLevelMesh.Descriptor(
    vertexCapacity: maxVertices,
    vertexAttributes: attributes,
    vertexLayouts: layouts,
    indexCapacity: maxIndices,
    indexType: .uint32
)
let mesh = try LowLevelMesh(descriptor: descriptor)

// Populate vertices on CPU
mesh.withUnsafeMutableBytes(bufferIndex: 0) { buffer in
    let vertices = buffer.bindMemory(to: GameVertex.self)
    vertices[0] = GameVertex(position: [0, 0, 0], normal: [0, 1, 0], uv: [0, 0])
    vertices[1] = GameVertex(position: [1, 0, 0], normal: [0, 1, 0], uv: [1, 0])
    vertices[2] = GameVertex(position: [0, 0, 1], normal: [0, 1, 0], uv: [0, 1])
    // ... fill more vertices
}

// Populate indices
mesh.withUnsafeMutableIndices { buffer in
    let indices = buffer.bindMemory(to: UInt32.self)
    indices[0] = 0; indices[1] = 1; indices[2] = 2
}

// Define mesh parts (which triangles use which material)
mesh.parts.replaceAll([
    LowLevelMesh.Part(
        indexOffset: 0,
        indexCount: 3,
        topology: .triangle,
        materialIndex: 0
    )
])

// Create entity
let meshResource = try MeshResource(from: mesh)
let entity = ModelEntity(mesh: meshResource, materials: [SimpleMaterial(color: .green, isMetallic: false)])
```

### GPU-Updated LowLevelMesh (Metal Compute)

```swift
// Get Metal buffer directly for compute shader access
let vertexBuffer = mesh.replace(bufferIndex: 0, using: commandBuffer)
// vertexBuffer is an MTLBuffer — use in compute encoder

let computeEncoder = commandBuffer.makeComputeCommandEncoder()!
computeEncoder.setComputePipelineState(computePipeline)
computeEncoder.setBuffer(vertexBuffer, offset: 0, index: 0)
// ... set params, dispatch threads
computeEncoder.endEncoding()
commandBuffer.commit()
```

**When to use LowLevelMesh vs MeshDescriptor:**
- `MeshDescriptor` — one-time mesh generation, simple geometry
- `LowLevelMesh` — runtime mesh updates, procedural terrain, trails, deformable objects, anything that changes per-frame

---

## LowLevelTexture

Same concept as LowLevelMesh but for textures. Update texture data at runtime.

```swift
var descriptor = LowLevelTexture.Descriptor()
descriptor.textureType = .type2D
descriptor.pixelFormat = .rgba8Unorm
descriptor.width = 512
descriptor.height = 512
descriptor.textureUsage = [.shaderRead, .shaderWrite]

let texture = try LowLevelTexture(descriptor: descriptor)

// Fill it on the GPU. replace(using:) returns the texture to write this frame.
let mtlTexture = texture.replace(using: commandBuffer)
// use mtlTexture in compute encoder
```

The CPU cannot write to a `LowLevelTexture`. For pixels made on the CPU, create a `TextureResource` from a `CGImage`.

**Use cases:** Dynamic minimaps, damage overlays, heightmap-based terrain textures, runtime-generated normal maps.

---

## Entity Pooling

Pre-create entities and toggle visibility instead of create/destroy. Apple explicitly recommends this for performance.

```swift
@Observable
class BulletPool {
    private var pool: [ModelEntity] = []
    private var activeCount = 0
    let poolSize = 50

    func initialize(parent: Entity) {
        let mesh = MeshResource.generateSphere(radius: 0.02)
        let material = SimpleMaterial(color: .yellow, isMetallic: true)

        for _ in 0..<poolSize {
            let bullet = ModelEntity(mesh: mesh, materials: [material])
            bullet.isEnabled = false  // hidden in pool
            bullet.physicsBody = PhysicsBodyComponent(
                massProperties: .init(mass: 0.1), material: .default, mode: .kinematic
            )
            bullet.collision = CollisionComponent(shapes: [.generateSphere(radius: 0.02)])
            parent.addChild(bullet)
            pool.append(bullet)
        }
    }

    func spawn(at position: SIMD3<Float>, velocity: SIMD3<Float>) -> ModelEntity? {
        guard let bullet = pool.first(where: { !$0.isEnabled }) else { return nil }
        bullet.position = position
        bullet.physicsMotion = PhysicsMotionComponent(linearVelocity: velocity)
        bullet.isEnabled = true
        return bullet
    }

    func despawn(_ bullet: ModelEntity) {
        bullet.isEnabled = false
        bullet.position = .zero
        bullet.physicsMotion?.linearVelocity = .zero
    }
}
```

**Key:** `isEnabled = false` stops rendering AND physics simulation for that entity. Much cheaper than `removeChild()` + `addChild()`.

---

## ParticleEmitterComponent

### Presets

```swift
// Built-in presets — attach to any entity
entity.components.set(ParticleEmitterComponent.Presets.fireworks)
entity.components.set(ParticleEmitterComponent.Presets.impact)   // explosion/smoke
entity.components.set(ParticleEmitterComponent.Presets.magic)
entity.components.set(ParticleEmitterComponent.Presets.rain)
entity.components.set(ParticleEmitterComponent.Presets.snow)
```

### Custom Particle Emitter

```swift
var particles = ParticleEmitterComponent()

// Emitter shape and size
particles.emitterShape = .sphere           // .point, .sphere, .box, .cylinder, .cone
particles.emitterShapeSize = [0.1, 0.1, 0.1]

// Particle properties
particles.mainEmitter.birthRate = 500       // particles per second
particles.mainEmitter.size = 0.02           // particle size
particles.mainEmitter.lifeSpan = 2.0        // seconds before particle dies
particles.speed = 0.5                       // initial velocity, set on the component

// Color over lifetime
particles.mainEmitter.color = .evolving(
    start: .single(.orange),
    end: .single(.red.withAlphaComponent(0))
)

// Size over lifetime
particles.mainEmitter.sizeMultiplierAtEndOfLifespan = 0.0  // shrink to nothing

// Gravity influence
particles.mainEmitter.acceleration = [0, -2, 0]  // slight downward pull

entity.components.set(particles)
```

### One-Shot Burst (Explosions, Impacts)

```swift
// Trigger a burst of particles (does not require continuous emission)
if let emitter = entity.components[ParticleEmitterComponent.self] {
    entity.components[ParticleEmitterComponent.self]?.burst()
}
```

---

## Triangle Budgets & Draw Call Reduction

### Hard Numbers

| Platform | Practical triangle budget | Notes |
|----------|--------------------------|-------|
| iPhone (non-Pro) | ~100K triangles | 60fps target |
| iPhone Pro | ~200K triangles | A17+ GPU |
| iPad Pro | ~300K triangles | M-series GPU |
| visionOS | ~500K triangles | Stereo rendering doubles cost |

### Built-in Shape Polygon Counts (Approximate)

| Shape | Triangles | Vertices |
|-------|-----------|----------|
| `generateBox(size: 0.1)` | 12 | 24 |
| `generateSphere(radius: 0.05)` | ~760 | ~382 |
| `generateCylinder(height:radius:)` | ~720 | ~362 |
| `generateCone(height:radius:)` | ~360 | ~182 |
| `generatePlane(width:depth:)` | 2 | 4 |

**`generateSphere` uses ~760 triangles per sphere.** If you need 100 spheres, that's 76K triangles just for spheres. Consider using lower-poly custom meshes via `MeshDescriptor` for game objects.

### Draw Call Reduction Strategies

1. **MeshInstancesComponent** — N identical meshes = 1 draw call instead of N
2. **Flatten entity hierarchy** — fewer parent entities = fewer render server updates
3. **Merge static geometry** — combine multiple static meshes into one `MeshDescriptor`
4. **Use `isEnabled = false`** for offscreen/pooled entities — stops rendering entirely
5. **Async loading** — `try await Entity(named:)` instead of the synchronous `Entity.load(named:)`, which blocks the main actor
6. **Reduce material count** — each unique material = separate draw call
7. **Texture atlasing** — one texture with multiple sub-images = one material

### Async Loading Pattern

```swift
// Load heavy models without blocking the frame
Task {
    let model = try await Entity(named: "boss_character")
    // Safely add on main actor
    await MainActor.run {
        scene.addChild(model)
    }
}
```

### Hierarchy Flattening

```swift
// BAD: deep hierarchy — many transform updates propagated to render server
let root = Entity()
let level1 = Entity(); root.addChild(level1)
let level2 = Entity(); level1.addChild(level2)
let level3 = Entity(); level2.addChild(level3)

// BETTER: flat hierarchy — fewer updates
let root = Entity()
root.addChild(entity1)
root.addChild(entity2)
root.addChild(entity3)
```

Every entity in the hierarchy is a potential update sent to the render server. Fewer ancestors = fewer matrix multiplications per frame.
