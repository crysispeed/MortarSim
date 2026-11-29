# MortarSim — Havan Simülasyon Sistemi

A two-player mortar simulation built in Unreal Engine 5.7 with C++. One player fires the mortar, the other spots
targets as the forward observer. It works both as a listen server and on a dedicated server.

## Getting started

- You need Unreal Engine 5.7 and Visual Studio 2022 (the `.vsconfig` file lists the required components).
- Assets are stored with Git LFS, so run `git lfs install` before cloning.
- Open `MortarSim.uproject` and let it compile. The map is `OpenWorldMap`.
- To play with two players, set **Number of Players** to 2 and choose **Play As Listen Server** or **Play As Client**.

## Controls

| Where | Key | Action |
|---|---|---|
| On foot | W A S D, Mouse, Space | Move, look, jump |
| On foot | **F** | Use the mortar or the observer station (if it's free) |
| Mortar | **← / →** | Turn left / right (up to 45°) |
| Mortar | **Space** or **Fire** button | Fire |
| Mortar | UI | Set the initial speed and the pitch (45–90°) |
| Mortar | **F** | Leave the mortar |
| Observer | Mouse | Look around |
| Observer | **Mouse wheel** or **Q / E** | Zoom |
| Observer | **L** | Mark the point in the crosshair as the target |
| Observer | **C** | Clear the target |
| Observer | **F** | Leave the station |

## How it works

**Stations.** Walking up to the mortar or the observer and pressing F asks the server to hand you control. Your
character stays next to the station, so the other player can see who's using it.

**Controls and UI.** Each station has its own input mapping and its own screen. The HUD switches the screen when you
change pawn. A small marker shows the target's position on every screen.

**Networking.** Aiming is applied right away on your machine and sent to the server, and the other player sees the
barrel or the camera turn. Firing and marking go through the server, which checks the values and runs a Gameplay
Ability with a cooldown. The marked target is stored in the GameState, so both players always see the same one. The
shell is spawned on the server and replicated, and every player sees the impact at the same spot.

**Trajectory.** The mortar operator sees a dashed line along the predicted path and a ring where the shell will land.
The prediction uses the same physics as the real shell, so the two match.

**Effects and sound.** The muzzle flash, explosion and their sounds are Gameplay Cues. The mortar makes a gear sound
while it turns, the character has footsteps, and there's an ambient wind loop in the level.

**The level.** A 2 km World Partition map with hills, grass, rocks and dry shrubs. The play area in the middle is kept
clear.

**Performance.** Nothing ticks except the target marker widget. The trajectory is drawn in a single draw call, grass
only spawns near the camera, and network updates are only sent while something changes.

## Code layout

```
Source/MortarSim
├── Core/           GameMode, GameState, PlayerController, HUD
├── Characters/     First-person character
├── Interaction/    Finding and using stations
├── Stations/       Mortar and observer pawns, trajectory preview
├── Abilities/      Fire and mark-target abilities
├── Projectiles/    Mortar shell
├── Effects/        Gameplay Cue effects
├── Animation/      Footstep notify
├── Targeting/      Target marker beam
└── UI/             Mortar, observer, prompt and target marker widgets
Source/MortarSimEditor   Editor-only helpers
```

## Credits

- Ambient sound: "WINDDsgn_The Wind In The Steppe Or Prairie.With Gusts And Whistles.Artificial 1_EM" by
  newlocknew (https://freesound.org/s/773905/), licensed under
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- Models, textures and effects from [Fab](https://www.fab.com), including Quixel Megascans assets.
