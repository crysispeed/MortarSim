"""Scatters FT_Rock_Sandstone over OpenWorldMap in natural clusters, keeping the game area clear.

Run inside the open editor with OpenWorldMap loaded (World Partition: whole landscape loaded):
Tools > Execute Python Script. Then Save All.

- Clusters: a big rock with smaller ones around it, mostly on hillsides (steeper ground = more likely),
  fewer on flat ground, none near the game area (stations, player starts, trenches).
- Every rock is traced onto the landscape, leaned towards the slope, randomly turned and tilted, and sunk in
  by about a quarter of its height so it looks embedded rather than placed on top.
- Re-running replaces the rocks (RemoveAllInstances first), so tune the numbers below and run again.
  CLEAR_ONLY = True removes them all. (Foliage added from script has no Ctrl+Z.)
- Uses AInstancedFoliageActor::AddInstances, which puts each rock into the right World Partition foliage actor.
"""
import math
import random
import unreal

PREFIX = "[RockScatter] "
FOLIAGE_TYPE = "/Game/Art/Props/Rocks/Sandstone/FT_Rock_Sandstone"
CLEAR_ONLY = False

# --- Tuning -----------------------------------------------------------------------------
SEED = 11
CLUSTER_ATTEMPTS = 900          # random cluster positions tried over the whole landscape
ROCKS_PER_CLUSTER = (3, 10)     # small rocks around each big one
CLUSTER_RADIUS_M = (4.0, 14.0)
BIG_ROCK_SCALE = (2.5, 6.0)     # the mesh is 0.6 m: 1.5 .. 3.6 m boulders
SMALL_ROCK_SCALE = (0.6, 2.2)   # 0.35 .. 1.3 m
FLAT_GROUND_CHANCE = 0.15       # chance a cluster is kept on flat ground; steep ground is always kept
STEEP = 0.12                    # 1 - normal.z at which ground counts as fully steep (about 28 degrees)
LEAN_TO_SLOPE = 0.7             # 0 = upright, 1 = fully aligned to the ground
RANDOM_TILT = 0.25
SINK = 0.25                     # fraction of the rock's height pushed into the ground
MESH_HEIGHT_CM = 21.0

# --- Game area: kept clear --------------------------------------------------------------------
GAME_AREA_FOLDERS = ("Gameplay/Stations", "Gameplay/PlayerStarts", "Environment/Trenches")
GAME_CLEARANCE_M = 70.0         # no rock within this distance of any game-area actor


def log(message):
    unreal.log(PREFIX + message)


world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
foliage_type = unreal.EditorAssetLibrary.load_asset(FOLIAGE_TYPE)
if foliage_type is None:
    raise RuntimeError(PREFIX + "Missing " + FOLIAGE_TYPE + ": run setup_rocks.py first.")

unreal.InstancedFoliageActor.remove_all_instances(world, foliage_type)
log("Removed the previous rocks.")

# --- Landscape bounds and game area ------------------------------------------------------------
proxies = [a for a in actors if isinstance(a, unreal.LandscapeStreamingProxy)]
if not proxies:
    raise RuntimeError(PREFIX + "No loaded landscape regions.")
min_x = min_y = float("inf")
max_x = max_y = float("-inf")
for proxy in proxies:
    origin, extent = proxy.get_actor_bounds(False)
    min_x, min_y = min(min_x, origin.x - extent.x), min(min_y, origin.y - extent.y)
    max_x, max_y = max(max_x, origin.x + extent.x), max(max_y, origin.y + extent.y)

game_points = [a.get_actor_location() for a in actors if str(a.get_folder_path()).startswith(GAME_AREA_FOLDERS)]
if not game_points:
    raise RuntimeError(PREFIX + "No actors in the game-area folders {}.".format(GAME_AREA_FOLDERS))
clearance_cm = GAME_CLEARANCE_M * 100.0
log("Game area: {} actors, kept clear within {:.0f} m".format(len(game_points), GAME_CLEARANCE_M))


def in_game_area(x, y):
    return any(math.hypot(x - p.x, y - p.y) < clearance_cm for p in game_points)


def ground_at(x, y):
    """(location, normal) on the landscape, or None. Only landscape hits count (grass has no collision)."""
    hit = unreal.SystemLibrary.line_trace_single(
        world, unreal.Vector(x, y, 500000.0), unreal.Vector(x, y, -500000.0),
        unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [], unreal.DrawDebugTrace.NONE, True)
    if hit is None:
        return None
    fields = hit.to_tuple()
    hit_actor = next((f for f in fields if isinstance(f, unreal.Actor)), None)
    if not isinstance(hit_actor, (unreal.Landscape, unreal.LandscapeStreamingProxy)):
        return None
    vectors = [f for f in fields if isinstance(f, unreal.Vector)]   # Location, ImpactPoint, Normal, ImpactNormal, ...
    location, normal = vectors[0], vectors[3]
    if not 0.0 < normal.z <= 1.001 or abs(location.z - 500000.0) < 1.0:
        raise RuntimeError(PREFIX + "Unexpected hit result layout: location {} normal {}".format(location, normal))
    return location, normal


def rock_transform(location, normal, scale, rng):
    up = unreal.Vector(0.0, 0.0, 1.0)
    tilt = unreal.Vector(rng.uniform(-1, 1), rng.uniform(-1, 1), 0.0) * RANDOM_TILT
    z_axis = (up * (1.0 - LEAN_TO_SLOPE) + normal * LEAN_TO_SLOPE + tilt).normal()
    yaw = rng.uniform(0.0, 2.0 * math.pi)
    x_axis = unreal.Vector(math.cos(yaw), math.sin(yaw), 0.0)
    rotation = unreal.MathLibrary.make_rot_from_zx(z_axis, x_axis)
    sunk = location - z_axis * (MESH_HEIGHT_CM * scale * SINK)
    return unreal.Transform(sunk, rotation, unreal.Vector(scale, scale, scale))


# --- Scatter ---------------------------------------------------------------------------------
def scatter():
    rng = random.Random(SEED)
    transforms = []
    clusters = 0
    skipped_game_area = 0
    skipped_flat = 0
    for _ in range(CLUSTER_ATTEMPTS):
        x = rng.uniform(min_x, max_x)
        y = rng.uniform(min_y, max_y)
        if in_game_area(x, y):
            skipped_game_area += 1
            continue
        ground = ground_at(x, y)
        if ground is None:
            continue
        centre, normal = ground
        steepness = 1.0 - normal.z
        keep_chance = FLAT_GROUND_CHANCE + (1.0 - FLAT_GROUND_CHANCE) * min(1.0, steepness / STEEP)
        if rng.random() > keep_chance:
            skipped_flat += 1
            continue

        clusters += 1
        transforms.append(rock_transform(centre, normal, rng.uniform(*BIG_ROCK_SCALE), rng))
        radius_cm = rng.uniform(*CLUSTER_RADIUS_M) * 100.0
        for _ in range(rng.randint(*ROCKS_PER_CLUSTER)):
            angle = rng.uniform(0.0, 2.0 * math.pi)
            distance = radius_cm * math.sqrt(rng.random())
            rx, ry = x + math.cos(angle) * distance, y + math.sin(angle) * distance
            if in_game_area(rx, ry):
                continue
            small_ground = ground_at(rx, ry)
            if small_ground is not None:
                transforms.append(rock_transform(small_ground[0], small_ground[1], rng.uniform(*SMALL_ROCK_SCALE), rng))

    unreal.InstancedFoliageActor.add_instances(world, foliage_type, transforms)
    log("{} clusters, {} rocks placed ({} spots skipped for the game area, {} flat spots skipped).".format(
        clusters, len(transforms), skipped_game_area, skipped_flat))
    log("Done. Look around, then Save All. Re-run to change the layout; CLEAR_ONLY = True to remove them.")


if CLEAR_ONLY:
    log("CLEAR_ONLY: rocks removed, nothing placed.")
else:
    scatter()
