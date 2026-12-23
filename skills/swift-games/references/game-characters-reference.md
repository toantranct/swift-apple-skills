# RealityKit Game Characters — Animation & Controller Reference

Character controller, skeletal animation, IK, blend shapes, animation layering.

---

## Character Controller

`CharacterControllerComponent` handles walking on surfaces, jumping, colliding with scene geometry. The character slides along walls and steps up small ledges automatically.

```swift
let character = try await Entity(named: "robot")

// Add character controller
character.components.set(CharacterControllerComponent(
    radius: 0.3,           // capsule collision radius
    height: 1.8,           // capsule collision height
    skinWidth: 0.01,       // small buffer to prevent tunneling
    slopeLimit: .pi / 4,       // max walkable slope angle (Float, radians)
    stepLimit: 0.3         // max step height character can walk up
))

// Movement — call from a System's update() each frame
character.moveCharacter(
    by: SIMD3<Float>(moveX, 0, moveZ) * speed * Float(context.deltaTime),
    deltaTime: context.deltaTime,
    relativeTo: nil
)

// Teleport — instant position change, skips physics interpolation
character.teleportCharacter(to: targetPosition, relativeTo: nil)
```

### Checking Grounded State

```swift
if let state = character.components[CharacterControllerStateComponent.self] {
    if state.isOnGround {
        // can jump
    }
    // state.velocity — current velocity
    // state.collisionFlags — which sides are touching (top, bottom, sides)
}
```

### Jumping Pattern

```swift
struct PlayerMovementSystem: System {
    static let query = EntityQuery(where: .has(CharacterControllerComponent.self) && .has(PlayerComponent.self))

    init(scene: RealityKit.Scene) {}

    func update(context: SceneUpdateContext) {
        for entity in context.entities(matching: Self.query, updatingSystemWhen: .rendering) {
            guard var player = entity.components[PlayerComponent.self] else { continue }
            let dt = Float(context.deltaTime)

            // Apply gravity to vertical velocity
            player.verticalVelocity -= 9.81 * dt

            // Jump if grounded and jump requested
            if let state = entity.components[CharacterControllerStateComponent.self],
               state.isOnGround, player.wantsJump {
                player.verticalVelocity = player.jumpForce
                player.wantsJump = false
            }

            let movement = SIMD3<Float>(
                player.moveDirection.x * player.speed * dt,
                player.verticalVelocity * dt,
                player.moveDirection.z * player.speed * dt
            )

            entity.moveCharacter(by: movement, deltaTime: dt, relativeTo: nil)
            entity.components[PlayerComponent.self] = player
        }
    }
}

struct PlayerComponent: Component {
    var speed: Float = 3.0
    var jumpForce: Float = 5.0
    var verticalVelocity: Float = 0
    var moveDirection: SIMD3<Float> = .zero
    var wantsJump: Bool = false
}
```

---

## Skeletal Animation Playback

### Loading and Playing Clips

```swift
// Entity(named:) keeps the animations. ModelEntity.loadModel() merges the meshes and drops them.
let character = try await Entity(named: "character")

// Play all available animations looping
for anim in character.availableAnimations {
    character.playAnimation(anim.repeat(duration: .infinity), transitionDuration: 0.3)
}

// Play specific animation by name
if let walkAnim = character.availableAnimations.first(where: { $0.name == "walk" }) {
    character.playAnimation(walkAnim.repeat(duration: .infinity), transitionDuration: 0.5)
}
```

### AnimationPlaybackController

```swift
let controller = character.playAnimation(walkAnim.repeat(duration: .infinity))

// Control playback
controller.pause()
controller.resume()
controller.speed = 2.0        // double speed
controller.speed = -1.0       // reverse
controller.blendFactor = 0.5  // 0 = no effect, 1 = full effect

// Scrub to specific time
controller.time = 1.5  // seconds into the animation
```

### Animation Layering

Play animations on separate layers — locomotion + upper-body can play simultaneously:

```swift
// Layer 0 (default): full-body walk
let walkController = character.playAnimation(
    walkAnim.repeat(duration: .infinity),
    transitionDuration: 0.3,
    startsPaused: false
)

// Layer 1: upper-body aim overlay
let aimController = character.playAnimation(
    aimAnim.repeat(duration: .infinity),
    transitionDuration: 0.2,
    separateAnimatedValue: true  // puts on separate layer
)
aimController.blendFactor = 0.8  // 80% aim influence over walk
```

### Animation Chaining (State Machine Pattern)

```swift
// Listen for animation completion
content.subscribe(to: AnimationEvents.PlaybackCompleted.self, on: character) { event in
    // Current animation finished — play next
    switch currentState {
    case .jumping:
        playAnimation(.landing)
    case .landing:
        playAnimation(.idle)
    case .attacking:
        playAnimation(.idle)
    default:
        break
    }
}
```

---

## Animation Blending

### BlendTreeAnimation

Smoothly merge two animations based on weight (e.g. walk ↔ run based on speed):

```swift
// walkAnim and runAnim are animation definitions you have already loaded.
let blendTree = BlendTreeAnimation<JointTransforms>(
    blend(
        BlendTreeSourceNode(source: walkAnim, name: "walk", weight: .value(0.7)),  // 70% walk
        BlendTreeSourceNode(source: runAnim, name: "run", weight: .value(0.3)),    // 30% run
        name: "walkRun"
    ),
    name: "locomotion"
)

let animView = AnimationView(source: blendTree, delay: 0, speed: 1.0)
let resource = try AnimationResource.generate(with: animView)
character.playAnimation(resource.repeat(duration: .infinity))
```

### FromToByAnimation (Procedural)

```swift
var targetTransform = entity.transform
targetTransform.translation.y += 0.5  // move up
targetTransform.rotation = simd_quatf(angle: .pi, axis: [0, 1, 0])  // rotate 180°

let anim = FromToByAnimation(
    to: targetTransform,
    duration: 1.0,
    timing: .easeInOut,
    bindTarget: .transform
)
let resource = try AnimationResource.generate(with: anim)
entity.playAnimation(resource)
```

### OrbitAnimation

```swift
let orbit = OrbitAnimation(
    duration: 5.0,
    axis: [0, 1, 0],          // orbit around Y
    startTransform: entity.transform,
    bindTarget: .transform
)
let resource = try AnimationResource.generate(with: orbit)
entity.playAnimation(resource.repeat(duration: .infinity))
```

---

## Inverse Kinematics (IK)

Procedurally move a character's limb to a target position. The solver calculates intermediate joint positions (e.g. move hand → elbow adjusts automatically). Requires iOS 18+ / visionOS 2+.

```swift
// Step 1: Create IK rig from the entity's skeleton
guard let modelComponent = character.components[ModelComponent.self] else { return }
let skeleton = modelComponent.mesh.skeleton!

var ikRig = try IKRig(for: skeleton)
ikRig.maxIterations = 10

// Step 2: Define a constraint (which joint to control)
// .point = position only, .orient = rotation only, .parent = both
let handConstraint = IKRig.Constraint.point(
    named: "left_hand_constraint",
    on: "left_hand_joint",
    positionWeight: [1, 1, 1]
)
ikRig.constraints.append(handConstraint)

// Step 3: Create IKResource and IKComponent
let ikResource = try IKResource(rig: ikRig)
var ikComponent = IKComponent(resource: ikResource)
character.components.set(ikComponent)

// Step 4: Update target each frame in a System
func update(context: SceneUpdateContext) {
    guard var ikComponent = character.components[IKComponent.self] else { return }

    // Set target position for the hand
    ikComponent.solvers[0].constraints["left_hand_constraint"]?.target.translation = targetWorldPos

    // Blend between animation and IK:
    // 0.0 = animation fully controls the joint
    // 1.0 = IK fully controls the joint
    ikComponent.solvers[0].constraints["left_hand_constraint"]?.animationOverrideWeight.position = 1.0

    character.components[IKComponent.self] = ikComponent
}
```

**Use cases:** Reaching for objects, aiming weapons, foot placement on uneven terrain, looking at targets.

---

## Blend Shapes (Morph Targets)

Deform a mesh between predefined shapes. Common for facial expressions, damage states. Requires iOS 18+ / visionOS 2+.

```swift
guard let model = entity as? ModelEntity,
      let modelComponent = model.components[ModelComponent.self] else { return }

// Create mapping from mesh
let mapping = BlendShapeWeightsMapping(meshResource: modelComponent.mesh)

// Create weights component
var weightsComponent = BlendShapeWeightsComponent(weightsMapping: mapping)

// Weights go from 0.0 to 1.0. Names come from the USD file.
weightsComponent.setWeight(0.8, named: "smile")
weightsComponent.setWeight(1.0, named: "blink_left")

entity.components.set(weightsComponent)
```

Weights are stored by index, so look the name up once per change:

```swift
extension BlendShapeWeightsComponent {
    mutating func setWeight(_ value: Float, named name: String) {
        guard var data = weightSet.default,
              let index = data.weightNames.firstIndex(of: name) else { return }
        data.weights[index] = value
        weightSet.default = data
    }
}
```

### Animating Blend Shapes Over Time

```swift
// In a System update — smoothly animate blend shape
func update(context: SceneUpdateContext) {
    guard var weights = entity.components[BlendShapeWeightsComponent.self] else { return }

    // Pulse a "glow" blend shape
    let t = Float(Date().timeIntervalSince1970)
    weights.setWeight((sin(t * 3.0) + 1.0) / 2.0, named: "glow")

    entity.components[BlendShapeWeightsComponent.self] = weights
}
```

---

## Skeletal Poses (Direct Bone Control)

Directly set bone transforms for procedural animation (head tracking, aim direction). Requires iOS 18+ / visionOS 2+.

```swift
guard var skeletal = entity.components[SkeletalPosesComponent.self] else { return }

// Get the default pose transform for a joint
let baseTransform = skeletal.poses.default  // [JointName: Transform]

// Override a specific joint's rotation (e.g. head look-at)
let lookRotation = simd_quatf(/* calculate look-at rotation */)
skeletal.poses.default = Transform(
    scale: baseTransform.scale,
    rotation: lookRotation,
    translation: baseTransform.translation
)

entity.components[SkeletalPosesComponent.self] = skeletal
```

**Tip:** For head-look or aim-direction, IK with `animationOverrideWeight` is usually better than direct skeletal poses because it handles the full joint chain naturally.

---

## AnimationLibraryComponent

Store multiple named animations on an entity for easy access:

```swift
var library = AnimationLibraryComponent()
library.animations["idle"] = idleAnimResource
library.animations["walk"] = walkAnimResource
library.animations["run"] = runAnimResource
library.animations["attack"] = attackAnimResource
entity.components.set(library)

// Later — play by name
if let library = entity.components[AnimationLibraryComponent.self],
   let walkAnim = library.animations["walk"] {
    entity.playAnimation(walkAnim.repeat(duration: .infinity), transitionDuration: 0.3)
}
```