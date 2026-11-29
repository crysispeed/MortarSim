"""Scatters rocks and shrubs over OpenWorldMap in natural clusters, keeping the game area clear.

Run inside the open editor with OpenWorldMap loaded (World Partition: whole landscape loaded):
Tools > Execute Python Script. Then Save All.

Each entry in PROFILES is one kind of prop:
- rocks:  big rock + smaller ones around it, mostly on hillsides (steep ground = more likely).
- shrubs: small groups of dry bushes on flat and gentle ground (valleys, foot of slopes), never on steep slopes.
Every prop is traced onto the landscape, leaned towards the slope, randomly turned and tilted, and sunk in a little.
Nothing is placed within the profile's clearance of the game area (stations, player starts, trenches).

- Re-running replaces a profile's props (RemoveAllInstances on its foliage types first). With the same SEED and
  numbers the layout comes out identical, so re-running only "rocks" keeps the rocks you already have.
- RUN chooses which profiles run; CLEAR_ONLY = True removes them without placing new ones.
  (Foliage added from script has no Ctrl+Z.)
- Uses AInstancedFoliageActor::AddInstances, which puts each prop into the right World Partition foliage actor.
- The Megascans shrubs (non-Nanite, with LODs) may stay invisible in the editor right after a run: Save All and
  reopen the map and they render. The data is correct; it is only the editor's view not refreshing.
"""
import math
import random
import unreal

PREFIX = "[Scatter] "
RUN = ("rocks", "shrubs")
CLEAR_ONLY = False

GAME_AREA_FOLDERS = ("Gameplay/Stations", "Gameplay/PlayerStarts", "Environment/Trenches")
STEEP = 0.12   # 1 - normal.z at which ground counts as fully steep (about 28 degrees)

PROFILES = {
    "rocks": dict(
        foliage_types=["/Game/Art/Props/Rocks/Sandstone/FT_Rock_Sandstone"],
        seed=11,
        cluster_attempts=900,
        props_per_cluster=(3, 10),
        cluster_radius_m=(4.0, 14.0),
        leader_scale=(2.5, 6.0),        # the mesh is 0.6 m: 1.5 .. 3.6 m boulders
        follower_scale=(0.6, 2.2),
        flat_chance=0.15,               # chance to keep a cluster on flat ground
        steep_chance=1.0,               # chance to keep a cluster on fully steep ground
        lean_to_slope=0.7,              # 0 = upright, 1 = fully aligned to the ground
        random_tilt=0.25,
        sink=0.25,                      # fraction of the prop's height pushed into the ground
        game_clearance_m=70.0,
    ),
    "shrubs": dict(
        foliage_types=["/Game/Art/Foliage/Shrubs/DeadShrubs/FT_DeadShrub_" + v for v in "ABCDEFGH"],
        seed=23,
        cluster_attempts=15000,         # small bushes: needs many to read from the stations (~30k shrubs)
        props_per_cluster=(1, 5),
        cluster_radius_m=(2.0, 8.0),
        leader_scale=(3.0, 4.5),        # the scans are sparse twigs, only 0.3-1.2 m wide: scaled up to read as bushes
        follower_scale=(1.8, 3.0),
        flat_chance=0.8,
        steep_chance=0.0,               # dry bushes do not grow on the steep earth slopes
        lean_to_slope=0.0,              # upright: plants grow up, not along the slope, and the Megascans
        random_tilt=0.0,                # foliage material did not render tilted shrubs (only upright ones)
        sink=0.05,
        game_clearance_m=12.0,          # bushes right outside the trenches add immersion; no collision, so harmless
    ),
}


def log(message):
    unreal.log(PREFIX + message)


world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()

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


def in_game_area(x, y, clearance_cm):
    return any(math.hypot(x - p.x, y - p.y) < clearance_cm for p in game_points)


def ground_at(x, y):
    """(location, normal) on the landscape, or None. Only landscape hits count."""
    hit = unreal.SystemLibrary.line_trace_single(
        world, unreal.Vector(x, y, 500000.0), unreal.Vector(x, y, -500000.0),
        unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [], unreal.DrawDebugTrace.NONE, True)
    if hit is None:
        return None
    fields = hit.to_tuple()
    hit_actor = next((f for f in fields if isinstance(f, unreal.Actor)), None)
    if not isinstance(hit_actor, (unreal.Landscape, unreal.LandscapeStreamingProxy)):
        return None   # a rock or another prop with collision: skip, nothing grows through it
    vectors = [f for f in fields if isinstance(f, unreal.Vector)]   # Location, ImpactPoint, Normal, ImpactNormal, ...
    location, normal = vectors[0], vectors[3]
    if not 0.0 < normal.z <= 1.001 or abs(location.z - 500000.0) < 1.0:
        raise RuntimeError(PREFIX + "Unexpected hit result layout: location {} normal {}".format(location, normal))
    return location, normal


def prop_transform(location, normal, scale, height_cm, profile, rng):
    if profile["lean_to_slope"] == 0.0 and profile["random_tilt"] == 0.0:
        # Upright: a plain yaw, built exactly like a placed actor's rotation.
        yaw_degrees = rng.uniform(0.0, 360.0)
        sunk = location - unreal.Vector(0.0, 0.0, height_cm * scale * profile["sink"])
        return unreal.Transform(sunk, unreal.Rotator(roll=0.0, pitch=0.0, yaw=yaw_degrees), unreal.Vector(scale, scale, scale))
    up = unreal.Vector(0.0, 0.0, 1.0)
    tilt = unreal.Vector(rng.uniform(-1, 1), rng.uniform(-1, 1), 0.0) * profile["random_tilt"]
    lean = profile["lean_to_slope"]
    z_axis = (up * (1.0 - lean) + normal * lean + tilt).normal()
    yaw = rng.uniform(0.0, 2.0 * math.pi)
    rotation = unreal.MathLibrary.make_rot_from_zx(z_axis, unreal.Vector(math.cos(yaw), math.sin(yaw), 0.0))
    sunk = location - z_axis * (height_cm * scale * profile["sink"])
    return unreal.Transform(sunk, rotation, unreal.Vector(scale, scale, scale))


def scatter(name, profile):
    foliage_types = [unreal.EditorAssetLibrary.load_asset(path) for path in profile["foliage_types"]]
    if None in foliage_types:
        raise RuntimeError(PREFIX + "{}: missing foliage type(s) {}. Run its setup script first.".format(
            name, [p for p, t in zip(profile["foliage_types"], foliage_types) if t is None]))
    for foliage_type in foliage_types:
        unreal.InstancedFoliageActor.remove_all_instances(world, foliage_type)
    if CLEAR_ONLY:
        log("{}: removed.".format(name))
        return

    heights = [ft.get_editor_property("mesh").get_bounds().box_extent.z * 2.0 for ft in foliage_types]
    clearance_cm = profile["game_clearance_m"] * 100.0
    rng = random.Random(profile["seed"])
    placed = [[] for _ in foliage_types]
    clusters = skipped_game = skipped_ground = 0

    def place(location, normal, scale_range):
        # No random pick for a single type: it would use up a random number and move every later prop.
        index = rng.randrange(len(foliage_types)) if len(foliage_types) > 1 else 0
        placed[index].append(prop_transform(location, normal, rng.uniform(*scale_range), heights[index], profile, rng))

    for _ in range(profile["cluster_attempts"]):
        x = rng.uniform(min_x, max_x)
        y = rng.uniform(min_y, max_y)
        if in_game_area(x, y, clearance_cm):
            skipped_game += 1
            continue
        ground = ground_at(x, y)
        if ground is None:
            continue
        centre, normal = ground
        steepness = min(1.0, (1.0 - normal.z) / STEEP)
        keep_chance = profile["flat_chance"] + (profile["steep_chance"] - profile["flat_chance"]) * steepness
        if rng.random() > keep_chance:
            skipped_ground += 1
            continue

        clusters += 1
        place(centre, normal, profile["leader_scale"])
        radius_cm = rng.uniform(*profile["cluster_radius_m"]) * 100.0
        for _ in range(rng.randint(*profile["props_per_cluster"])):
            angle = rng.uniform(0.0, 2.0 * math.pi)
            distance = radius_cm * math.sqrt(rng.random())
            fx, fy = x + math.cos(angle) * distance, y + math.sin(angle) * distance
            if in_game_area(fx, fy, clearance_cm):
                continue
            follower_ground = ground_at(fx, fy)
            if follower_ground is None:
                continue
            if profile["steep_chance"] == 0.0 and follower_ground[1].z < 1.0 - STEEP:
                continue   # no shrub on a steep slope, even at the edge of a group
            place(follower_ground[0], follower_ground[1], profile["follower_scale"])

    for foliage_type, transforms in zip(foliage_types, placed):
        if transforms:
            unreal.InstancedFoliageActor.add_instances(world, foliage_type, transforms)
    log("{}: {} clusters, {} placed ({} spots skipped for the game area, {} for the ground's steepness), clear within {:.0f} m.".format(
        name, clusters, sum(len(t) for t in placed), skipped_game, skipped_ground, profile["game_clearance_m"]))


for profile_name in RUN:
    scatter(profile_name, PROFILES[profile_name])
log("Done. Look around, then Save All.")
