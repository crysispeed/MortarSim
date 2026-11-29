# MortarSim — Editor setup checklist

The C++ is already compiled. These are the editor steps that can't be done from code.
Do them in order; each one takes a minute or two.

## 0. Open the project
1. **Close the editor** if it is open (new C++ module + new plugins need a restart).
2. Double-click `MortarSim.uproject`. Accept enabling plugins if asked.
   - Optional (for your IDE): right-click `MortarSim.uproject` → *Generate Visual Studio project files*.

## 1. Asset script — ALREADY DONE (ran headless)
`Tools/create_mortarsim_assets.py` already created and saved everything under `/Game/MortarSim`:
- input actions and mapping contexts
- all Blueprints, with their defaults filled in
- the cooldown GEs with their durations
- the materials `M_TargetMarker` and `M_BinocularMask` (the trajectory's `M_TrajectoryLine` / `M_ImpactMarker` come from `Tools/setup_trajectory_visuals.py`)
- the meshes on the stations, the projectile, the marker and the character

Only re-run it if you delete those assets. With the editor closed:
```
UnrealEditor-Cmd.exe MortarSim.uproject -run=pythonscript -script="<full path>\Tools\create_mortarsim_assets.py" -unattended -NullRHI
```

## 2. Cooldown tags (2 clicks per asset, `/Game/MortarSim/Abilities`)
Python can't reach this component's tag property, so add the tag by hand:
open the GE → **Components → + → Grant Tags to Target Actor** → *Add Tags* → add the tag.

| Asset | Tag |
|---|---|
| `GE_MortarFireCooldown` (duration 2 s, already set) | `Cooldown.Mortar.Fire` |
| `GE_MarkTargetCooldown` (duration 0.5 s, already set) | `Cooldown.Observer.MarkTarget` |

## 3. Quick visual check of the Blueprints (only adjust if something looks off)
- **BP_MortarPawn**: `SM_Mortar` is rotated -90° so its barrel points along +X.
  - Look in the viewport and move `PitchPivot` (now at Z 110) to the barrel base.
  - First-person view: move `OperatorPoint` (child of `YawPivot`) to where the gunner should stand, e.g. behind and to the left of the barrel. The `Camera` sits 64 cm above it at eye height; it must not end up inside the mortar mesh.
  - Move `MuzzlePoint` (now 250 cm forward) to the barrel tip.
- **Split meshes (ALREADY DONE, headless)**: `Tools/split_station_meshes.py` (Geometry Script plugin) cut the one-piece models (`*_Source`) into parts next to them in `/Game/Art/`:
  - `Art/Weapons/Mortar/`: `SM_Mortar_Base` on `MortarMesh` (turns) + `SM_Mortar_Barrel` on `BarrelMesh` (also tilts, hinge = `PitchPivot`).
  - `Art/Optics/ObserverCamera/`: `SM_ObserverCamera_Tripod` on `TripodMesh` (never moves) + `SM_ObserverCamera_Body` on `OpticsMesh` (pans/tilts around `OpticsHeadPivot`).
  - To move the barrel's hinge: move `PitchPivot`, then re-run the script so `BarrelMesh` is re-aligned. To move the tripod head: move `OpticsHeadPivot` and move `OpticsMesh` back by the same amount.
- **BP_MortarSimCharacter**: the mesh and anim BPs were copied from `BP_FirstPersonCharacter`. Compare the two once.

## 4. Widget layouts — ALREADY BUILT (headless), fine-tune by hand
`Tools/build_widget_layouts.py` built the three layouts in `/Game/MortarSim/UI` (it uses the editor-only
helper module `MortarSimEditor`, because Python can't reach a Widget Blueprint's widget tree).
Open each one and adjust positions, sizes, fonts and colours freely. **Do not rename** these widgets,
the C++ finds them by name (`BindWidget`):

| Widget Blueprint | Names the C++ needs |
|---|---|
| `WBP_InteractionPrompt` | `PromptText` |
| `WBP_MortarUI` | `LaunchSpeedSpinBox`, `PitchSlider`, `PitchValueText`, `YawValueText`, `FireButton`, `TargetCoordinatesText`, `TargetDistanceText` |
| `WBP_ForwardObserverUI` | `LookAtCoordinatesText`, `LookAtDistanceText`, `ZoomText`, `MarkedTargetText` |

Already set by the script: `PitchSlider` and `FireButton` have **Is Focusable OFF** (arrow keys and Space stay
with the mortar); the scope mask and crosshair ignore mouse clicks.
The script only builds a Widget Blueprint whose tree is empty, so re-running it never overwrites your changes.

## 5. HUD table — ALREADY DONE (filled headless)
**BP_MortarSimHUD → Class Defaults → Pawn Widgets** already contains:

| Pawn Class | Widget Class | Show Mouse Cursor |
|---|---|---|
| BP_MortarSimCharacter | WBP_InteractionPrompt | ☐ |
| BP_MortarPawn | WBP_MortarUI | ☑ |
| BP_ForwardObserverPawn | WBP_ForwardObserverUI | ☐ |

## 6. Level (`OpenWorldMap`)
1. World Settings → **GameMode Override**: `BP_MortarSimGameMode` (or leave empty; the project default already is).
2. Place **BP_MortarPawn** on flat ground.
3. Place **BP_ForwardObserverPawn** 100–200 m away, with a clear view of the target area.
4. Place **2 Player Starts** a few meters from the mortar. In their details untick **Is Spatially Loaded**.
5. **Place one `BP_TargetMarker`** anywhere (folder `Gameplay`). It hides itself until a target is marked and moves itself there; it is not replicated, every machine runs its own copy. *Is Spatially Loaded* is already off in C++.
6. Remove any leftover template `BP_FirstPersonCharacter` placed in the level.
7. World Settings → World Partition → Runtime Settings → *Grids* → **Loading Range ≥ 80000** (800 m),
   so shells and the observer's trace never hit an unloaded area.

## 7. Test
*Play → (⋮) Advanced Settings*: **Number of Players = 2**.
- Net Mode **Play As Listen Server**, then **Play As Client** (dedicated server).
- Full test list: see `README.md → Test procedure`.

## Content layout

| Folder | What |
|---|---|
| `MortarSim/` | Our gameplay assets: Abilities (GA/GE), Blueprints, Cues (Gameplay Cues, the only folder GAS scans for them), Input, UI, Materials |
| `Art/Weapons/Mortar/` | Mortar model (Fab, 130 mm gun): `_Source` + split `_Base` / `_Barrel` |
| `Art/Optics/ObserverCamera/` | Observer camera on tripod (Fab): `_Source` + split `_Body` / `_Tripod`, `Materials/` |
| `Art/Props/Trenches/` | Megascans sandbag and trench walls placed in the level |
| `Art/Foliage/Grass/` | Megascans grasses (`SM_`, `MI_`, `T_`, `FT_`) and `LGT_Ground`, the Landscape Grass type the ground material spawns around the camera (`Tools/build_landscape_material.py`) |
| `Art/Foliage/Grass/Materials/` | Project copies of Fab's foliage masters with "Used with Instanced Static Meshes" saved (`Tools/fix_grass_materials.py`), used by the grass and the shrubs; the engine's own copies can't keep that flag |
| `Art/Foliage/Shrubs/DeadShrubs/` | Megascans dry shrubs, 8 variants (`Tools/setup_shrubs.py`), scattered by `Tools/scatter_props.py` |
| `Art/Props/Rocks/` | Megascans sandstone rock + `Materials/M_Rock_Base` (`Tools/setup_rocks.py`), scattered by `Tools/scatter_props.py` |
| `Art/Landscape/` | Ground: `M_Landscape_GravelOnSoil` + `MI_Landscape_GravelOnSoil` (tiling, slope layer and grass density are parameters) and its textures (`Tools/build_landscape_material.py`) |

The terrain itself: `Tools/sculpt_hills.py` writes the "Hills" landscape edit layer, `Tools/atmosphere_pass.py` the fog. After `scatter_props.py`, Save All and reopen the map: the editor does not redraw the new shrubs until then.
| `Art/VFX/Explosion/`, `Art/VFX/MuzzleFlash/` | The effects we use from two Fab packs and what they need (`Tools/organize_vfx.py`): impact explosion on `BP_MortarProjectile`, muzzle flashes + shock wave in `GC_Mortar_Fire` |
| `Characters/`, `FirstPerson/`, `Input/`, `LevelPrototyping/` | First Person template (unused parts removed) |
| `Maps/` | `OpenWorldMap` |

## Ambient sound (placed by hand)

In `OpenWorldMap`: Place Actors -> Audio -> **Ambient Sound**, anywhere. Details: **Sound** = `SW_Ambient`, leave
**Attenuation** empty (2D), untick **Is Spatially Loaded** (World Partition: always loaded). Save the map.

