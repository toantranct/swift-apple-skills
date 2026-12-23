# RealityKit Game Physics — Advanced Reference

Collision shapes, filters, trigger volumes, force effects, physics joints, custom gravity.

---

## Collision Shapes

Three primitive shapes plus mesh-based options:

```swift
// Primitives
let box = ShapeResource.generateBox(width: 0.2, height: 0.1, depth: 0.3)
let sphere = ShapeResource.generateSphere(radius: 0.1)
let capsule = ShapeResource.generateCapsule(height: 0.3, radius: 0.05)

// Compound shape — multiple primitives in one CollisionComponent
// e.g. skateboard = deck box + 4 wheel spheres
let deck = ShapeResource.generateBox(width: 0.6, height: 0.05, depth: 0.15)
let wheel1 = ShapeResource.generateSphere(radius: 0.03).offsetBy(translation: [-0.2, -0.04, 0.06])
let wheel2 = ShapeResource.generateSphere(radius: 0.03).offsetBy(translation: [-0.2, -0.04, -0.06])
let wheel3 = ShapeResource.generateSphere(radius: 0.03).offsetBy(translation: [0.2, -0.04, 0.06])
let wheel4 = ShapeResource.generateSphere(radius: 0.03).offsetBy(translation: [0.2, -0.04, -0.06])
entity.collision = CollisionComponent(shapes: [deck, wheel1, wheel2, wheel3, wheel4])

// Convex hull from mesh — wraps tightly around geometry (async, can throw)
let collision = try await CollisionComponent(shapes: [.generateConvex(from: modelComponent.mesh)])

// Static mesh — concave shape, only for .static bodies (walls, terrain)
let collision = try await CollisionComponent(shapes: [.generateStaticMesh(from: modelComponent.mesh)])
```

**Rule of thumb:** Use primitives whenever possible. Convex/static mesh shapes are expensive. A box or sphere that roughly matches the object is almost always fine for games.

---

## Collision Filters & Groups

Control which entities collide with which. Without this, everything collides with everything.

```swift
// Define collision groups using raw bit values (up to 32 groups)
let playerGroup = CollisionGroup(rawValue: 1 << 0)
let enemyGroup = CollisionGroup(rawValue: 1 << 1)
let projectileGroup = CollisionGroup(rawValue: 1 << 2)
let pickupGroup = CollisionGroup(rawValue: 1 << 3)
let wallGroup = CollisionGroup(rawValue: 1 << 4)

// Player collides with enemies, walls, and pickups — NOT own projectiles
player.collision = CollisionComponent(
    shapes: [.generateCapsule(height: 1.8, radius: 0.3)],
    mode: .default,
    filter: CollisionFilter(group: playerGroup, mask: enemyGroup.union(wallGroup).union(pickupGroup))
)

// Player projectile collides with enemies and walls only
bullet.collision = CollisionComponent(
    shapes: [.generateSphere(radius: 0.02)],
    mode: .default,
    filter: CollisionFilter(group: projectileGroup, mask: enemyGroup.union(wallGroup))
)

// Enemy collides with player, projectiles, and walls
enemy.collision = CollisionComponent(
    shapes: [.generateCapsule(height: 1.5, radius: 0.3)],
    mode: .default,
    filter: CollisionFilter(group: enemyGroup, mask: playerGroup.union(projectileGroup).union(wallGroup))
)
```

**Key:** Collision is symmetric — if A's mask includes B's group, AND B's mask includes A's group, they collide. If either side excludes the other, no collision.

**Built-in filter:**
- `.default` — collides with everything

---

## Trigger Volumes

Detect overlap without physical response. Essential for pickups, damage zones, checkpoints.

```swift
// Pickup item — detects when player enters, no physical push
let pickup = ModelEntity(mesh: .generateSphere(radius: 0.1),
                         materials: [SimpleMaterial(color: .yellow, isMetallic: true)])
pickup.collision = CollisionComponent(
    shapes: [.generateSphere(radius: 0.15)],
    mode: .trigger,   // detect overlap only, no physics response
    filter: CollisionFilter(group: pickupGroup, mask: playerGroup)
)

// Damage zone — larger invisible trigger area
let damageZone = Entity()
damageZone.collision = CollisionComponent(
    shapes: [.generateBox(width: 2, height: 1, depth: 2)],
    mode: .trigger,
    filter: CollisionFilter(group: .default, mask: playerGroup)
)
```

**`.trigger` vs `.default`:** Trigger mode fires collision events but objects pass through each other. Default mode fires events AND applies physical forces.

---

## Collision Events (Modern API)

Use `content.subscribe` in RealityView, NOT the old `arView.scene.subscribe`.

```swift
RealityView { content in
    // ... setup entities ...

    // Unfiltered — fires for ALL collisions in scene (expensive in big scenes)
    collisionSub = content.subscribe(to: CollisionEvents.Began.self) { event in
        let a = event.entityA
        let b = event.entityB
    }

    // Per-entity — only fires when THIS entity collides (preferred)
    playerCollisionSub = content.subscribe(to: CollisionEvents.Began.self, on: playerEntity) { event in
        let other = event.entityB  // the thing player hit
        if other.components.has(PickupComponent.self) {
            collectPickup(other)
        }
    }
} // end RealityView

// Store subscriptions in @State to keep them alive
@State var collisionSub: EventSubscription?
@State var playerCollisionSub: EventSubscription?
```

**Three event types:**
- `CollisionEvents.Began` — fired once when contact starts
- `CollisionEvents.Updated` — fired every frame while contact continues
- `CollisionEvents.Ended` — fired once when contact breaks

**In a custom System** (preferred for games):
```swift
import Combine

final class CollisionSystem: System {
    // Scene.subscribe returns a Combine Cancellable, RealityView content an EventSubscription.
    private var subscription: (any Cancellable)?

    init(scene: RealityKit.Scene) {
        subscription = scene.subscribe(to: CollisionEvents.Began.self) { event in
            // handle collision
        }
    }
    func update(context: SceneUpdateContext) { }
}
```

---

## Force Effects

Apply continuous forces to physics bodies within a volume. Great for gravity wells, wind, magnetism.

```swift
// Built-in: constant radial pull toward center (gravity well)
let gravityWell = Entity()
gravityWell.components.set(ForceEffectComponent(effects: [
    ForceEffect(
        effect: ConstantRadialForceEffect(strength: -5.0),  // negative = pull inward
        mask: .all
    )
]))
gravityWell.components.set(CollisionComponent(
    shapes: [.generateSphere(radius: 3.0)],
    mode: .trigger
))

// Built-in: vortex (swirl around axis)
let tornado = Entity()
tornado.components.set(ForceEffectComponent(effects: [
    ForceEffect(
        effect: VortexForceEffect(strength: 2.0, axis: [0, 1, 0]),
        mask: .all
    )
]))

// Built-in: drag (slow down objects — air/water resistance)
let waterZone = Entity()
waterZone.components.set(ForceEffectComponent(effects: [
    ForceEffect(
        effect: DragForceEffect(strength: 3.0),
        mask: .all
    )
]))

// Built-in: turbulence (random forces — chaos)
let turbulenceZone = Entity()
turbulenceZone.components.set(ForceEffectComponent(effects: [
    ForceEffect(
        effect: TurbulenceForceEffect(strength: 1.0, smoothness: 0.5, speed: 1.0),
        mask: .all
    )
]))
```

### Custom Force Effect

Conform to `ForceEffectProtocol` (struct, not class):

```swift
struct PlanetaryGravity: ForceEffectProtocol {
    let gravitationalConstant: Float = 6.674e-3
    let planetMass: Float = 100.0

    var parameterTypes: PhysicsBodyParameterTypes { [.position, .distance] }
    var forceMode: ForceMode { .force }

    mutating func update(parameters: inout ForceEffectParameters) {
        guard let positions = parameters.positions,
              let distances = parameters.distances else { return }

        for i in 0..<parameters.physicsBodyCount {
            let distance = max(distances[i], 0.1) // clamp to avoid singularity
            let forceMagnitude = gravitationalConstant * planetMass / (distance * distance)
            let direction = -normalize(positions[i])
            parameters.setForce(direction * forceMagnitude, index: i)
        }
    }
}

// Once, at launch
PlanetaryGravity.register()

let planet = Entity()
planet.components.set(ForceEffectComponent(effects: [
    ForceEffect(effect: PlanetaryGravity(), mask: .all)
]))
```

---

## Physics Joints

Connect two physics bodies with constraints. Both entities need `PhysicsBodyComponent` and `CollisionComponent`.

```swift
// Step 1: Create pins on each entity (define where/how they connect)
let pin1 = entityA.pins.set(
    named: "hookA",
    position: [0, 0, 0.1],        // local-space attachment point
    orientation: .init(angle: 0, axis: [0, 1, 0])
)
let pin2 = entityB.pins.set(
    named: "hookB",
    position: [0, 0, -0.1],
    orientation: .init(angle: 0, axis: [0, 1, 0])
)

// Step 2: Create the joint

// Fixed — no movement allowed (welded together)
let fixed = PhysicsFixedJoint(pin0: pin1, pin1: pin2)

// Spherical — no translation, rotation on all axes (ball-and-socket)
var spherical = PhysicsSphericalJoint(pin0: pin1, pin1: pin2)
spherical.angularMotionAroundX = .range(-.pi/4 ... .pi/4)
spherical.angularMotionAroundY = .range(-.pi/4 ... .pi/4)
spherical.angularMotionAroundZ = .range(-.pi/4 ... .pi/4)

// Revolute — rotation around ONE axis only (hinge/door)
var hinge = PhysicsRevoluteJoint(pin0: pin1, pin1: pin2)
hinge.angularLimit = .range(-.pi/2 ... .pi/2)

// Prismatic — translation along ONE axis only (sliding door/piston)
var slider = PhysicsPrismaticJoint(pin0: pin1, pin1: pin2)
slider.linearLimit = .range(-0.5 ... 0.5)

// Custom — mix constraints per axis
var custom = PhysicsCustomJoint(pin0: pin1, pin1: pin2)
custom.angularMotionAroundX = .unlimited
custom.angularMotionAroundY = .limited
custom.angularMotionAroundZ = .unlimited
custom.linearMotionAlongX = .fixed
custom.linearMotionAlongY = .fixed
custom.linearMotionAlongZ = .fixed

// Step 3: Add to simulation
try entityA.addJoint(fixed)
```

---

## PhysicsSimulationComponent — Custom Gravity

Per-subtree gravity control (iOS 18+ / visionOS 2+):

```swift
// Zero gravity zone — add to a parent entity, all children inherit
let spaceZone = Entity()
var sim = PhysicsSimulationComponent()
sim.gravity = SIMD3<Float>(0, 0, 0)  // zero-g
spaceZone.components.set(sim)
// all children of spaceZone now float

// Low gravity (moon-like)
sim.gravity = SIMD3<Float>(0, -1.62, 0)

// Reversed gravity
sim.gravity = SIMD3<Float>(0, 9.81, 0)

// Solver quality tuning
sim.solverIterations = .init(positionIterations: 4, velocityIterations: 2)
```

**Default gravity** is `[0, -9.81, 0]`. Only affects entities in the subtree.

---

## PhysicsMotionComponent — Direct Velocity

For kinematic bodies — set velocity directly instead of applying forces:

```swift
entity.physicsBody = PhysicsBodyComponent(massProperties: .default, material: .default, mode: .kinematic)
entity.physicsMotion = PhysicsMotionComponent()

// Set linear velocity (meters/second)
entity.physicsMotion?.linearVelocity = [0, 0, -2.0]  // moving forward

// Set angular velocity (radians/second)
entity.physicsMotion?.angularVelocity = [0, 1.0, 0]  // spinning on Y axis
```

---

## Force Application Patterns

```swift
guard entity.components[PhysicsBodyComponent.self] != nil else { return }

// Continuous force — call every frame in a System update
entity.addForce([0, 0, -10], relativeTo: nil)

// Instant impulse — one-time push (e.g. explosion, jump)
entity.applyLinearImpulse([0, 5, 0], relativeTo: nil)

// Angular impulse — spin (e.g. hit impact)
entity.applyAngularImpulse([0, 2, 0], relativeTo: nil)

// Force at specific point — creates torque (e.g. hit one side of object)
entity.addForce([0, 0, -10], at: [0.1, 0, 0], relativeTo: nil)
```

**`addForce` vs `applyLinearImpulse`:** Force is continuous (apply every frame, multiplied by deltaTime internally). Impulse is instantaneous (apply once, e.g. on button press or collision).

---

## Raycasting

For shooting, line-of-sight checks, ground detection:

```swift
// Scene raycast — hits all collision shapes
// In a System or RealityView context, use scene.raycast:
let results = scene.raycast(
    origin: gunEntity.position(relativeTo: nil),
    direction: gunEntity.convert(direction: [0, 0, -1], to: nil),  // forward in world space
    length: 100,
    query: .all,
    mask: enemyGroup.union(wallGroup)  // only hit enemies and walls
)
if let hit = results.first {
    let hitEntity = hit.entity
    let hitPosition = hit.position  // world-space hit point
    let hitNormal = hit.normal      // surface normal at hit point
    let hitDistance = hit.distance
}
```
