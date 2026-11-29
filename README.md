# MortarSim — Havan Simülasyon Sistemi

Two-player mortar fire-support simulation (Unreal Engine 5.7, C++, Gameplay Ability System, Enhanced Input).
One player operates the **Mortar**, the other the **Forward Observer** (spotter). It runs as a Listen Server and
with clients on a dedicated server.

## Getting started

- **Unreal Engine 5.7** and **Visual Studio 2022** with the C++ game development workload (`.vsconfig` lists the
  components).
- The repository uses **Git LFS** for all binary assets: install it before cloning (`git lfs install`).
- Open `MortarSim.uproject` and let it build the C++ modules. The required plugins (Gameplay Abilities, Geometry
  Scripting, Python and Editor Scripting for editor tools) are enabled in the project.
- The default map is `/Game/Maps/OpenWorldMap`. To test with two players: **Play → Number of Players = 2**, then
  **Play As Listen Server** or **Play As Client**.

## Key bindings

| Where | Key | Action |
|---|---|---|
| On foot | W A S D / Mouse / Space | Move / look / jump |
| On foot | **F** | Take control of the nearby Mortar or Forward Observer (refused if someone is using it) |
| Mortar | **← / →** | Turn left / right (limited to ±45°) |
| Mortar | **Space** or **Fire button** | Fire |
| Mortar | UI | Initial speed (m/s) field, pitch slider 45–90°; the trajectory follows while dragging |
| Mortar | **F** | Leave the mortar |
| Observer | Mouse | Look through the camera on the tripod |
| Observer | **Mouse wheel** or **Q / E** | Zoom out / in (FOV 5–40°) |
| Observer | **L** | Mark the point under the crosshair as the target |
| Observer | **C** | Clear the marked target (removes the beam and the on-screen marker for both players) |
| Observer | **F** | Leave the observer station |

## Architecture

```
Source/MortarSim
├── Core/           GameMode, GameState (shared target), PlayerController (input contexts), HUD (widget per pawn)
├── Characters/     MortarSimCharacter (first-person character, F interaction, footsteps)
├── Interaction/    IInteractable (interface), InteractionComponent (overlap detection + server request)
├── Stations/       StationPawn (shared base) → MortarPawn, ForwardObserverPawn; TrajectoryPreviewComponent
├── Abilities/      MortarFireAbility (GA_MortarFire), MarkTargetAbility (GA_MarkTarget)
├── Projectiles/    MortarProjectile
├── Effects/        GameplayCueNotify_OneShotEffects (the project's Gameplay Cue class), OneShotEffect
├── Animation/      AnimNotify_Footstep
├── Targeting/      TargetMarker (local visual of the shared target)
└── UI/             MortarUI, ForwardObserverUI, InteractionPromptUI, TargetIndicatorUI (+ WBP layouts in /Game/MortarSim/UI)
Source/MortarSimEditor   Editor-only helpers (widget layout building), not part of the game
```

**Possession.** The character's `InteractionComponent` finds stations by overlap and sends one Reliable Server RPC on
F. The server checks distance and occupancy, possesses the station, and parks the character at the station's
`OperatorPoint`: attached (so it turns with the mortar), movement switched off, still owned by its player. The other
player sees the operator standing at the station. F inside a station detaches the character and possesses it again.
If a player disconnects while operating, the station is released first.

**Each pawn brings its own controls and UI.** On possession the pawn asks the PlayerController to swap to its Input
Mapping Context, and the HUD swaps the widget using a pawn-class → widget table. The target indicator (an on-screen
marker over the marked target, waiting at the screen edge when it is out of view) is the one widget the HUD keeps on
every screen.

**Network model.**
- Aiming (mortar yaw / pitch / speed, observer view) is applied locally right away and streamed to the server with an
  **Unreliable** RPC; the final value of each change (key released, slider let go, speed committed) is sent
  **Reliable**. It is replicated to the other player with `COND_SkipOwner`, so they see the barrel or the observer
  camera turn.
- Actions (fire, mark, clear) send the **final** values with a **Reliable** RPC. The server clamps them and activates
  a **server-only Gameplay Ability** by tag (fire, mark); the ability's cooldown is a Gameplay Effect.
- The marked target lives in the **GameState** (one replicated struct, data only). The Mortar UI, the Observer UI,
  the on-screen target marker and the `TargetMarker` beam all listen to its change delegate. The beam is placed in the
  level and is not replicated: every machine moves its own copy.
- The projectile is spawned by the server and replicated with movement. Clients take the replicated velocity, so they
  simulate the same parabola. The server announces the impact point with one Reliable multicast; every machine snaps
  the shell there and plays the impact cue (explosion + sound) locally, so every player sees the same impact.
- Everything only one player needs stays on that machine: the trajectory preview, zoom, look-at readout, HUD,
  footsteps, effects and ambient sound.

**Trajectory preview (mortar operator only).** `PredictProjectilePath` simulates the shell exactly (same gravity,
10 cm radius, same collision channel), and the path is drawn as a dashed orange line: one stretched cylinder instance
per dash, so the whole line is one draw call, wider further from the muzzle so it stays readable at range. A ring lies
on the ground where the path hits. The shell itself is a finned mortar bomb whose nose follows the arc; its collision
is the same 10 cm sphere the preview simulates.

**Effects and sound.** Ability events are Gameplay Cues (`/Game/MortarSim/Cues`): `GC_Mortar_Fire` (muzzle flashes,
shock wave, cannon shot), `GC_Mortar_Impact` (explosion, one of two explosion sounds), `GC_Observer_MarkTarget`
("target marked", 2D for both players). The barrel's gear sound is a looping component on the mortar, driven by the
replicated aim. Footsteps are anim notifies at the walk / jog animations' foot plants that ask the character to play a
step; landings play from `Landed`. The ambient loop is an `AmbientSound` actor in the level. Shot and explosions stay
audible to 800 m.

**GAS usage.** Each station owns its Ability System Component, because the abilities belong to the weapon, not the
player. Two abilities, two cooldown effects, seven native tags (`MortarSimGameplayTags`: abilities, cooldowns,
Gameplay Cues).

**The level.** `OpenWorldMap` is a World Partition map (2 km). The terrain has an additive "Hills" landscape edit layer
(rolling hills in the middle, larger hills beyond the mortar's range, the game area itself untouched). The ground
material blends gravel into darker earth on slopes and spawns **Landscape Grass** around the camera. Sandstone rocks
cluster on the hillsides and dry shrubs grow on flatter ground (foliage instances, none in the game area). Height fog,
aerial perspective and a low sun give depth; HLODs show the far hills beyond the loading range. The mortar base and
the observer tripod are solid; their moving parts are not.

**Performance notes.**
- No actor ticks. Updates come from timers, overlaps, delegates and anim notifies. The only per-frame code is the
  target indicator widget, because it must follow the camera; it does nothing while no target is marked.
- The trajectory preview is one instanced mesh (one draw call) and is only rebuilt when the aim changes.
- Network rates are tuned: stations update at 30 Hz, RPCs only fire while input changes, and quantized vectors are used.
- Landscape Grass is generated only near the camera and never saved; rocks are instances of one Nanite mesh; shrubs
  switch to billboards and are culled at 200–300 m; no grass or shrub casts shadows; effects never spawn on a
  dedicated server.

## Content layout

| Folder | What |
|---|---|
| `MortarSim/` | Gameplay assets: Blueprints, Abilities (GA / GE), Cues, Input, UI, Materials |
| `Art/Weapons/` | Mortar (split into base and barrel) and the mortar shell |
| `Art/Optics/` | Observer camera (split into tripod and camera body) |
| `Art/Props/` | Trench walls and sandbags, sandstone rock |
| `Art/Foliage/` | Grass (Landscape Grass type `LGT_Ground`), dry shrubs |
| `Art/Landscape/` | Ground material and textures |
| `Art/VFX/`, `Art/Audio/` | Explosion and muzzle effects; sounds and attenuation settings |
| `Characters/`, `FirstPerson/`, `Input/`, `LevelPrototyping/` | First Person template content still in use |
| `Maps/` | `OpenWorldMap` |

## Credits

- Ambient sound (`/Game/Art/Audio/SW_Ambient`): "WINDDsgn_The Wind In The Steppe Or Prairie.With Gusts And Whistles.Artificial 1_EM"
  by newlocknew, https://freesound.org/s/773905/, licensed under
  [Creative Commons Attribution 4.0](https://creativecommons.org/licenses/by/4.0/). Used in-game as a looping ambience;
  the raw file is not redistributed.
- Models, textures and effects from [Fab](https://www.fab.com) (Quixel Megascans ground surface, trench walls and
  sandbags, rock, grass and shrubs; the mortar, observer camera and mortar shell models; two VFX packs), used under
  their Fab licenses.
