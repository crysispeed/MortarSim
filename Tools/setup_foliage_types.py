"""
Sets up the foliage types for hand-painting in Foliage Mode (run headless, editor closed):

    UnrealEditor-Cmd.exe MortarSim.uproject -run=pythonscript -script="<full path>\\Tools\\setup_foliage_types.py" -unattended -NullRHI

- Grass (Megascans, /Game/Art/Foliage/Grass): sparse, culled at 80-120 m, no shadows, no collision.
- Trees (/Game/Art/Foliage/Trees, any subfolder): one FT_ next to each static mesh found there (none yet),
  sparse with spacing, shadows on, collision on so shells and the observer's trace hit the trunks.
Safe to re-run: it only overwrites the settings below and creates missing tree foliage types.
"""
import unreal

lib = unreal.EditorAssetLibrary
registry = unreal.AssetRegistryHelpers.get_asset_registry()
GRASS_DIR = "/Game/Art/Foliage/Grass"
TREES_DIR = "/Game/Art/Foliage/Trees"
TEMPLATE_FOLIAGE_TYPE = GRASS_DIR + "/WildGrass/FT_WildGrass_A"   # duplicated to make the tree foliage types


def log(message):
    unreal.log("[Foliage] " + message)


def float_interval(minimum, maximum):
    interval = unreal.FloatInterval()
    interval.min = minimum
    interval.max = maximum
    return interval


def int32_interval(minimum, maximum):
    interval = unreal.Int32Interval()
    interval.min = minimum
    interval.max = maximum
    return interval


def assets_in(folder, class_name):
    registry.search_all_assets(True)
    return [a for a in registry.get_assets_by_path(folder, recursive=True) if str(a.asset_class_path.asset_name) == class_name]


def set_collision(foliage_type, profile_name):
    body = foliage_type.get_editor_property("body_instance")
    body.set_editor_property("collision_profile_name", profile_name)
    foliage_type.set_editor_property("body_instance", body)


# ---------------------------------------------------------------------------
# Grass: lots of small instances, so every cost is cut
# ---------------------------------------------------------------------------
for asset_data in assets_in(GRASS_DIR, "FoliageType_InstancedStaticMesh"):
    grass = lib.load_asset(str(asset_data.package_name))
    grass.set_editor_property("density", 20.0)                       # per 10 x 10 m painted: sparse patches
    grass.set_editor_property("radius", 30.0)                        # tufts at least 30 cm apart
    grass.set_editor_property("scale_x", float_interval(0.8, 1.3))
    grass.set_editor_property("align_to_normal", True)               # follows the slope
    grass.set_editor_property("ground_slope_angle", float_interval(0.0, 40.0))
    # Fades out 80-120 m away (tuned in the editor). Distant tufts are cheap billboard cards.
    # Scalability scales this down further (View Distance quality), e.g. on Medium.
    grass.set_editor_property("cull_distance", int32_interval(8000, 12000))
    grass.set_editor_property("cast_shadow", False)                  # grass shadows cost a lot and are barely visible
    set_collision(grass, "NoCollision")
    lib.save_loaded_asset(grass, False)
    log("grass " + str(asset_data.asset_name))

# ---------------------------------------------------------------------------
# Trees: few instances, they matter for gameplay (cover, shells hit them)
# ---------------------------------------------------------------------------
tree_meshes = assets_in(TREES_DIR, "StaticMesh")
if not tree_meshes:
    log("No tree meshes in {} yet: add some, then run this again.".format(TREES_DIR))

for mesh_data in tree_meshes:
    mesh_name = str(mesh_data.asset_name)
    mesh_folder = str(mesh_data.package_path)
    foliage_path = "{}/FT_{}".format(mesh_folder, mesh_name[3:] if mesh_name.startswith("SM_") else mesh_name)
    if not lib.does_asset_exist(foliage_path):
        lib.duplicate_asset(TEMPLATE_FOLIAGE_TYPE, foliage_path)
    tree = lib.load_asset(foliage_path)
    tree.set_editor_property("mesh", lib.load_asset(str(mesh_data.package_name)))
    tree.set_editor_property("density", 1.0)                         # about 1 tree per 10 x 10 m painted
    tree.set_editor_property("radius", 600.0)                        # at least 6 m between trees
    tree.set_editor_property("scale_x", float_interval(0.8, 1.2))
    tree.set_editor_property("align_to_normal", False)               # trees grow straight up, even on a slope
    tree.set_editor_property("random_pitch_angle", 0.0)              # the grass template may tilt; trees must not
    tree.set_editor_property("random_yaw", True)
    tree.set_editor_property("ground_slope_angle", float_interval(0.0, 25.0))
    tree.set_editor_property("cull_distance", int32_interval(0, 0))  # never culled: they matter at firing range (Nanite keeps them cheap)
    tree.set_editor_property("cast_shadow", True)
    set_collision(tree, "BlockAll")
    lib.save_loaded_asset(tree, False)
    log("tree {} -> {}".format(mesh_name, foliage_path))

log("Done.")
