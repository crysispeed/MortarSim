# MortarSim — Havan Simülasyon Sistemi

Two-player mortar fire-support simulation (Unreal Engine 5.7, C++, Gameplay Ability System, Enhanced Input).
One player operates the **Mortar**, the other the **Forward Observer** (spotter).

## Key bindings

| Where | Key | Action |
|---|---|---|
| On foot | W A S D / Mouse / Space | Move / look / jump |
| On foot | **F** | Take control of the nearby Mortar or Forward Observer (refused if someone is using it) |
| Mortar | **← / →** | Turn left / right (limited to ±45°) |
| Mortar | **Space** or **Fire button** | Fire |
| Mortar | UI | Initial speed (m/s) field, pitch slider 45–90° |
| Mortar | **F** | Leave the mortar |
| Observer | Mouse | Look through the binoculars |
| Observer | **Mouse wheel** or **Q / E** | Zoom out / in (FOV 5–40°) |
| Observer | **L** | Mark the point under the crosshair as the target |
| Observer | **C** | Clear the marked target (removes the beam and the on-screen marker for both players) |
| Observer | **F** | Leave the binoculars |

## Architecture

```
Source/MortarSim
├── Core/           GameMode, GameState (shared target), PlayerController (input contexts), HUD (widget per pawn)
├── Characters/     MortarSimCharacter (default first-person character + F interaction)
├── Interaction/    IInteractable (interface), InteractionComponent (overlap detection + server request)
├── Stations/       StationPawn (shared base) → MortarPawn, ForwardObserverPawn; TrajectoryPreviewComponent
├── Abilities/      MortarFireAbility (GA_MortarFire), MarkTargetAbility (GA_MarkTarget)
├── Projectiles/    MortarProjectile
├── Targeting/      TargetMarker (local visual of the shared target)
└── UI/             MortarUI, ForwardObserverUI, InteractionPromptUI, TargetIndicatorUI (+ WBP layouts in /Game/MortarSim/UI)
```

**Possession.** The character's `InteractionComponent` finds stations by overlap and sends one Reliable Server RPC on F.
The server checks distance and occupancy, parks the character at the station, attached so it turns with it (visible to the other player)
and calls `Possess`. F inside a station re-possesses the character.

**Each pawn brings its own controls and UI.** On possession the pawn asks the PlayerController to swap to its Input
Mapping Context, and the HUD swaps the widget using a pawn-class → widget table. The target indicator (an on-screen
marker over the marked target, waiting at the screen edge when it is out of view) is the one widget the HUD
keeps on every screen.

**Network model (both stations).**
- Aiming (mortar yaw/pitch/speed, observer view) is applied locally right away and streamed to the server with an
  **Unreliable** RPC (the final value of each change is sent **Reliable**). It is replicated to the other player with `COND_SkipOwner`, so they see the barrel or the observer camera turn.
- Actions (fire, mark) send the **final** values with a **Reliable** RPC. The server clamps them and activates a
  **server-only Gameplay Ability** by tag. The ability's cooldown is a Gameplay Effect.
- The marked target lives in the **GameState** (one replicated struct, data only). The Mortar UI, the Observer UI,
  the on-screen target marker and the `TargetMarker` beam all listen to its change delegate. The beam is placed in
  the level and is not replicated: every machine moves its own copy.
- The projectile is spawned by the server and replicated with movement. Clients take the replicated velocity, so they
  simulate the same parabola. The server announces the impact point with one Reliable multicast; every machine snaps
  the shell there and plays the impact cue (explosion + sound) locally, so every player sees the same impact.

**Effects and sound.** Ability events are Gameplay Cues (`/Game/MortarSim/Cues`): `GC_Mortar_Fire` (muzzle flashes,
shock wave, cannon shot), `GC_Mortar_Impact` (explosion, one of two explosion sounds), `GC_Observer_MarkTarget`
("target marked", 2D for both players). The barrel's gear sound is a looping component on the mortar, driven by the
replicated aim. The ambient loop is an `AmbientSound` actor in the level (2D, not replicated: every machine plays its
own copy, a dedicated server has no audio). Shot and explosions stay audible to 800 m.

**GAS usage.** Each station owns its Ability System Component, because the abilities belong to the weapon, not the player.
Two abilities, two cooldown effects, seven native tags (`MortarSimGameplayTags`: abilities, cooldowns, Gameplay Cues).

**Performance notes.**
- No actor ticks. Updates come from timers, overlaps and delegates. The only per-frame code is the target indicator
  widget, because it must follow the camera; it does nothing while no target is marked.
- The trajectory preview is one instanced mesh (one draw call) and is only rebuilt when the aim changes.
- Network rates are tuned: stations update at 30 Hz, RPCs only fire while input changes, and quantized vectors are used.

## Test procedure (2 players)
Run it once as **Play As Listen Server** and once as **Play As Client**.
1. Walk to the mortar and press F: the camera switches, and the other window shows your character standing at the mortar.
2. The second player presses F at the same mortar: refused ("in use"). They go to the observer instead.
3. On the mortar, ← → turn it and stop at the limits. The dotted path updates live while changing pitch and speed.
4. On the observer, the scope mask appears. The mouse wheel zooms. The coordinates and distance under the crosshair update.
5. Press L: the red beam and the on-screen TARGET marker appear for both players, and the Mortar UI shows the target
   coordinates and distance at once. Turn away from the target: the marker waits at the screen edge on the target's side.
   Press C: the beam, the on-screen marker and the Mortar UI target info disappear for both players.
6. Fire with Space and with the button. The shell follows the arc in both windows, and the orange impact sphere appears at the same spot.
7. Optional stress test: `Net PktLag=150`, `Net PktLoss=5`, `showdebug abilitysystem`, `stat net`.

Editor setup from scratch: see `SETUP_CHECKLIST.md`.

## Credits

- Ambient sound (`/Game/Art/Audio/SW_Ambient`): "WINDDsgn_The Wind In The Steppe Or Prairie.With Gusts And Whistles.Artificial 1_EM"
  by newlocknew, https://freesound.org/s/773905/, licensed under
  [Creative Commons Attribution 4.0](https://creativecommons.org/licenses/by/4.0/). Used in-game as a looping ambience;
  the raw file is not redistributed.
