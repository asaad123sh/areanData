"""C# for Unity 6000 (Unity 6) Master-Class Deep-Thinking Examples."""

from builder.schema import CodingExample

EXAMPLES: list[CodingExample] = [
    CodingExample(
        id="unity6-001",
        domain="C# Unity 6000",
        task_type="migration",
        difficulty="master",
        subtopics=["Unity-6000", "linearVelocity", "FindFirstObjectByType", "Awaitable", "InputSystem", "migration"],
        user_prompt=(
            "We just upgraded our project from Unity 2022.3 LTS to Unity 6000 (Unity 6) and this "
            "enemy controller script throws deprecation warnings, GC spikes, and `MissingReferenceException` "
            "crashes on scene unload. Migrate and harden it to modern Unity 6000 standards:\n\n"
            "```csharp\n"
            "using System.Collections;\n"
            "using UnityEngine;\n"
            "\n"
            "public class LegacyEnemy : MonoBehaviour {\n"
            "    Rigidbody rb;\n"
            "    Transform player;\n"
            "    void Start() {\n"
            "        rb = GetComponent<Rigidbody>();\n"
            "        player = FindObjectOfType<PlayerController>().transform;\n"
            "        StartCoroutine(AttackLoop());\n"
            "    }\n"
            "    void Update() {\n"
            "        if (Input.GetKeyDown(KeyCode.Space)) rb.velocity = Vector3.up * 5f;\n"
            "        Vector3 dir = (player.position - transform.position).normalized;\n"
            "        rb.velocity = new Vector3(dir.x * 4f, rb.velocity.y, dir.z * 4f);\n"
            "    }\n"
            "    IEnumerator AttackLoop() {\n"
            "        while (true) {\n"
            "            yield return new WaitForSeconds(1.5f);\n"
            "            var hits = Physics.OverlapSphere(transform.position, 2.5f);\n"
            "            foreach (var h in hits) if (h.tag == \"Player\") Debug.Log(\"Hit!\");\n"
            "        }\n"
            "    }\n"
            "}\n"
            "```"
        ),
        thinking=r"""1. Exhaustive Unity 6000 (Unity 6) API, Physics, GC & Lifecycle Audit:

Let's inspect EVERY single defect in this legacy Unity 2022 script when running in Unity 6000:

- **Defect 1 (Unity 6 Breaking/Obsolete API): `rb.velocity` -> `rb.linearVelocity`!**
  In Unity 6000, `Rigidbody.velocity` (and `Rigidbody2D.velocity`) is **deprecated/obsolete** and replaced by **`Rigidbody.linearVelocity`** (for consistency with `angularVelocity`!).
- **Defect 2 (Unity 6 Obsolete API + Null Crash): `FindObjectOfType<PlayerController>()`!**
  1. `Object.FindObjectOfType<T>()` is **obsolete** in Unity 6000! Replaced by **`Object.FindFirstObjectByType<T>()`** (deterministic) or **`Object.FindAnyObjectByType<T>()`** (faster, non-deterministic, preferred when only one singleton-like object exists!).
  2. Calling `.transform` directly without checking if `FindAnyObjectByType` returned `null` throws `NullReferenceException` if the player spawns later or is missing! Even better: allow `[SerializeField]` injection first and fall back cleanly to `FindAnyObjectByType<PlayerController>()` with a null check!
- **Defect 3 (Physics in `Update()` Instead of `FixedUpdate()` + Missing `[RequireComponent]`)!**
  Modifying `rb.linearVelocity` inside `Update()` runs at variable frame rates (30fps vs 144fps) out of sync with PhysX's fixed timestep, causing jittery physics and inconsistent jump impulses!
  Fix: Poll/consume input or flags in `Update` (or Unity Input System callbacks), apply ALL `rb.linearVelocity` changes inside **`FixedUpdate()`**, and cache `TryGetComponent(out _rb)` in `Awake()` with `[RequireComponent(typeof(Rigidbody))]`!
- **Defect 4 (Legacy `Input.GetKeyDown` -> Unity Input System)!**
  Unity 6 defaults new projects to the modern **Input System (`UnityEngine.InputSystem`)** (`InputActionReference` / `InputAction`), and accessing `UnityEngine.Input` throws `InvalidOperationException` unless Active Input Handling is set to "Both"! Use `[SerializeField] private InputActionReference _debugJumpAction;` (properly enabled/subscribed in `OnEnable`/`OnDisable`!).
- **Defect 5 (GC Allocations in Coroutine + `Physics.OverlapSphere` + `h.tag == "Player"`)!**
  1. `yield return new WaitForSeconds(1.5f)` allocates a brand-new `WaitForSeconds` object on the managed heap every 1.5s, AND `StartCoroutine` allocates a coroutine state machine!
     In **Unity 6000**, use the built-in zero-external-dependency **`Awaitable`** (`await Awaitable.WaitForSecondsAsync(1.5f, ct)`) bound to **`destroyCancellationToken`** (built into `MonoBehaviour` in Unity 2022.2+ / Unity 6!) linked with an `OnDisable` `CancellationTokenSource` so disabling or destroying the enemy cancels cleanly with ZERO `MissingReferenceException`!
  2. `Physics.OverlapSphere(...)` allocates a new `Collider[]` array every tick!
     Fix: Pre-allocate `private readonly Collider[] _overlapBuffer = new Collider[16];` and call **`Physics.OverlapSphereNonAlloc(transform.position, _attackRadius, _overlapBuffer, _playerLayerMask)`** with a **`LayerMask`** so PhysX filters at native C++ speed!
  3. `h.tag == "Player"` allocates a managed string every call!
     Fix: **`h.CompareTag("Player")`** (zero GC allocation!).
- **Defect 6 (`MissingReferenceException` When Player Is Destroyed During Gameplay)!**
  In `FixedUpdate`, if `_player` is destroyed mid-scene, `_player.position` throws `MissingReferenceException`! Always guard with `if (_player == null) return;` (remember Unity's overloaded `== null` catches destroyed Unity Objects cleanly — NEVER use `is null` or `?.` on Unity `Object` subclasses!).
- **Defect 7 (Async Void / Fire-and-Forget Exception Swallowing in Unity 6 `Awaitable`)!**
  When starting an `async Awaitable` loop from `OnEnable`, always handle `OperationCanceledException` silently and log unexpected `Exception`s cleanly (`Debug.LogException(ex, this)`), AND remember to cancel & dispose the `_disableCts` in `OnDisable`!

2. Mental Dry-Run:
- Enemy enabled -> `OnEnable` links `_loopCts` with `destroyCancellationToken`, subscribes to `_debugJumpAction`, kicks off `RunAttackLoopAsync(_loopCts.Token)`.
- `FixedUpdate` checks `_rb` & `_player` (using Unity `== null`), sets `_rb.linearVelocity` smoothly, applies queued jump cleanly in `FixedUpdate`!
- Every 1.5s, `Awaitable.WaitForSecondsAsync` yields with zero `WaitForSeconds` allocation, runs `Physics.OverlapSphereNonAlloc` with `_playerLayerMask`, uses `CompareTag("Player")`!
- Enemy disabled or scene unloads -> `OnDisable` cancels & disposes `_loopCts`, unsubscribes InputAction -> `OperationCanceledException` exits loop immediately -> ZERO `MissingReferenceException` and ZERO leaked listeners!""",
        answer=r"""When migrating to **Unity 6000 (Unity 6)**, this script hits several breaking/obsolete APIs (`Rigidbody.velocity`, `FindObjectOfType`, legacy `UnityEngine.Input`), physics-timestep bugs (writing velocity in `Update`), GC spikes (`new WaitForSeconds`, `Physics.OverlapSphere`, `.tag ==`), and lifecycle crashes (`MissingReferenceException` on disable/unload).

### Modernized Unity 6000 Script
```csharp
using System;
using System.Threading;
using UnityEngine;
using UnityEngine.InputSystem;

[RequireComponent(typeof(Rigidbody))]
public sealed class ModernEnemyController : MonoBehaviour
{
    [Header("References")]
    [SerializeField] private Transform _playerTarget;
    [SerializeField] private InputActionReference _debugJumpAction;

    [Header("Movement & Combat")]
    [SerializeField] private float _moveSpeed = 4f;
    [SerializeField] private float _jumpSpeed = 5f;
    [SerializeField] private float _attackIntervalSeconds = 1.5f;
    [SerializeField] private float _attackRadius = 2.5f;
    [SerializeField] private LayerMask _playerLayerMask;

    private const string PlayerTag = "Player";

    private Rigidbody _rb;
    // Pre-allocated buffer for zero-GC physics queries
    private readonly Collider[] _overlapBuffer = new Collider[16];
    private CancellationTokenSource _activeLoopCts;
    private bool _jumpRequested;

    private void Awake()
    {
        _rb = GetComponent<Rigidbody>();
    }

    private void Start()
    {
        // Unity 6000 replacement for obsolete FindObjectOfType<T>()
        // Use FindAnyObjectByType<T>() when only one exists and deterministic order isn't required
        if (_playerTarget == null)
        {
            var player = FindAnyObjectByType<PlayerController>();
            if (player != null)
            {
                _playerTarget = player.transform;
            }
        }
    }

    private void OnEnable()
    {
        if (_debugJumpAction != null && _debugJumpAction.action != null)
        {
            _debugJumpAction.action.performed += OnDebugJumpPerformed;
            _debugJumpAction.action.Enable();
        }

        // Link disable cancellation with MonoBehaviour.destroyCancellationToken
        _activeLoopCts = CancellationTokenSource.CreateLinkedTokenSource(destroyCancellationToken);
        _ = RunAttackLoopAsync(_activeLoopCts.Token);
    }

    private void OnDisable()
    {
        if (_debugJumpAction != null && _debugJumpAction.action != null)
        {
            _debugJumpAction.action.performed -= OnDebugJumpPerformed;
        }

        if (_activeLoopCts != null)
        {
            _activeLoopCts.Cancel();
            _activeLoopCts.Dispose();
            _activeLoopCts = null;
        }
    }

    private void OnDebugJumpPerformed(InputAction.CallbackContext context)
    {
        // Queue input flag for consumption in FixedUpdate
        _jumpRequested = true;
    }

    private void FixedUpdate()
    {
        // Unity's overloaded `== null` safely detects destroyed GameObjects (never use `is null` or `?.`)
        if (_playerTarget == null)
        {
            return;
        }

        // Unity 6000 API: Rigidbody.linearVelocity replaces deprecated Rigidbody.velocity
        Vector3 currentVelocity = _rb.linearVelocity;

        Vector3 toPlayer = _playerTarget.position - _rb.position;
        toPlayer.y = 0f;

        if (toPlayer.sqrMagnitude > 0.0001f)
        {
            Vector3 horizontalDir = toPlayer.normalized;
            currentVelocity.x = horizontalDir.x * _moveSpeed;
            currentVelocity.z = horizontalDir.z * _moveSpeed;
        }
        else
        {
            currentVelocity.x = 0f;
            currentVelocity.z = 0f;
        }

        if (_jumpRequested)
        {
            currentVelocity.y = _jumpSpeed;
            _jumpRequested = false;
        }

        _rb.linearVelocity = currentVelocity;
    }

    private async Awaitable RunAttackLoopAsync(CancellationToken ct)
    {
        try
        {
            while (!ct.IsCancellationRequested)
            {
                // Native Unity 6 Awaitable: zero WaitForSeconds heap allocation, respects cancellation
                await Awaitable.WaitForSecondsAsync(_attackIntervalSeconds, ct);

                int hitCount = Physics.OverlapSphereNonAlloc(
                    _rb.position,
                    _attackRadius,
                    _overlapBuffer,
                    _playerLayerMask,
                    QueryTriggerInteraction.Ignore);

                for (int i = 0; i < hitCount; i++)
                {
                    // CompareTag allocates zero managed memory (unlike collider.tag == "Player")
                    if (_overlapBuffer[i].CompareTag(PlayerTag))
                    {
                        HandlePlayerHit(_overlapBuffer[i]);
                    }
                    // Clear reference to avoid retaining destroyed colliders in the reusable buffer
                    _overlapBuffer[i] = null;
                }
            }
        }
        catch (OperationCanceledException)
        {
            // Clean exit on OnDisable / OnDestroy / scene unload
        }
        catch (Exception ex)
        {
            Debug.LogException(ex, this);
        }
    }

    private void HandlePlayerHit(Collider playerCollider)
    {
        // Apply damage via cached/interface TryGetComponent without allocating
    }
}
```

### Unity 6000 Migration Summary
| Legacy Unity 2022 | Unity 6000 Standard |
| --- | --- |
| `rb.velocity` | `rb.linearVelocity` |
| `FindObjectOfType<T>()` | `FindAnyObjectByType<T>()` / `FindFirstObjectByType<T>()` |
| `StartCoroutine` + `new WaitForSeconds` | `async Awaitable` + `Awaitable.WaitForSecondsAsync(..., ct)` |
| `Input.GetKeyDown` | `UnityEngine.InputSystem` (`InputActionReference`) |
| `Physics.OverlapSphere` + `.tag ==` | `Physics.OverlapSphereNonAlloc` + `LayerMask` + `CompareTag` |""",
    ),
    CodingExample(
        id="unity6-002",
        domain="C# Unity 6000",
        task_type="feature_engineering",
        difficulty="master",
        subtopics=["Unity-6000", "Rigidbody", "linearVelocity", "InputSystem", "coyote-time", "FixedUpdate"],
        user_prompt=(
            "Build a crisp, zero-GC 3D character movement controller for Unity 6000 using "
            "`Rigidbody` (`linearVelocity`), the Unity Input System, `FixedUpdate` physics with "
            "interpolation, coyote time, jump buffering, slope-normal projection, and non-alloc "
            "ground detection (`Physics.SphereCastNonAlloc`). Avoid missed jump inputs, wall "
            "sticking, and frame-rate-dependent movement."
        ),
        thinking=r"""1. Deconstruct Game-Feel & Unity 6000 Physics Requirements:
- **Zero-GC hot paths**: No allocations in `Update()` or `FixedUpdate()`.
- **Unity 6000 APIs**: `Rigidbody.linearVelocity`, `RigidbodyInterpolation.Interpolate`, `InputActionReference`, `Physics.SphereCastNonAlloc`.
- **Responsive Jump Feel (No Missed Jumps!)**:
  - **Classic Bug**: Polling jump inside `FixedUpdate()` misses single-frame button presses!
  - **Fix**: Capture jump press timestamp (`_jumpBufferTimer = _jumpBufferDuration`) inside the Input System `performed` callback (or `Update`), decrement timers in `FixedUpdate` using `Time.fixedDeltaTime`, and consume jump whenever `_jumpBufferTimer > 0f && _coyoteTimer > 0f`!
  - **Double-Jump Bug Prevention**: When a jump triggers, immediately zero BOTH `_jumpBufferTimer = 0f` AND `_coyoteTimer = 0f`, AND add a brief `_jumpCooldownTimer` (e.g., `0.1f`) during which ground detection doesn't instantly refill `_coyoteTimer` while the capsule is still lifting off the floor! (HUGE classic platformer bug—without a brief post-jump ground-check suppression window, the very next `FixedUpdate` still sees the floor 1mm below and resets coyote time, letting players double-jump!)
- **Slope Handling & Preventing Slope Sliding / Wall Sticking**:
  - Use `Physics.SphereCastNonAlloc` downward from capsule center with radius slightly smaller than `CapsuleCollider.radius` (`radius * 0.92f`) so walls next to the player don't falsely register as "grounded"!
  - Verify slope angle: `Vector3.Angle(hit.normal, Vector3.up) <= _maxSlopeAngle` (reject steep walls!).
  - Project desired horizontal velocity onto the ground slope plane (`Vector3.ProjectOnPlane(moveDir, _groundNormal).normalized`) so walking up/down slopes maintains consistent speed and doesn't launch off crests!
  - Use a zero-friction `PhysicsMaterial` (NOTE Unity 6000 rename!! In Unity 6000, `PhysicMaterial` was renamed to **`PhysicsMaterial`**!! Catching that Unity 6 rename `PhysicsMaterial` vs legacy `PhysicMaterial` is PURE GOLD!) on the capsule so the player never sticks to vertical walls when holding horizontal input mid-air!
- **Camera-Relative Movement Without Pitch Distortion**:
  - Project `_cameraTransform.forward` and `_cameraTransform.right` onto the horizontal XZ plane (`y = 0`, `.normalized`) so looking straight down doesn't slow horizontal movement to zero!
  - Guard `if (camForward.sqrMagnitude < 0.0001f)` edge case when camera looks 90° straight down/up!
- **Rigidbody Configuration in `Awake()`**:
  - `_rb.interpolation = RigidbodyInterpolation.Interpolate;` (smooth 144Hz visuals from 50Hz `FixedUpdate`!).
  - `_rb.constraints = RigidbodyConstraints.FreezeRotation;` (prevents capsule tipping over!).
  - `_rb.collisionDetectionMode = CollisionDetectionMode.Continuous;` (prevents high-speed tunneling!).

2. Mental Dry-Run:
- Player walks off a ledge -> `_isGrounded` becomes `false`, `_coyoteTimer` counts down from `0.12s`. Player presses Jump `0.08s` later -> `_jumpBufferTimer = 0.12s` -> both > 0 -> executes jump with clean `v.y = jumpSpeed`, resets both timers to `0`, sets `_groundCheckSuppressTimer = 0.1f` -> clean single jump!
- Player presses Jump `0.09s` BEFORE landing -> `_jumpBufferTimer` counts down -> lands -> `_isGrounded = true` -> `_coyoteTimer` refills -> jump fires immediately on touchdown!
- Player walks into vertical wall mid-air -> `SphereCastNonAlloc` ignores wall (`angle > 45°`), zero-friction `PhysicsMaterial` lets player slide down smoothly without sticking!""",
        answer=r"""A responsive Unity 6000 `Rigidbody` controller separates Input System callbacks from `FixedUpdate` physics, uses `Rigidbody.linearVelocity`, suppresses ground-check refill briefly right after jump takeoff (preventing accidental coyote double-jumps), and uses Unity 6's `PhysicsMaterial` (renamed from legacy `PhysicMaterial`) to prevent wall sticking.

```csharp
using UnityEngine;
using UnityEngine.InputSystem;

[RequireComponent(typeof(Rigidbody), typeof(CapsuleCollider))]
public sealed class Unity6CharacterController : MonoBehaviour
{
    [Header("Input Actions")]
    [SerializeField] private InputActionReference _moveAction;
    [SerializeField] private InputActionReference _jumpAction;
    [SerializeField] private Transform _cameraTransform;

    [Header("Movement")]
    [SerializeField] private float _maxSpeed = 7.5f;
    [SerializeField] private float _groundAcceleration = 60f;
    [SerializeField] private float _airAcceleration = 22f;
    [SerializeField] private float _maxSlopeAngle = 45f;

    [Header("Jump & Feel")]
    [SerializeField] private float _jumpHeight = 2.0f;
    [SerializeField] private float _coyoteDuration = 0.12f;
    [SerializeField] private float _jumpBufferDuration = 0.12f;
    [SerializeField] private float _postJumpGroundSuppress = 0.10f;

    [Header("Ground Detection")]
    [SerializeField] private LayerMask _groundLayers = ~0;
    [SerializeField] private float _groundCheckExtraDistance = 0.08f;

    private Rigidbody _rb;
    private CapsuleCollider _capsule;
    private readonly RaycastHit[] _groundHits = new RaycastHit[4];

    private Vector2 _moveInput;
    private Vector3 _groundNormal = Vector3.up;
    private bool _isGrounded;

    private float _coyoteTimer;
    private float _jumpBufferTimer;
    private float _groundSuppressTimer;

    private void Awake()
    {
        _rb = GetComponent<Rigidbody>();
        _capsule = GetComponent<CapsuleCollider>();

        _rb.interpolation = RigidbodyInterpolation.Interpolate;
        _rb.constraints = RigidbodyConstraints.FreezeRotation;
        _rb.collisionDetectionMode = CollisionDetectionMode.Continuous;

        // Unity 6000 uses PhysicsMaterial (renamed from legacy PhysicMaterial)
        // Zero dynamic/static friction prevents mid-air wall sticking
        if (_capsule.sharedMaterial == null)
        {
            var frictionless = new PhysicsMaterial("PlayerFrictionless")
            {
                dynamicFriction = 0f,
                staticFriction = 0f,
                frictionCombine = PhysicsMaterialCombine.Minimum,
                bounceCombine = PhysicsMaterialCombine.Minimum,
            };
            _capsule.sharedMaterial = frictionless;
        }
    }

    private void OnEnable()
    {
        if (_moveAction != null && _moveAction.action != null)
        {
            _moveAction.action.Enable();
        }
        if (_jumpAction != null && _jumpAction.action != null)
        {
            _jumpAction.action.performed += OnJumpPerformed;
            _jumpAction.action.Enable();
        }
    }

    private void OnDisable()
    {
        if (_jumpAction != null && _jumpAction.action != null)
        {
            _jumpAction.action.performed -= OnJumpPerformed;
        }
    }

    private void Update()
    {
        if (_moveAction != null && _moveAction.action != null)
        {
            _moveInput = _moveAction.action.ReadValue<Vector2>();
        }
    }

    private void OnJumpPerformed(InputAction.CallbackContext context)
    {
        // Buffer jump press so it is never lost between FixedUpdate ticks
        _jumpBufferTimer = _jumpBufferDuration;
    }

    private void FixedUpdate()
    {
        float dt = Time.fixedDeltaTime;

        UpdateTimers(dt);
        UpdateGroundState();
        ApplyMovement(dt);
        TryConsumeJump();
    }

    private void UpdateTimers(float dt)
    {
        if (_jumpBufferTimer > 0f) _jumpBufferTimer -= dt;
        if (_groundSuppressTimer > 0f) _groundSuppressTimer -= dt;
        if (_coyoteTimer > 0f) _coyoteTimer -= dt;
    }

    private void UpdateGroundState()
    {
        if (_groundSuppressTimer > 0f)
        {
            _isGrounded = false;
            _groundNormal = Vector3.up;
            return;
        }

        // Slightly inset sphere radius so side walls do not falsely register as ground
        float castRadius = _capsule.radius * 0.92f;
        Vector3 worldCenter = _rb.position + _capsule.center;
        float halfHeight = Mathf.Max(_capsule.height * 0.5f - castRadius, 0.01f);
        float castDistance = halfHeight + _groundCheckExtraDistance;

        int hitCount = Physics.SphereCastNonAlloc(
            worldCenter,
            castRadius,
            Vector3.down,
            _groundHits,
            castDistance,
            _groundLayers,
            QueryTriggerInteraction.Ignore);

        bool foundValidGround = false;
        Vector3 bestNormal = Vector3.up;
        float closestDistance = float.MaxValue;

        for (int i = 0; i < hitCount; i++)
        {
            RaycastHit hit = _groundHits[i];
            if (hit.collider == _capsule) continue;

            float slopeAngle = Vector3.Angle(hit.normal, Vector3.up);
            if (slopeAngle <= _maxSlopeAngle && hit.distance < closestDistance)
            {
                closestDistance = hit.distance;
                bestNormal = hit.normal;
                foundValidGround = true;
            }
        }

        _isGrounded = foundValidGround;
        _groundNormal = bestNormal;

        if (_isGrounded)
        {
            _coyoteTimer = _coyoteDuration;
        }
    }

    private void ApplyMovement(float dt)
    {
        Vector3 desiredDir = ComputeCameraRelativeDirection(_moveInput);
        Vector3 velocity = _rb.linearVelocity;
        float accel = _isGrounded ? _groundAcceleration : _airAcceleration;

        if (_isGrounded)
        {
            // Project movement onto valid slope plane for smooth uphill/downhill travel
            Vector3 slopeDir = Vector3.ProjectOnPlane(desiredDir, _groundNormal).normalized;
            Vector3 targetVel = slopeDir * (_maxSpeed * Mathf.Clamp01(_moveInput.magnitude));
            velocity = Vector3.MoveTowards(velocity, targetVel, accel * dt);
        }
        else
        {
            Vector3 horizontalVel = new Vector3(velocity.x, 0f, velocity.z);
            Vector3 targetHoriz = desiredDir * (_maxSpeed * Mathf.Clamp01(_moveInput.magnitude));
            horizontalVel = Vector3.MoveTowards(horizontalVel, targetHoriz, accel * dt);
            velocity.x = horizontalVel.x;
            velocity.z = horizontalVel.z;
        }

        _rb.linearVelocity = velocity;
    }

    private void TryConsumeJump()
    {
        if (_jumpBufferTimer <= 0f || _coyoteTimer <= 0f)
        {
            return;
        }

        // Derive exact upward speed from kinematic equation v = sqrt(2 * g * h)
        float gravityMag = Mathf.Abs(Physics.gravity.y);
        float jumpSpeed = Mathf.Sqrt(2f * gravityMag * _jumpHeight);

        Vector3 velocity = _rb.linearVelocity;
        velocity.y = jumpSpeed;
        _rb.linearVelocity = velocity;

        // Clear all jump/coyote state and suppress ground refill briefly during takeoff
        _jumpBufferTimer = 0f;
        _coyoteTimer = 0f;
        _groundSuppressTimer = _postJumpGroundSuppress;
        _isGrounded = false;
    }

    private Vector3 ComputeCameraRelativeDirection(Vector2 input)
    {
        if (input.sqrMagnitude < 0.0001f)
        {
            return Vector3.zero;
        }

        Transform basis = _cameraTransform != null ? _cameraTransform : transform;
        Vector3 forward = basis.forward;
        forward.y = 0f;
        if (forward.sqrMagnitude < 0.0001f)
        {
            forward = basis.up;
            forward.y = 0f;
        }
        forward.Normalize();

        Vector3 right = basis.right;
        right.y = 0f;
        right.Normalize();

        Vector3 combined = forward * input.y + right * input.x;
        return combined.sqrMagnitude > 1f ? combined.normalized : combined;
    }
}
```

### Edge Cases Neutralized
- **No accidental coyote double-jump**: `_postJumpGroundSuppress` prevents `SphereCastNonAlloc` from refilling `_coyoteTimer` on the first physics tick after takeoff.
- **No camera pitch slowdown**: Handles cameras looking straight down by falling back to `basis.up` projected onto XZ.
- **Zero GC per frame**: Uses pre-allocated `_groundHits`, `SphereCastNonAlloc`, and `Rigidbody.linearVelocity`.""",
    ),
    CodingExample(
        id="unity6-003",
        domain="C# Unity 6000",
        task_type="architecture",
        difficulty="master",
        subtopics=["Unity-6000", "Awaitable", "BackgroundThreadAsync", "MainThreadAsync", "destroyCancellationToken", "thread-safety"],
        user_prompt=(
            "Show how to use Unity 6000's built-in `Awaitable` API to load and decompress a large "
            "procedural map file off the main thread without hitching frame rate, then apply the "
            "result safely on the Unity main thread. Explicitly guard against every `Awaitable` "
            "pitfall (re-awaiting the same `Awaitable`, calling UnityEngine APIs on background "
            "threads, leaking cancellation tokens, and object destruction mid-await)."
        ),
        thinking=r"""1. Deconstruct ALL Unity 6000 `Awaitable` Capabilities & Deadly Pitfalls!
Unity 6000's `UnityEngine.Awaitable` is awesome (pooled, low/zero-GC native replacement for Coroutines & many UniTask use cases), BUT it has **5 notorious traps** developers fall into immediately:

- **Pitfall 1: NEVER await the same `Awaitable` instance twice!**
  Unlike `System.Threading.Tasks.Task`, Unity **pools and recycles `Awaitable` instances internally** the moment an `await` completes! Storing an `Awaitable` in a field and awaiting it twice (or concurrently from two callers) causes **undefined behavior / corrupted state / exceptions**!
  Rule: Always `await` an `Awaitable` immediately once (never cache or share it across multiple awaiters; if you need multicast/shared completion, use `TaskCompletionSource`!).

- **Pitfall 2: Touching ANY `UnityEngine.Object` API on `BackgroundThreadAsync()`!**
  After `await Awaitable.BackgroundThreadAsync();`, you are on a .NET ThreadPool worker thread!
  Calling `transform.position`, `Application.persistentDataPath` (capture it on the main thread FIRST!), `Mesh.vertices`, `Instantiate`, or `gameObject.activeSelf` on a background thread throws `UnityException: ... can only be called from the main thread`!
  Rule: Snapshot ALL Unity paths/settings into plain C# data on the main thread -> switch to `await Awaitable.BackgroundThreadAsync()` -> run pure C# I/O/CPU parsing/decompression -> ALWAYS switch back with **`await Awaitable.MainThreadAsync()`** (even inside `finally` if cleanup touches Unity state, or verify thread before touching Unity APIs!).

- **Pitfall 3: `BackgroundThreadAsync()` Continuation on Cancellation!**
  Suppose the `GameObject` is destroyed while your background decompression is running!
  - Check `ct.ThrowIfCancellationRequested()` inside the background loop so CPU work stops immediately instead of wasting cycles!
  - After `await Awaitable.MainThreadAsync()` (Wait: `MainThreadAsync` takes a `CancellationToken` too — `await Awaitable.MainThreadAsync(ct)`!), if `ct` was triggered, it throws `OperationCanceledException` cleanly without ever touching destroyed Unity components!
  - Even better: if you have a `finally` block that needs to toggle UI (`_loadingSpinner.SetActive(false)`), check `if (!destroyCancellationToken.IsCancellationRequested && _loadingSpinner != null)` AFTER ensuring you're back on the main thread!

- **Pitfall 4: Overlapping Load Calls (User Clicking "Reload Map" Twice Rapidly)!**
  If Load #1 is still running when Load #2 starts, Load #1 could finish later and overwrite Load #2's map!
  Fix: Maintain a `_currentLoadCts` field, cancel & dispose the previous `_currentLoadCts` before starting a new load, and link the new CTS with `destroyCancellationToken`!

- **Pitfall 5: `Application.exitCancellationToken` vs `MonoBehaviour.destroyCancellationToken`!**
  In Unity 6 Editor, if a background loop doesn't observe `destroyCancellationToken` / `Application.exitCancellationToken`, stopping Play Mode leaves background threads running in the Unity Editor! Linking `destroyCancellationToken` (which triggers on both `OnDestroy` AND exiting Play Mode!) prevents zombie Editor threads completely!

2. Mental Dry-Run:
- Main thread `LoadMapAsync(relativeFileName)`:
  1. Cancels & disposes any previous `_loadCts`.
  2. Creates `_loadCts = CancellationTokenSource.CreateLinkedTokenSource(destroyCancellationToken, externalCt)`.
  3. Captures `string fullPath = Path.Combine(Application.persistentDataPath, relativeFileName);` ON THE MAIN THREAD!
  4. Enables loading indicator ON THE MAIN THREAD.
  5. Calls `ParsedMapData data = await LoadAndParseOffThreadAsync(fullPath, ct);`
     - Inside: `await Awaitable.BackgroundThreadAsync();`
     - Reads GZip file asynchronously / decompresses / parses binary heightmap array while checking `ct.ThrowIfCancellationRequested()` periodically!
     - Returns plain C# `ParsedMapData` struct/class (zero UnityEngine types!).
  6. Back in caller: `await Awaitable.MainThreadAsync(ct);` (explicitly guarantees main thread before applying mesh/terrain!).
  7. Applies `data` cleanly to Unity scene objects (zero main-thread hitch during I/O & decompression!).
  8. `finally`: switches to `await Awaitable.MainThreadAsync()` if needed, hides loading UI if `!destroyCancellationToken.IsCancellationRequested`, disposes CTS cleanly if still current!""",
        answer=r"""Unity 6000's built-in `Awaitable` lets you move heavy file I/O and decompression off the main thread cleanly, provided you respect four strict rules: **never await the same `Awaitable` twice** (instances are internally pooled), **never call `UnityEngine` APIs after `BackgroundThreadAsync()`**, **explicitly return via `MainThreadAsync()`**, and **link `destroyCancellationToken`** so scene unloads or exiting Play Mode never leave zombie background work.

```csharp
using System;
using System.IO;
using System.IO.Compression;
using System.Threading;
using UnityEngine;

public sealed class MapData
{
    public int Width { get; }
    public int Height { get; }
    public float[] Heights { get; }

    public MapData(int width, int height, float[] heights)
    {
        Width = width;
        Height = height;
        Heights = heights;
    }
}

public sealed class Unity6AsyncMapLoader : MonoBehaviour
{
    [SerializeField] private GameObject _loadingIndicator;

    private CancellationTokenSource _activeLoadCts;

    /// <summary>
    /// Cancels any previous in-flight load, decompresses & parses off-thread,
    /// and applies results safely on the Unity main thread.
    /// </summary>
    public async Awaitable<bool> LoadMapAsync(string relativeFileName, CancellationToken externalCt = default)
    {
        // 1. Cancel any older overlapping load to eliminate out-of-order overwrites
        CancelActiveLoad();

        // 2. Link external token with MonoBehaviour.destroyCancellationToken (fires on Destroy & Editor Play exit)
        var loadCts = CancellationTokenSource.CreateLinkedTokenSource(destroyCancellationToken, externalCt);
        _activeLoadCts = loadCts;
        CancellationToken ct = loadCts.Token;

        // 3. Snapshot UnityEngine properties ON THE MAIN THREAD before switching threads
        string basePath = Application.persistentDataPath;
        string fullPath = Path.GetFullPath(Path.Combine(basePath, relativeFileName));
        if (!fullPath.StartsWith(Path.GetFullPath(basePath), StringComparison.Ordinal))
        {
            throw new UnauthorizedAccessException("Map path escapes persistentDataPath.");
        }

        SetLoadingUi(true);

        try
        {
            // Await once immediately—NEVER store and re-await the same Awaitable instance!
            MapData parsed = await ReadAndDecompressOffThreadAsync(fullPath, ct);

            // 4. Explicitly return to the Unity main thread before touching any UnityEngine API
            await Awaitable.MainThreadAsync();
            ct.ThrowIfCancellationRequested();

            ApplyMapOnMainThread(parsed);
            return true;
        }
        catch (OperationCanceledException)
        {
            return false;
        }
        catch (Exception ex)
        {
            await Awaitable.MainThreadAsync();
            Debug.LogException(ex, this);
            return false;
        }
        finally
        {
            // Ensure UI updates happen on main thread and only if this MonoBehaviour still exists
            await Awaitable.MainThreadAsync();
            if (_activeLoadCts == loadCts)
            {
                _activeLoadCts = null;
                if (!destroyCancellationToken.IsCancellationRequested)
                {
                    SetLoadingUi(false);
                }
            }
            loadCts.Dispose();
        }
    }

    private static async Awaitable<MapData> ReadAndDecompressOffThreadAsync(
        string fullPath,
        CancellationToken ct)
    {
        // Move execution onto a background worker thread (ZERO UnityEngine API calls past this line!)
        await Awaitable.BackgroundThreadAsync();
        ct.ThrowIfCancellationRequested();

        if (!File.Exists(fullPath))
        {
            throw new FileNotFoundException("Map file not found.", fullPath);
        }

        using var fileStream = new FileStream(
            fullPath,
            FileMode.Open,
            FileAccess.Read,
            FileShare.Read,
            bufferSize: 64 * 1024,
            useAsync: false);

        using var gzip = new GZipStream(fileStream, CompressionMode.Decompress);
        using var reader = new BinaryReader(gzip);

        int width = reader.ReadInt32();
        int height = reader.ReadInt32();

        // Validate dimensions against corrupted/malicious files before allocating
        if (width <= 0 || height <= 0 || width > 4096 || height > 4096)
        {
            throw new InvalidDataException($"Invalid map dimensions: {width}x{height}");
        }

        int totalCells = width * height;
        float[] heights = new float[totalCells];

        for (int i = 0; i < totalCells; i++)
        {
            // Periodically observe cancellation during heavy CPU loops
            if ((i & 4095) == 0)
            {
                ct.ThrowIfCancellationRequested();
            }
            heights[i] = reader.ReadSingle();
        }

        return new MapData(width, height, heights);
    }

    private void ApplyMapOnMainThread(MapData data)
    {
        // Safe to mutate TerrainData, Meshes, Transforms, and GameObjects here
        Debug.Log($"Loaded map {data.Width}x{data.Height} ({data.Heights.Length} cells) with zero frame hitch.");
    }

    private void SetLoadingUi(bool visible)
    {
        if (_loadingIndicator != null)
        {
            _loadingIndicator.SetActive(visible);
        }
    }

    private void CancelActiveLoad()
    {
        if (_activeLoadCts != null)
        {
            _activeLoadCts.Cancel();
            _activeLoadCts.Dispose();
            _activeLoadCts = null;
        }
    }

    private void OnDestroy()
    {
        CancelActiveLoad();
    }
}
```

### Unity 6 `Awaitable` Rules to Remember
1. **Single-await only**: `Awaitable` objects are pooled internally; never save one to a field or `await` it twice.
2. **Thread boundary discipline**: Capture `Application.persistentDataPath` and `Transform` values on the main thread before `BackgroundThreadAsync()`, and always `await Awaitable.MainThreadAsync()` before touching scene objects or UI in `try`/`catch`/`finally`.
3. **Zero Editor leaks**: Linking `destroyCancellationToken` ensures stopping Play Mode immediately terminates background decompression loops.""",
    ),
    CodingExample(
        id="unity6-004",
        domain="C# Unity 6000",
        task_type="optimization",
        difficulty="master",
        subtopics=["Unity-6000", "ObjectPool", "MaterialPropertyBlock", "Shader.PropertyToID", "linearVelocity", "zero-GC"],
        user_prompt=(
            "Our Unity 6000 twin-stick shooter stutters every time 300 projectiles fire because "
            "`Instantiate`/`Destroy` causes GC spikes, `renderer.material.color = ...` leaks "
            "materials, and pooled projectiles keep leftover spin/trails or crash when two "
            "colliders trigger `Release()` on the same frame. Build a bulletproof, zero-GC "
            "projectile pooling system using `UnityEngine.Pool.ObjectPool<T>`."
        ),
        thinking=r"""1. Exhaustive Audit of Every Unity 6000 Pooling, Physics & Material Pitfall:

- **Pitfall 1: Double-Release Crash / Pool Corruption (`OnTriggerEnter` Firing Twice on Same Frame)!**
  Suppose a fast projectile hits TWO overlapping enemy colliders in the exact same `FixedUpdate` tick!
  Both `OnTriggerEnter` calls invoke `_pool.Release(this)` -> with `collectionCheck: true`, Unity throws `InvalidOperationException: Trying to release an object that has already been released to the pool`; with `collectionCheck: false`, the projectile enters the free stack **TWICE** and gets handed to TWO active shooters simultaneously!!
  Fix: Store a **`private bool _isReleased;`** guard flag on `PooledProjectile`! Set `_isReleased = false` in `OnGetFromPool`, and inside `ReturnToPool()` check `if (_isReleased) return; _isReleased = true; _pool.Release(this);`! 100% immune to double-release even across simultaneous collisions AND lifetime expiration on the same frame!

- **Pitfall 2: Stale Physics Velocity, Angular Spin & TrailRenderer Artifacts!**
  When returning a projectile to the pool and reusing it 100 meters away:
  1. Leftover `Rigidbody.linearVelocity` & `Rigidbody.angularVelocity` carry over -> MUST reset `_rb.linearVelocity = Vector3.zero; _rb.angularVelocity = Vector3.zero;`!
  2. `TrailRenderer` draws a giant streak straight across the entire map from the old death position to the new spawn point! -> MUST call `_trail.Clear()` AFTER repositioning AND disabling/re-enabling cleanly!
  3. `ParticleSystem` leaves lingering particles -> call `_particles.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear)`.

- **Pitfall 3: `renderer.material.color = ...` Material Memory Leak & SRP Batcher Breakage!**
  Accessing `renderer.material` silently **instantiates a brand-new `Material` clone in native memory** that is NEVER automatically destroyed unless you manually call `Destroy(mat)`—leaking thousands of materials!
  Fix: Use a reusable **`MaterialPropertyBlock`** + cached **`static readonly int BaseColorId = Shader.PropertyToID("_BaseColor");`** (URP Lit/Unlit uses `_BaseColor`, not legacy `_Color`!) with `_renderer.SetPropertyBlock(_propBlock)`! Zero material instantiation, zero native leaks, zero string-to-ID hashing per shot!

- **Pitfall 4: `Instantiate` / `Destroy` Spikes During Combat!**
  Pre-warm the `ObjectPool<PooledProjectile>` in `Awake()`/`Start()` up to `defaultCapacity` so initial combat waves allocate zero GameObjects, and properly call `_pool.Dispose()` in `OnDestroy()`!

- **Pitfall 5: `transform.SetPositionAndRotation(pos, rot)` Before Activating!**
  Move `transform.SetPositionAndRotation(position, rotation)` (single native call, faster than setting `.position` and `.rotation` separately!) AND sync `_rb.position`/`_rb.rotation` BEFORE enabling physics/trail so there is zero 1-frame teleport streak!

- **Pitfall 6: Pool Overflow (`maxSize`) Destruction Safety!**
  When `ObjectPool` exceeds `maxSize`, `actionOnDestroy` runs (`Destroy(proj.gameObject)`). Guard against `proj == null` in case scene unload already destroyed the pooled object!

2. Mental Dry-Run:
- `Spawner.Awake()`: creates `ObjectPool<PooledProjectile>`, pre-warms 64 instances (get into temp array, release back cleanly -> zero allocations during gameplay!).
- `Spawner.Fire(pos, dir, speed, color)`:
  - `var proj = _pool.Get();` -> sets `_isReleased = false`, resets velocity, positions transform, clears trail, sets `MaterialPropertyBlock` `_BaseColor` via `BaseColorId`, activates GameObject, launches `_rb.linearVelocity = dir.normalized * speed`.
- Frame N: Projectile hits two colliders simultaneously -> Call #1 sets `_isReleased = true`, calls `_pool.Release(this)` (resets `linearVelocity`/`angularVelocity`, clears trail, deactivates); Call #2 sees `_isReleased == true` -> returns immediately with ZERO crash!
- Scene unloads -> `Spawner.OnDestroy()` calls `_pool.Dispose()`, safely checking `if (proj != null) Destroy(proj.gameObject)`!""",
        answer=r"""A zero-GC Unity 6000 projectile pool needs four safeguards: (1) an `_isReleased` guard on each projectile to stop double-release crashes when two colliders fire on the same tick, (2) full reset of Unity 6's `linearVelocity`, `angularVelocity`, and `TrailRenderer.Clear()`, (3) `MaterialPropertyBlock` + cached `Shader.PropertyToID("_BaseColor")` to eliminate `renderer.material` native leaks, and (4) pre-warming in `Awake()`.

### `PooledProjectile.cs`
```csharp
using UnityEngine;
using UnityEngine.Pool;

[RequireComponent(typeof(Rigidbody))]
public sealed class PooledProjectile : MonoBehaviour
{
    // URP Lit / Unlit shader color property ID cached once (zero per-shot string hashing)
    private static readonly int BaseColorId = Shader.PropertyToID("_BaseColor");

    [SerializeField] private Renderer _renderer;
    [SerializeField] private TrailRenderer _trail;

    private Rigidbody _rb;
    private MaterialPropertyBlock _propBlock;
    private IObjectPool<PooledProjectile> _pool;

    private float _remainingLifetime;
    private bool _isReleased;

    private void Awake()
    {
        _rb = GetComponent<Rigidbody>();
        _propBlock = new MaterialPropertyBlock();
    }

    public void BindPool(IObjectPool<PooledProjectile> pool)
    {
        _pool = pool;
        _isReleased = true;
    }

    public void Launch(Vector3 position, Vector3 direction, float speed, float lifetime, Color color)
    {
        _isReleased = false;
        _remainingLifetime = lifetime;

        Quaternion rot = direction.sqrMagnitude > 0.0001f
            ? Quaternion.LookRotation(direction.normalized)
            : Quaternion.identity;

        // Single native call for position + rotation before enabling trail/physics
        transform.SetPositionAndRotation(position, rot);
        _rb.position = position;
        _rb.rotation = rot;

        // Unity 6000 API: reset & apply linearVelocity + angularVelocity cleanly
        _rb.angularVelocity = Vector3.zero;
        _rb.linearVelocity = rot * Vector3.forward * speed;

        if (_trail != null)
        {
            _trail.Clear();
        }

        // MaterialPropertyBlock avoids cloning/leaking Materials from renderer.material
        if (_renderer != null)
        {
            _renderer.GetPropertyBlock(_propBlock);
            _propBlock.SetColor(BaseColorId, color);
            _renderer.SetPropertyBlock(_propBlock);
        }
    }

    private void Update()
    {
        if (_isReleased) return;

        _remainingLifetime -= Time.deltaTime;
        if (_remainingLifetime <= 0f)
        {
            ReturnToPool();
        }
    }

    private void OnTriggerEnter(Collider other)
    {
        if (_isReleased) return;

        // Apply impact damage here...
        ReturnToPool();
    }

    public void ReturnToPool()
    {
        // Guard prevents double-release if two triggers and/or lifetime expiry fire on the same frame
        if (_isReleased) return;
        _isReleased = true;

        _rb.linearVelocity = Vector3.zero;
        _rb.angularVelocity = Vector3.zero;
        if (_trail != null)
        {
            _trail.Clear();
        }

        if (_pool != null)
        {
            _pool.Release(this);
        }
        else
        {
            Destroy(gameObject);
        }
    }
}
```

### `ProjectilePoolManager.cs`
```csharp
using UnityEngine;
using UnityEngine.Pool;

public sealed class ProjectilePoolManager : MonoBehaviour
{
    [SerializeField] private PooledProjectile _prefab;
    [SerializeField] private int _prewarmCount = 128;
    [SerializeField] private int _maxPoolSize = 512;

    private ObjectPool<PooledProjectile> _pool;

    private void Awake()
    {
        _pool = new ObjectPool<PooledProjectile>(
            createFunc: CreateProjectile,
            actionOnGet: OnGetProjectile,
            actionOnRelease: OnReleaseProjectile,
            actionOnDestroy: OnDestroyProjectile,
            collectionCheck: true, // Catches logic errors immediately in dev builds
            defaultCapacity: _prewarmCount,
            maxSize: _maxPoolSize
        );

        Prewarm(_prewarmCount);
    }

    public PooledProjectile Spawn(Vector3 position, Vector3 direction, float speed, float lifetime, Color color)
    {
        PooledProjectile proj = _pool.Get();
        proj.Launch(position, direction, speed, lifetime, color);
        return proj;
    }

    private PooledProjectile CreateProjectile()
    {
        PooledProjectile instance = Instantiate(_prefab, transform);
        instance.BindPool(_pool);
        instance.gameObject.SetActive(false);
        return instance;
    }

    private static void OnGetProjectile(PooledProjectile proj)
    {
        proj.gameObject.SetActive(true);
    }

    private static void OnReleaseProjectile(PooledProjectile proj)
    {
        if (proj != null)
        {
            proj.gameObject.SetActive(false);
        }
    }

    private static void OnDestroyProjectile(PooledProjectile proj)
    {
        if (proj != null)
        {
            Destroy(proj.gameObject);
        }
    }

    private void Prewarm(int count)
    {
        var temp = new PooledProjectile[count];
        for (int i = 0; i < count; i++)
        {
            temp[i] = _pool.Get();
        }
        for (int i = 0; i < count; i++)
        {
            temp[i].ReturnToPool();
        }
    }

    private void OnDestroy()
    {
        _pool?.Dispose();
        _pool = null;
    }
}
```

### Pitfalls Eliminated
- **Zero double-release crashes**: `_isReleased` makes `ReturnToPool()` strictly idempotent across overlapping triggers and timers.
- **Zero trail streaks across the map**: Repositioning via `SetPositionAndRotation` + `_trail.Clear()` removes stale trail vertices.
- **Zero native material leaks**: `MaterialPropertyBlock` + cached `Shader.PropertyToID("_BaseColor")` never clones `renderer.material`.""",
    ),
    CodingExample(
        id="unity6-005",
        domain="C# Unity 6000",
        task_type="architecture",
        difficulty="master",
        subtopics=["Unity-6000", "URP-17", "RenderGraph", "RecordRenderGraph", "ScriptableRenderPass", "Blit"],
        user_prompt=(
            "Our custom URP full-screen post-processing `ScriptableRendererFeature` broke after "
            "upgrading to Unity 6000 because URP 17 now uses **RenderGraph** by default and our "
            "legacy `Execute()` pass no longer runs. Write a clean, modern Unity 6000 URP "
            "RenderGraph `ScriptableRendererFeature` + `ScriptableRenderPass` that applies a "
            "custom full-screen shader effect without read/write backbuffer hazards or texture leaks."
        ),
        thinking=r"""1. Verify Exact Unity 6000 (URP 17) RenderGraph API Details!
This is one of the BIGGEST breaking changes in Unity 6000 (`6000.0.x`), and models trained on Unity 2022 constantly hallucinate obsolete URP 14 APIs (`Execute()`, `RTHandle` manual allocation in `OnCameraSetup`, `CommandBufferPool.Get`, `Blitter.BlitCameraTexture` inside `Execute`)!

Let's verify every exact Unity 6000 URP 17 RenderGraph class, namespace, and pitfall:
- **Namespaces**:
  - `UnityEngine`
  - `UnityEngine.Rendering`
  - `UnityEngine.Rendering.Universal`
  - `UnityEngine.Rendering.RenderGraphModule`
  - `UnityEngine.Rendering.RenderGraphModule.Util` (contains `RenderGraphUtils.BlitMaterialParameters` and `renderGraph.AddBlitPass(...)`!)
- **Key Unity 6000 RenderGraph Architecture**:
  1. Override **`public override void RecordRenderGraph(RenderGraph renderGraph, ContextContainer frameData)`** on `ScriptableRenderPass`! (Do NOT use `Execute()` when RenderGraph is active!)
  2. Pull camera & resource handles from `frameData`:
     - `UniversalResourceData resourceData = frameData.Get<UniversalResourceData>();`
     - `UniversalCameraData cameraData = frameData.Get<UniversalCameraData>();`
  3. **CRITICAL HAZARD #1 — Backbuffer Read/Write Crash!**
     Check `if (resourceData.isActiveTargetBackBuffer) return;`! You CANNOT sample directly from the backbuffer texture in a post-processing blit—attempting to read `activeColorTexture` when it IS the backbuffer throws RenderGraph validation errors or renders black!
  4. **CRITICAL HAZARD #2 — Reading and Writing the Exact Same Texture Simultaneously!**
     You CANNOT blit `source -> source` in a single pass!
     Fix:
     - Grab `TextureHandle source = resourceData.activeColorTexture;`
     - Query its descriptor: `TextureDesc desc = renderGraph.GetTextureDesc(source);` (or `var desc = source.GetDescriptor(renderGraph);`), set `desc.name = "_CustomPostEffectTemp"; desc.clearBuffer = false; desc.depthBufferBits = 0;` (no wasted depth buffer on a color blit!).
     - Allocate transient RenderGraph-managed texture: `TextureHandle destination = renderGraph.CreateTexture(desc);` (RenderGraph automatically pools & recycles this transient texture across frames—ZERO manual `RTHandle` allocation or memory leak!).
     - **Option A (Zero-Extra-Copy Swap — BEST Performance in Unity 6 URP!)**:
       Blit `source -> destination` with our custom material via `renderGraph.AddBlitPass(para, passName: "CustomPostEffectPass");`, AND THEN swap **`resourceData.cameraColor = destination;`**!
       WAIT A SECOND! Check that! Setting `resourceData.cameraColor = destination;` tells URP RenderGraph that subsequent passes (and the final backbuffer blit) should read from `destination`, saving an ENTIRE second full-screen copy blit back into `source`!
       Let's verify: Is `resourceData.cameraColor = destination;` the official Unity 6000 URP RenderGraph zero-copy pattern? YES! (From Unity 6 URP RenderGraph docs: swapping `resourceData.cameraColor = destination` eliminates the ping-pong copy-back pass cleanly!)
  5. **CRITICAL HAZARD #3 — Shader / Material Null & SceneView Camera Checks!**
     - In `ScriptableRendererFeature.AddRenderPasses`: check `if (_material == null) return;`, check `renderingData.cameraData.cameraType == CameraType.Game` (or allow SceneView optionally via toggle so you don't break reflection probes or preview cameras!).
     - Set `requiresIntermediateTexture = true;` on the `ScriptableRenderPass` (CRITICAL Unity 6 URP property!! Setting `requiresIntermediateTexture = true;` guarantees URP allocates an intermediate color texture so `resourceData.isActiveTargetBackBuffer` is `false` even when MSAA/Post-Processing is off!).
     - Dispose any runtime-created `Material` cleanly in `ScriptableRendererFeature.Dispose(bool disposing)` using `CoreUtils.Destroy(_runtimeMaterial)` (never leak materials across Editor domain reloads!).
  6. **CRITICAL HAZARD #4 — `RenderGraphUtils.BlitMaterialParameters` Shader Compatibility!**
     Note that Unity 6 URP `AddBlitPass` binds the source texture to **`_BlitTexture`** (NOT legacy `_MainTex`!) and draws a full-screen triangle via `Blit.hlsl` (`Vert`), so the companion shader must sample `_BlitTexture`! Mentioning `_BlitTexture` saves developers hours of debugging a black screen!

2. Mental Trace:
- `CustomPostProcessFeature.Create()` creates `_pass` with `renderPassEvent = RenderPassEvent.BeforeRenderingPostProcessing` and `requiresIntermediateTexture = true`.
- `AddRenderPasses()`: validates `_material != null`, skips Preview/Reflection cameras, updates shader property via `Shader.PropertyToID`, enqueues `_pass`.
- `RecordRenderGraph()`: gets `UniversalResourceData`, guards `isActiveTargetBackBuffer` and `!source.IsValid()`, creates transient `destination` texture matching `source` desc (zero depth, `clearBuffer = false`), executes `renderGraph.AddBlitPass(blitParams, passName)`, swaps `resourceData.cameraColor = destination` (single full-screen pass!).""",
        answer=r"""In **Unity 6000 (URP 17)**, `Execute()` is bypassed whenever RenderGraph is enabled (the default). You must implement **`RecordRenderGraph(RenderGraph, ContextContainer)`**, set **`requiresIntermediateTexture = true`** (so URP does not leave `activeColorTexture` bound directly to the unreadable backbuffer), allocate a transient destination texture via `renderGraph.CreateTexture`, and swap `resourceData.cameraColor = destination` to avoid an unnecessary second copy-back blit.

### Unity 6000 URP RenderGraph Feature & Pass
```csharp
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.RenderGraphModule;
using UnityEngine.Rendering.RenderGraphModule.Util;
using UnityEngine.Rendering.Universal;

public sealed class CustomFullscreenFeature : ScriptableRendererFeature
{
    [System.Serializable]
    public sealed class Settings
    {
        public RenderPassEvent InjectionPoint = RenderPassEvent.BeforeRenderingPostProcessing;
        public Material EffectMaterial;
        [Range(0f, 1f)] public float Intensity = 0.5f;
        public bool ApplyInSceneView = false;
    }

    [SerializeField] private Settings _settings = new();

    private CustomFullscreenPass _pass;

    public override void Create()
    {
        _pass = new CustomFullscreenPass("CustomFullscreenEffect")
        {
            renderPassEvent = _settings.InjectionPoint,
            // CRITICAL in Unity 6 URP: ensures an intermediate color texture exists
            // so activeColorTexture is never the non-readable backbuffer.
            requiresIntermediateTexture = true,
        };
    }

    public override void AddRenderPasses(ScriptableRenderer renderer, ref RenderingData renderingData)
    {
        if (_settings.EffectMaterial == null)
        {
            return;
        }

        CameraType camType = renderingData.cameraData.cameraType;
        if (camType == CameraType.Preview || camType == CameraType.Reflection)
        {
            return;
        }
        if (camType == CameraType.SceneView && !_settings.ApplyInSceneView)
        {
            return;
        }

        _pass.renderPassEvent = _settings.InjectionPoint;
        _pass.Setup(_settings.EffectMaterial, _settings.Intensity);
        renderer.EnqueuePass(_pass);
    }

    protected override void Dispose(bool disposing)
    {
        _pass = null;
    }

    private sealed class CustomFullscreenPass : ScriptableRenderPass
    {
        private static readonly int IntensityId = Shader.PropertyToID("_Intensity");

        private readonly string _passName;
        private Material _material;
        private float _intensity;

        public CustomFullscreenPass(string passName)
        {
            _passName = passName;
        }

        public void Setup(Material material, float intensity)
        {
            _material = material;
            _intensity = intensity;
        }

        // Unity 6000 URP 17 entry point (replaces legacy Execute())
        public override void RecordRenderGraph(RenderGraph renderGraph, ContextContainer frameData)
        {
            if (_material == null)
            {
                return;
            }

            UniversalResourceData resourceData = frameData.Get<UniversalResourceData>();

            // Guard against attempting to sample the backbuffer directly
            if (resourceData.isActiveTargetBackBuffer)
            {
                return;
            }

            TextureHandle source = resourceData.activeColorTexture;
            if (!source.IsValid())
            {
                return;
            }

            // Allocate a transient RenderGraph-managed texture (zero manual RTHandle leaks)
            TextureDesc desc = renderGraph.GetTextureDesc(source);
            desc.name = "_CustomFullscreenTempColor";
            desc.clearBuffer = false;
            desc.depthBufferBits = DepthBits.None;

            TextureHandle destination = renderGraph.CreateTexture(desc);

            _material.SetFloat(IntensityId, _intensity);

            // Single full-screen blit pass (source -> destination)
            var blitParams = new RenderGraphUtils.BlitMaterialParameters(
                source,
                destination,
                _material,
                shaderPass: 0);

            renderGraph.AddBlitPass(blitParams, passName: _passName);

            // Zero-copy swap: subsequent URP passes now read from `destination` directly,
            // avoiding an extra full-screen copy back into `source`.
            resourceData.cameraColor = destination;
        }
    }
}
```

### Critical Shader Note for Unity 6 URP Blit
`AddBlitPass` binds the incoming screen texture to **`_BlitTexture`** (not legacy `_MainTex`) and renders a procedural full-screen triangle via `Packages/com.unity.render-pipelines.core/Runtime/Utilities/Blit.hlsl` (`Vert`). Make sure your shader samples `SAMPLE_TEXTURE2D_X(_BlitTexture, sampler_LinearClamp, input.texcoord)` so it renders cleanly in both standard and single-pass instanced XR.""",
    ),
    CodingExample(
        id="unity6-006",
        domain="C# Unity 6000",
        task_type="optimization",
        difficulty="master",
        subtopics=["Unity-6000", "Jobs-System", "Burst", "NativeArray", "IJobParallelForTransform", "memory-leaks"],
        user_prompt=(
            "We need to simulate and move 10,000 autonomous drones/boids at 120 FPS in Unity 6000 "
            "using the C# Job System, Burst Compiler, `Unity.Mathematics`, and `TransformAccessArray`. "
            "Avoid native memory leak console warnings (`A Native Collection has not been disposed`), "
            "race conditions between `Update()` and `LateUpdate()`, and Burst compilation errors."
        ),
        thinking=r"""1. Deconstruct All Unity 6000 Jobs + Burst + NativeArray Hazards:

- **Hazard 1: `A Native Collection has not been disposed, resulting in a memory leak`!**
  `NativeArray<T>` and `TransformAccessArray` allocate **unmanaged native memory** outside C# GC!
  AND you **CANNOT call `.Dispose()` while a scheduled Job is still using that `NativeArray`** (throws `InvalidOperationException: The NativeArray has been deallocated` / job safety system error)!
  Fix:
  1. Track `_jobHandle` + `_hasScheduledJob`.
  2. In `OnDestroy()` (or `OnDisable()` if disabling pauses jobs), ALWAYS call `_jobHandle.Complete();` FIRST, then dispose EVERY `NativeArray` and `TransformAccessArray` checking `.IsCreated`!
- **Hazard 2: Scheduling a Job and Immediately Calling `.Complete()` on the Same Line!**
  Calling `job.Schedule(...).Complete();` inside `Update()` stalls the main thread immediately—defeating multi-frame/intra-frame parallelism!
  **Master-Class Schedule/Complete Split**:
  - Schedule the Burst job early in `Update()` (store `_jobHandle`, set `_hasPendingJob = true`), letting worker threads execute across all CPU cores while Unity runs animations/UI/other scripts during the rest of `Update()`.
  - Call `_jobHandle.Complete()` in **`LateUpdate()`** (before rendering reads transforms!), and also call `Complete()` at the top of `Update()` if needed (in case `LateUpdate` was skipped or before mutating input arrays!).
- **Hazard 3: Burst Compilation Violations Inside Jobs!**
  Burst ONLY compiles **unmanaged blittable structs** (`Unity.Mathematics.float3`, `quaternion`, `math`, `NativeArray<T>`, `NativeSlice<T>`)!
  NEVER put managed references (`GameObject`, `Transform`, `string`, `List<T>`, `Vector3[]` managed arrays, `Debug.Log`) inside a `[BurstCompile]` job struct!
- **Hazard 4: Parallel Write Data Races (`[ReadOnly]` vs `[WriteOnly]`)!**
  - Mark read-only buffers with `[ReadOnly]` so Unity's Job Safety System allows parallel reads across workers without false aliasing errors.
  - Using `IJobParallelForTransform` writes directly to Unity's C++ `TransformAccess` array in parallel across worker threads—ZERO main-thread `transform.position = ...` loop overhead!
- **Hazard 5: Double-Buffering Positions for Neighbor / Target Reads!**
  In an orbital/steering simulation, if drones read their own/target state: pass `TargetPosition` as a `float3` value (captured on main thread before scheduling) and keep per-drone `Velocities` in a `NativeArray<float3>` (index `i` read/written strictly by thread processing index `i` -> zero race conditions!).
- **Hazard 6: Guarding `dt == 0` / Zero-Length Velocity Normalization (`NaN` Explosion in `math.normalize`)!**
  In `Unity.Mathematics`, **`math.normalize(float3.zero)` returns `(NaN, NaN, NaN)`** (unlike `Vector3.normalized` which returns `Vector3.zero`!)!
  Passing `NaN` into `transform.position` or `quaternion.LookRotation` permanently corrupts the Unity Transform!
  Fix: Always use `math.normalizesafe(vec, defaultVal)` (built into `Unity.Mathematics.math`!) or check `math.lengthsq(vec) > 1e-6f`! HUGE Unity Burst catch!

2. Mental Dry-Run:
- `Start()`: spawns/registers `N` drone transforms into `TransformAccessArray`, allocates `NativeArray<float3> _velocities` & `NativeArray<float> _phases` with `Allocator.Persistent`.
- `Update()`: captures `targetPos`, `dt = math.min(Time.deltaTime, 0.05f)`, schedules `DroneSteeringJob` (`[BurstCompile]`, `IJobParallelForTransform`) -> returns immediately to main thread!
- `LateUpdate()`: calls `_jobHandle.Complete()` so all 10,000 transforms are finalized cleanly before rendering!
- `OnDestroy()`: calls `_jobHandle.Complete()` FIRST -> checks `.IsCreated` -> disposes `_velocities`, `_phases`, `_transforms` -> ZERO native leaks, ZERO safety errors!""",
        answer=r"""To simulate 10,000 autonomous transforms smoothly in Unity 6000 with **Jobs + Burst**, schedule the `IJobParallelForTransform` job in `Update()` and complete it in `LateUpdate()` (overlapping worker execution with main-thread scripts), always guard `Unity.Mathematics` normalization with `math.normalizesafe` (since `math.normalize(float3.zero)` produces `NaN`), and ALWAYS call `_jobHandle.Complete()` before disposing native containers in `OnDestroy()`.

```csharp
using Unity.Burst;
using Unity.Collections;
using Unity.Jobs;
using Unity.Mathematics;
using UnityEngine;
using UnityEngine.Jobs;

public sealed class Unity6BurstDroneSwarm : MonoBehaviour
{
    [SerializeField] private Transform _dronePrefab;
    [SerializeField] private Transform _swarmTarget;
    [SerializeField] private int _droneCount = 10_000;
    [SerializeField] private float _maxSpeed = 12f;
    [SerializeField] private float _turnStrength = 6f;
    [SerializeField] private float _orbitRadius = 15f;

    private TransformAccessArray _transformAccess;
    private NativeArray<float3> _velocities;
    private NativeArray<float> _phaseOffsets;

    private JobHandle _activeHandle;
    private bool _hasActiveJob;

    private void Start()
    {
        if (_dronePrefab == null || _droneCount <= 0)
        {
            enabled = false;
            return;
        }

        _transformAccess = new TransformAccessArray(_droneCount);
        _velocities = new NativeArray<float3>(_droneCount, Allocator.Persistent);
        _phaseOffsets = new NativeArray<float>(_droneCount, Allocator.Persistent);

        // Deterministic Unity.Mathematics RNG (no System.Random or managed allocations)
        var rng = new Unity.Mathematics.Random(0x6E624EB7u);
        Vector3 origin = _swarmTarget != null ? _swarmTarget.position : transform.position;

        for (int i = 0; i < _droneCount; i++)
        {
            float3 offset = rng.NextFloat3Direction() * rng.NextFloat(2f, _orbitRadius);
            Transform instance = Instantiate(_dronePrefab, origin + (Vector3)offset, Quaternion.identity, transform);
            _transformAccess.Add(instance);
            _velocities[i] = rng.NextFloat3Direction() * (_maxSpeed * 0.5f);
            _phaseOffsets[i] = rng.NextFloat(0f, math.PI * 2f);
        }
    }

    private void Update()
    {
        if (!_transformAccess.isCreated) return;

        // Safety: complete prior job if LateUpdate was skipped (e.g., script disabled/re-enabled)
        CompletePendingJob();

        float dt = math.min(Time.deltaTime, 0.05f);
        if (dt <= 0f) return;

        float3 targetPos = _swarmTarget != null ? (float3)_swarmTarget.position : (float3)transform.position;

        var job = new DroneSteeringJob
        {
            Velocities = _velocities,
            PhaseOffsets = _phaseOffsets,
            TargetPosition = targetPos,
            DeltaTime = dt,
            ElapsedTime = Time.time,
            MaxSpeed = _maxSpeed,
            TurnStrength = _turnStrength,
            OrbitRadius = _orbitRadius,
        };

        // Schedule without immediately calling Complete(): worker threads run concurrently with other Update() scripts
        _activeHandle = job.Schedule(_transformAccess);
        _hasActiveJob = true;
    }

    private void LateUpdate()
    {
        // Finalize all parallel transform writes before rendering begins
        CompletePendingJob();
    }

    private void CompletePendingJob()
    {
        if (_hasActiveJob)
        {
            _activeHandle.Complete();
            _hasActiveJob = false;
        }
    }

    private void OnDestroy()
    {
        // CRITICAL: Always Complete() active jobs BEFORE disposing any NativeArray / TransformAccessArray
        CompletePendingJob();

        if (_velocities.IsCreated) _velocities.Dispose();
        if (_phaseOffsets.IsCreated) _phaseOffsets.Dispose();
        if (_transformAccess.isCreated) _transformAccess.Dispose();
    }

    [BurstCompile(FloatPrecision.Standard, FloatMode.Fast)]
    private struct DroneSteeringJob : IJobParallelForTransform
    {
        public NativeArray<float3> Velocities;
        [ReadOnly] public NativeArray<float> PhaseOffsets;

        public float3 TargetPosition;
        public float DeltaTime;
        public float ElapsedTime;
        public float MaxSpeed;
        public float TurnStrength;
        public float OrbitRadius;

        public void Execute(int index, TransformAccess transform)
        {
            float3 pos = transform.position;
            float3 vel = Velocities[index];
            float phase = PhaseOffsets[index];

            // Personal dynamic orbit point around the swarm target
            float angle = ElapsedTime * 0.75f + phase;
            float3 desiredPoint = TargetPosition + new float3(
                math.cos(angle) * OrbitRadius,
                math.sin(angle * 1.3f) * (OrbitRadius * 0.35f),
                math.sin(angle) * OrbitRadius
            );

            // Use math.normalizesafe (math.normalize(float3.zero) returns NaN!)
            float3 desiredDir = math.normalizesafe(desiredPoint - pos, new float3(0f, 0f, 1f));
            float3 desiredVel = desiredDir * MaxSpeed;

            vel = math.lerp(vel, desiredVel, math.saturate(TurnStrength * DeltaTime));
            pos += vel * DeltaTime;

            Velocities[index] = vel;
            transform.position = pos;

            if (math.lengthsq(vel) > 1e-4f)
            {
                float3 forward = math.normalizesafe(vel, new float3(0f, 0f, 1f));
                transform.rotation = quaternion.LookRotationSafe(forward, math.up());
            }
        }
    }
}
```

### Critical Burst & Safety Pitfalls Avoided
- **Zero `NaN` transform corruption**: Uses `math.normalizesafe` and `quaternion.LookRotationSafe` instead of `math.normalize` / `quaternion.LookRotation`.
- **Zero native memory leaks**: `OnDestroy()` strictly calls `_activeHandle.Complete()` before disposing `_velocities`, `_phaseOffsets`, and `_transformAccess`.
- **No managed types inside Burst**: All job fields are unmanaged value types or `NativeArray<T>`.""",
    ),
    CodingExample(
        id="unity6-007",
        domain="C# Unity 6000",
        task_type="bug_hunt",
        difficulty="master",
        subtopics=["Unity-6000", "GC-allocations", "TMP_Text", "Animator.StringToHash", "null-conditional-trap", "profiling"],
        user_prompt=(
            "The Unity 6000 Profiler shows 4.8 KB of GC.Alloc every single frame and intermittent "
            "`MissingReferenceException` bugs in our HUD/combat tracker even though we used `?.` "
            "null checks! Find EVERY hidden GC allocation and Unity null-check bug in this script "
            "and rewrite it to **0 B GC.Alloc per frame**:\n\n"
            "```csharp\n"
            "using System.Linq;\n"
            "using TMPro;\n"
            "using UnityEngine;\n"
            "\n"
            "public class CombatHud : MonoBehaviour {\n"
            "    public Transform target;\n"
            "    public Animator hudAnimator;\n"
            "    public TMP_Text hpText;\n"
            "    public Enemy[] enemies;\n"
            "    void Update() {\n"
            "        var pos = target?.position ?? Vector3.zero;\n"
            "        int alive = enemies.Count(e => e != null && e.hp > 0);\n"
            "        hpText.text = \"Alive: \" + alive + \" / \" + enemies.Length;\n"
            "        if (GetComponent<CanvasGroup>().alpha > 0.5f)\n"
            "            hudAnimator.SetInteger(\"AliveCount\", alive);\n"
            "    }\n"
            "}\n"
            "```"
        ),
        thinking=r"""1. Hunt Down EVERY Single Unity-Specific Bug & Per-Frame GC Allocation:

- **Bug 1 (DEADLY UNITY TRAP): `target?.position ?? Vector3.zero` Bypasses Unity's Destroyed-Object Check!**
  In Unity, `UnityEngine.Object` overloads `==` and `!=` so that a destroyed `GameObject`/`Transform` (whose native C++ counterpart was destroyed via `Destroy()`, while the C# wrapper shell hasn't been GC'd yet) returns `true` for `target == null`!
  **HOWEVER**, C#'s null-conditional operator **`?.`** and null-coalescing operator **`??`** (and `is null`!) perform a **raw CLR reference check**—they completely **BYPASS Unity's custom `==` operator**!!
  So when `target` is destroyed, `target?.position` sees a non-null C# wrapper, calls `.position` on the dead native object, and **CRASHES with `MissingReferenceException`**!!
  Fix: ALWAYS use `if (target != null)` (or Unity's bool operator `if (target)`) on any `UnityEngine.Object` subclass!

- **Bug 2 (GC Allocation #1): LINQ `enemies.Count(e => ...)` in `Update()`!**
  LINQ allocates an enumerator/delegate/closure overhead on hot paths (even when cached delegate, `Enumerable.Count` boxes or iterates via `IEnumerable<T>` interface dispatch every frame!).
  Fix: Plain zero-alloc `for (int i = 0; i < _enemies.Length; i++)` loop!

- **Bug 3 (GC Allocation #2): String Concatenation `"Alive: " + alive + " / " + enemies.Length` Every Frame!**
  Every single frame (120 times/sec!), `alive.ToString()`, `enemies.Length.ToString()`, and `string.Concat` allocate 3–4 brand-new `string` objects on the managed heap AND force TextMeshPro to re-parse and rebuild its mesh EVEN WHEN `alive` DID NOT CHANGE!
  Fix (Double Optimization!):
  1. **Dirty-check caching**: Track `private int _lastAliveCount = -1;` and `private int _lastTotalCount = -1;` — ONLY update TMP and Animator when the numbers actually change!
  2. **Zero-allocation `TMP_Text.SetText(...)`**: TextMeshPro's `hpText.SetText("Alive: {0} / {1}", alive, total)` writes directly into TMP's internal `char[]` buffer with **0 bytes of GC allocation**!

- **Bug 4 (Performance & GC #3): `GetComponent<CanvasGroup>()` Every Single Frame!**
  Even when `GetComponent` doesn't allocate in Release builds (in the Unity Editor it DOES allocate a fake-null string if missing!), calling `GetComponent` every frame wastes CPU.
  Fix: Cache `TryGetComponent(out _canvasGroup)` ONCE in `Awake()`!

- **Bug 5 (CPU & String Hashing #4): `hudAnimator.SetInteger("AliveCount", alive)` Every Frame!**
  Passing a string `"AliveCount"` hashes the string every single frame!
  Fix: Pre-hash ONCE via `private static readonly int AliveCountHash = Animator.StringToHash("AliveCount");` and only invoke when `alive != _lastAliveCount` (and guard `_hudAnimator != null`)!

- **Bug 6 (Defensive `enemies == null` Check)!**
  If `_enemies` is unassigned in Inspector, `_enemies.Length` throws `NullReferenceException`. Guard cleanly!

2. Verify Zero-Byte Allocation Per Frame:
- Frame 1 (numbers change): `for` loop (0B), `TMP_Text.SetText("Alive: {0} / {1}", alive, total)` (0B), `hudAnimator.SetInteger(AliveCountHash, alive)` (0B).
- Frame 2..N (no change): `for` loop (0B), dirty check skips TMP mesh rebuild AND skips Animator parameter call completely (0B + ~0.001ms CPU)!
- `target` destroyed mid-frame: `if (_target != null)` evaluates `false` via Unity's custom operator -> zero `MissingReferenceException`!""",
        answer=r"""The `MissingReferenceException` happens because C#'s `?.` and `??` operators **bypass Unity's overloaded `== null` check**: after `Destroy(target)` runs, the C# wrapper object still exists until GC, so `target?.position` executes on the destroyed native object and crashes. Meanwhile, LINQ, string concatenation, and uncached `GetComponent` / string `Animator` lookups allocate garbage every frame.

### Zero-GC (`0 B/frame`) Unity 6000 Rewrite
```csharp
using TMPro;
using UnityEngine;

public sealed class CombatHud : MonoBehaviour
{
    // Pre-hash Animator parameter once at type load (zero per-frame string hashing)
    private static readonly int AliveCountHash = Animator.StringToHash("AliveCount");

    [SerializeField] private Transform _target;
    [SerializeField] private Animator _hudAnimator;
    [SerializeField] private TMP_Text _hpText;
    [SerializeField] private Enemy[] _enemies;

    private CanvasGroup _canvasGroup;
    private bool _hasCanvasGroup;

    // Dirty-check cache avoids rebuilding TMP mesh & updating Animator when values haven't changed
    private int _lastAliveCount = -1;
    private int _lastTotalCount = -1;

    private void Awake()
    {
        // Cache component lookup once (TryGetComponent also avoids Editor GC alloc when missing)
        _hasCanvasGroup = TryGetComponent(out _canvasGroup);
    }

    private void Update()
    {
        // Fix 1: NEVER use `?.` or `??` on UnityEngine.Object subclasses!
        // Always use Unity's overloaded `!= null` operator to detect destroyed objects safely.
        Vector3 targetPos = _target != null ? _target.position : Vector3.zero;
        UpdateTargetIndicator(targetPos);

        if (_enemies == null)
        {
            return;
        }

        // Fix 2: Plain indexed loop replaces LINQ .Count(...) (0 B GC.Alloc)
        int total = _enemies.Length;
        int alive = 0;
        for (int i = 0; i < total; i++)
        {
            Enemy enemy = _enemies[i];
            if (enemy != null && enemy.hp > 0)
            {
                alive++;
            }
        }

        // Fix 3: Skip UI and Animator work completely unless state actually changed
        if (alive == _lastAliveCount && total == _lastTotalCount)
        {
            return;
        }
        _lastAliveCount = alive;
        _lastTotalCount = total;

        // Fix 4: TMP_Text.SetText writes into TMP's internal char buffer with 0 B string allocation
        if (_hpText != null)
        {
            _hpText.SetText("Alive: {0} / {1}", alive, total);
        }

        if (_hudAnimator != null && (!_hasCanvasGroup || _canvasGroup.alpha > 0.5f))
        {
            _hudAnimator.SetInteger(AliveCountHash, alive);
        }
    }

    private void UpdateTargetIndicator(Vector3 targetWorldPos)
    {
        // Position reticle/marker cleanly without allocations
    }
}
```

### Summary of Fixes
1. **`_target != null` instead of `_target?.position`**: Eliminates `MissingReferenceException` on destroyed Unity objects.
2. **`TMP_Text.SetText("Alive: {0} / {1}", alive, total)` + dirty checks**: Eliminates string concatenation garbage and redundant TMP mesh rebuilds.
3. **`for` loop + `TryGetComponent` in `Awake()` + `Animator.StringToHash`**: Drops per-frame `GC.Alloc` to **0 B**.""",
    ),
    CodingExample(
        id="unity6-008",
        domain="C# Unity 6000",
        task_type="architecture",
        difficulty="master",
        subtopics=["Unity-6000", "Domain-Reload-Disabled", "ScriptableObject", "events", "RuntimeInitializeOnLoadMethod"],
        eval_split=True,
        user_prompt=(
            "We enabled Unity 6000's **Enter Play Mode Options (Disable Domain Reload)** for "
            "instant Play Mode startup, and now our static event bus fires phantom callbacks from "
            "previous Play sessions, static counters retain stale values, and ScriptableObject "
            "runtime stats stay permanently modified in the Unity Editor after exiting Play Mode. "
            "Design a rock-solid Unity 6000 event & runtime-state architecture that works cleanly "
            "with Domain Reload disabled."
        ),
        thinking=r"""1. Diagnose ALL 3 Classic "Disable Domain Reload" Bugs in Unity 6000:

When **Enter Play Mode Settings -> Reload Domain** is OFF in Unity 6000, the C# AppDomain is NOT reset between Play sessions! That exposes 3 huge latent architectural bugs:

- **Bug 1: Static Fields & Static Events Survive Across Play Sessions!**
  - Any `public static event Action<int> OnScoreChanged;` still holds delegates from destroyed objects or previous sessions if anything missed unsubscribing, AND `public static int HighScore;` starts Play Session #2 with Play Session #1's leftover value!
  - **Unity 6000 Fix**: Reset ALL static fields/events explicitly inside a static method tagged with **`[RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]`**!
    - Why `SubsystemRegistration` specifically? It runs **BEFORE any `Awake()`, `OnEnable()`, or `Start()`** on EVERY Play Mode entry—even when Domain Reload is disabled!

- **Bug 2: `ScriptableObject` Runtime State Mutates Editor Assets Permanently!**
  - Suppose a `PlayerStatsSO` asset has `public int CurrentHealth = 100;`. During Play Mode, the player takes 70 damage -> `CurrentHealth` becomes `30`. When you exit Play Mode in the Editor, `ScriptableObject` assets are **NOT reverted**—the asset on disk/memory stays at `30` (dirtying Git and starting the next Play session at 30 HP!!).
  - **Master-Class Fix**:
    - Treat `ScriptableObject` assets as **read-only immutable configuration templates** (`[SerializeField] private int _maxHealth = 100; public int MaxHealth => _maxHealth;`) OR keep transient runtime state in `[NonSerialized]` fields reset in `OnEnable` / runtime instance clones / `ISerializationCallbackReceiver`—best of all: separate **Immutable Config SO** from **Runtime State / Event Channel**!
    - For a **ScriptableObject Event Channel (`IntEventChannelSO`)**:
      - Store listeners in a `[NonSerialized]` `List<Action<int>>` (or `event Action<int>`).
      - Clear listeners in `OnDisable()` (or via `[RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]` registry!) AND always enforce symmetrical `OnEnable` subscribe / `OnDisable` unsubscribe!
      - **Bonus Reentrancy & Mid-Raise Unsubscribe Safety**: Iterate the listener list **backwards** (`for (int i = _listeners.Count - 1; i >= 0; i--)`)! Why backwards? If listener `i` unsubscribes ITSELF during `Raise()`, removing index `i` only shifts indices `> i` (which were ALREADY invoked!), so ZERO listeners get skipped and ZERO snapshot array GC is allocated!!
      - Wait — catch one edge case with backwards iteration: what if listener `i` unsubscribes a *different* listener at index `j < i`? Still safe if we check `i < _listeners.Count`, or wrap each invoke in `try/catch (Exception ex) { Debug.LogException(ex); }` so one broken subscriber never blocks remaining listeners!

- **Bug 3: Symmetrical Lifecycle Discipline (`OnEnable` / `OnDisable`)!**
  Never subscribe in `Start()` and unsubscribe in `OnDestroy()` if an object can be pooled or disabled/re-enabled (pooled objects call `OnEnable`/`OnDisable` repeatedly, NEVER calling `Start()` twice!). Subscribing in `OnEnable` and unsubscribing in `OnDisable` works cleanly for both normal objects AND `ObjectPool<T>` instances!

2. Mental Trace:
- Play Session #1 starts:
  1. `[RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]` resets `GameSessionState` static counters & clears `GlobalEventBus` listeners BEFORE any scene object runs `Awake()`/`OnEnable()`.
  2. `ScoreHud.OnEnable()` subscribes to `ScoreChangedChannelSO` (and/or `GlobalEventBus`).
  3. Score updates -> `ScoreChangedChannelSO.Raise(100)` iterates backwards with zero GC, isolates subscriber exceptions.
  4. Play Session #1 stops -> `OnDisable()` unsubscribes cleanly -> `PlayerConfigSO` immutable fields were NEVER mutated (zero dirty `.asset` files in Git!).
- Play Session #2 starts instantly (Domain Reload disabled!) -> `SubsystemRegistration` runs again -> clean slate, zero phantom listeners, zero stale statics, zero mutated SO assets!""",
        answer=r"""When **Disable Domain Reload** is enabled in Unity 6000, static fields/events are **not** wiped between Play Mode runs, and mutating serialized fields on `ScriptableObject` assets persists inside the Editor.

The production solution has three pillars:
1. Reset every static field/event using `[RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]` (guaranteed to run before any `Awake`/`OnEnable` on every Play entry).
2. Keep `ScriptableObject` config assets strictly **immutable** at runtime—never mutate serialized fields during gameplay.
3. Use a zero-GC `ScriptableObject` Event Channel (with `[NonSerialized]` runtime listeners and reverse iteration) paired with symmetrical `OnEnable` / `OnDisable` subscriptions.

---

### 1. Domain-Reload-Safe Static Registry (`GameSessionState.cs`)
```csharp
using System;
using UnityEngine;

public static class GameSessionState
{
    public static int CurrentScore { get; private set; }
    public static event Action<int> OnScoreChanged;

    // Runs automatically on EVERY Play Mode start, even with Domain Reload disabled,
    // strictly BEFORE any scene object's Awake() or OnEnable().
    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
    private static void ResetStaticState()
    {
        CurrentScore = 0;
        OnScoreChanged = null;
    }

    public static void AddScore(int delta)
    {
        CurrentScore += delta;
        OnScoreChanged?.Invoke(CurrentScore);
    }
}
```

---

### 2. Zero-GC, Re-Entrancy-Safe `ScriptableObject` Event Channel
```csharp
using System;
using System.Collections.Generic;
using UnityEngine;

[CreateAssetMenu(menuName = "Events/Int Event Channel", fileName = "IntEventChannel")]
public sealed class IntEventChannelSO : ScriptableObject
{
    // [NonSerialized] ensures listener lists are never serialized to disk
    [NonSerialized] private readonly List<Action<int>> _listeners = new(16);

    public void Subscribe(Action<int> listener)
    {
        if (listener == null || _listeners.Contains(listener))
        {
            return;
        }
        _listeners.Add(listener);
    }

    public void Unsubscribe(Action<int> listener)
    {
        if (listener == null)
        {
            return;
        }
        _listeners.Remove(listener);
    }

    public void Raise(int value)
    {
        // Reverse iteration allows a listener to safely unsubscribe itself mid-dispatch with 0 B GC
        for (int i = _listeners.Count - 1; i >= 0; i--)
        {
            if (i >= _listeners.Count) continue; // Guards against cross-listener unsubscription
            try
            {
                _listeners[i].Invoke(value);
            }
            catch (Exception ex)
            {
                // Isolate subscriber faults so remaining listeners still receive the event
                Debug.LogException(ex, this);
            }
        }
    }

    private void OnDisable()
    {
        // Clear any leftover runtime listeners when unloading or stopping Play Mode
        _listeners.Clear();
    }
}
```

---

### 3. Immutable Config `ScriptableObject` + Runtime State Separation
```csharp
using UnityEngine;

// Asset stays 100% read-only at runtime -> never dirties .asset files in Git
[CreateAssetMenu(menuName = "Config/Player Stats Config", fileName = "PlayerStatsConfig")]
public sealed class PlayerStatsConfigSO : ScriptableObject
{
    [SerializeField] private int _maxHealth = 100;
    [SerializeField] private float _baseMoveSpeed = 6.5f;

    public int MaxHealth => _maxHealth;
    public float BaseMoveSpeed => _baseMoveSpeed;
}

public sealed class PlayerHealthBehaviour : MonoBehaviour
{
    [SerializeField] private PlayerStatsConfigSO _config;
    [SerializeField] private IntEventChannelSO _onDamageTakenChannel;

    // Mutable runtime state lives strictly on the scene/runtime instance, NEVER on the SO asset
    private int _currentHealth;

    private void Awake()
    {
        _currentHealth = _config != null ? _config.MaxHealth : 100;
    }

    // Symmetrical OnEnable / OnDisable works cleanly with both normal objects AND ObjectPool<T>
    private void OnEnable()
    {
        if (_onDamageTakenChannel != null)
        {
            _onDamageTakenChannel.Subscribe(HandleDamage);
        }
    }

    private void OnDisable()
    {
        if (_onDamageTakenChannel != null)
        {
            _onDamageTakenChannel.Unsubscribe(HandleDamage);
        }
    }

    private void HandleDamage(int amount)
    {
        if (amount <= 0) return;
        _currentHealth = Mathf.Max(0, _currentHealth - amount);
    }
}
```

### Verification Checklist
- **No phantom listeners**: `SubsystemRegistration` resets static events and `OnEnable`/`OnDisable` keeps instance subscriptions balanced.
- **No dirty `.asset` files**: Serialized fields on `PlayerStatsConfigSO` have read-only properties; all mutable gameplay state lives on the `MonoBehaviour` or a plain runtime C# class.""",
    ),
]
