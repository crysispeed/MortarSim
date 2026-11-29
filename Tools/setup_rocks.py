"""Sets up the Megascans "Rock Sandstone" for painting in Foliage Mode.

Run inside the open editor after adding the rock from Fab and saving it (Save All): Tools > Execute Python Script.
Safe to re-run.

1. Moves the rock out of /Game/Fab into /Game/Art/Props/Rocks/Sandstone with our names:
   SM_Rock_Sandstone, MI_Rock_Sandstone, T_Rock_Sandstone_<map>.
2. Foliage draws instanced meshes, which needs "Used with Instanced Static Meshes" on the MASTER material.
   Fab's masters live in the engine plugin, where that flag cannot be saved (same problem the grass had), so the
   master gets a project copy (/Game/Art/Props/Rocks/Materials) with the flag set, and the rock is reparented to it.
3. Turns Nanite on for the mesh: thousands of rock copies at any distance stay cheap.
4. Mutes the scan's orange-red towards the terrain's beige (keyword match on the Fab master's colour
   parameters, so it works whatever this Fab version calls them; every match is logged).
5. Creates FT_Rock_Sandstone: ONE small rock (0.5 m) reused at random sizes from pebble to small boulder,
   random rotation and tilt, sunk slightly into the ground, collision on (shells, the observer's trace and the
   trajectory preview all hit rocks).
"""
import unreal

lib = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
registry = unreal.AssetRegistryHelpers.get_asset_registry()

SEARCH_DIR = "/Game/Fab"
KEYWORD = "sandstone"
OUT_DIR = "/Game/Art/Props/Rocks/Sandstone"
MATERIALS_DIR = "/Game/Art/Props/Rocks/Materials"
MESH_PATH = OUT_DIR + "/SM_Rock_Sandstone"
INSTANCE_PATH = OUT_DIR + "/MI_Rock_Sandstone"
FOLIAGE_PATH = OUT_DIR + "/FT_Rock_Sandstone"
FOLIAGE_TEMPLATE = "/Game/Art/Foliage/Grass/WildGrass/FT_WildGrass_A"   # duplicated, then every setting overwritten


def log(message):
    unreal.log("[Rocks] " + message)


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


def assets_under(folder):
    registry.scan_paths_synchronous([folder], True)
    return registry.get_assets_by_path(folder, recursive=True)


def class_name(asset_data):
    return str(asset_data.asset_class_path.asset_name)


# ---------------------------------------------------------------------------
# 1. Move and rename
# ---------------------------------------------------------------------------
if not lib.does_asset_exist(MESH_PATH):
    fab_assets = [a for a in assets_under(SEARCH_DIR) if KEYWORD in str(a.package_name).lower()]
    meshes = [a for a in fab_assets if class_name(a) == "StaticMesh"]
    if not meshes:
        raise RuntimeError("[Rocks] No '{}' static mesh under {}. Add it from Fab, then Save All.".format(KEYWORD, SEARCH_DIR))

    mesh = lib.load_asset(str(meshes[0].package_name))
    renames = [unreal.AssetRenameData(mesh, OUT_DIR, "SM_Rock_Sandstone")]

    instance = mesh.get_material(0)
    if isinstance(instance, unreal.MaterialInstanceConstant) and instance.get_path_name().startswith(SEARCH_DIR):
        renames.append(unreal.AssetRenameData(instance, OUT_DIR, "MI_Rock_Sandstone"))
        dependencies = registry.get_dependencies(instance.get_outermost().get_name(),
                                                 unreal.AssetRegistryDependencyOptions(include_hard_package_references=True))
        for package in dependencies or []:
            package = str(package)
            if not package.startswith(SEARCH_DIR):
                continue
            texture = lib.load_asset(package)
            if isinstance(texture, unreal.Texture2D):
                suffix = package.rsplit("_", 1)[-1]          # Megascans names end in the map: _B, _N, _ORM
                suffix = {"B": "D"}.get(suffix, suffix)      # basecolor -> _D, like T_GravelOnSoil_D
                renames.append(unreal.AssetRenameData(texture, OUT_DIR, "T_Rock_Sandstone_" + suffix))

    tools.rename_assets(renames)
    for rename in renames:
        log("moved {}".format(rename.get_editor_property("new_name")))
else:
    log("already moved to " + OUT_DIR)

mesh = lib.load_asset(MESH_PATH)
instance = lib.load_asset(INSTANCE_PATH) if lib.does_asset_exist(INSTANCE_PATH) else mesh.get_material(0)

# ---------------------------------------------------------------------------
# 2. Master material copy with the instanced-mesh flag
# ---------------------------------------------------------------------------
parent = instance.get_editor_property("parent") if isinstance(instance, unreal.MaterialInstanceConstant) else None
if parent is not None and not parent.get_path_name().startswith("/Game/"):
    master_name = "M_Rock_" + parent.get_name().replace("M_MS_", "").replace("M_", "")
    master_path = MATERIALS_DIR + "/" + master_name
    if not lib.does_asset_exist(master_path):
        tools.duplicate_asset(master_name, MATERIALS_DIR, parent)
    master = lib.load_asset(master_path)
    master.set_editor_property("used_with_instanced_static_meshes", True)
    mel.recompile_material(master)
    lib.save_loaded_asset(master, False)
    mel.set_material_instance_parent(instance, master)
    log("master {} (copy of {}), instanced meshes on".format(master_path, parent.get_path_name()))
elif parent is not None:
    log("master already in the project: " + parent.get_path_name())
lib.save_loaded_asset(instance, False)

# ---------------------------------------------------------------------------
# 2b. Colour: the scan is a saturated orange-red; the gravel around it is pale beige
# ---------------------------------------------------------------------------
ROCK_TINT = unreal.LinearColor(0.80, 0.74, 0.68, 1.0)   # darker and towards beige
ROCK_SATURATION = 0.55                                   # 1 = as scanned
ROCK_BRIGHTNESS = 0.8

if isinstance(instance, unreal.MaterialInstanceConstant):
    scalars = [str(n) for n in mel.get_scalar_parameter_names(instance)]
    vectors = [str(n) for n in mel.get_vector_parameter_names(instance)]
    log("colour-related parameters: {}".format(
        [n for n in scalars + vectors if any(k in n.lower() for k in ("albedo", "color", "colour", "tint", "satur", "bright"))]))
    for name in vectors:
        lower = name.lower()
        if "tint" in lower and ("albedo" in lower or "color" in lower or "base" in lower or lower == "tint"):
            mel.set_material_instance_vector_parameter_value(instance, name, ROCK_TINT)
            log("set {} = {}".format(name, ROCK_TINT))
    for name in scalars:
        lower = name.lower()
        if "satur" in lower and ("albedo" in lower or "color" in lower or "base" in lower or lower.startswith("satur")):
            mel.set_material_instance_scalar_parameter_value(instance, name, ROCK_SATURATION)
            log("set {} = {}".format(name, ROCK_SATURATION))
        elif "bright" in lower and ("albedo" in lower or "color" in lower or "base" in lower or lower.startswith("bright")):
            mel.set_material_instance_scalar_parameter_value(instance, name, ROCK_BRIGHTNESS)
            log("set {} = {}".format(name, ROCK_BRIGHTNESS))
    mel.update_material_instance(instance)
    lib.save_loaded_asset(instance, False)

# ---------------------------------------------------------------------------
# 3. Nanite
# ---------------------------------------------------------------------------
nanite = mesh.get_editor_property("nanite_settings")
if not nanite.get_editor_property("enabled"):
    nanite.set_editor_property("enabled", True)
    mesh.set_editor_property("nanite_settings", nanite)
    log("Nanite turned on (the mesh rebuilds when saved)")
lib.save_loaded_asset(mesh, False)
log("mesh {}, {:.0f} x {:.0f} x {:.0f} cm".format(MESH_PATH, *[v * 2 for v in (mesh.get_bounds().box_extent.x,
                                                                                mesh.get_bounds().box_extent.y,
                                                                                mesh.get_bounds().box_extent.z)]))

# ---------------------------------------------------------------------------
# 4. Foliage type (step 5 in the docstring)
# ---------------------------------------------------------------------------
if not lib.does_asset_exist(FOLIAGE_PATH):
    lib.duplicate_asset(FOLIAGE_TEMPLATE, FOLIAGE_PATH)
rock = lib.load_asset(FOLIAGE_PATH)
rock.set_editor_property("mesh", mesh)
rock.set_editor_property("density", 4.0)                          # per 10 x 10 m painted: loose clusters
rock.set_editor_property("radius", 120.0)                         # at least 1.2 m apart, so they never merge into blobs
rock.set_editor_property("scaling", unreal.FoliageScaling.UNIFORM)
rock.set_editor_property("scale_x", float_interval(0.8, 6.0))     # 0.4 m pebble .. 3 m boulder from one mesh
rock.set_editor_property("random_yaw", True)
rock.set_editor_property("random_pitch_angle", 20.0)              # tilted, not all sitting the same way up
rock.set_editor_property("align_to_normal", True)
rock.set_editor_property("align_max_angle", 30.0)
rock.set_editor_property("z_offset", float_interval(-20.0, -5.0)) # sunk in a little, so they don't look placed on top
rock.set_editor_property("ground_slope_angle", float_interval(0.0, 50.0))
rock.set_editor_property("cull_distance", int32_interval(30000, 45000))   # fade at 300-450 m (Nanite keeps them cheap)
rock.set_editor_property("cast_shadow", True)
body = rock.get_editor_property("body_instance")
body.set_editor_property("collision_profile_name", "BlockAll")
rock.set_editor_property("body_instance", body)
lib.save_loaded_asset(rock, False)
log("foliage type " + FOLIAGE_PATH)

# ---------------------------------------------------------------------------
# 5. Clean up the empty Fab folder (only leftovers such as redirectors may remain)
# ---------------------------------------------------------------------------
left = [a for a in assets_under(SEARCH_DIR) if class_name(a) != "ObjectRedirector"]
if not left and lib.does_directory_exist(SEARCH_DIR):
    lib.delete_directory(SEARCH_DIR)
    log("removed " + SEARCH_DIR)
elif left:
    log("kept {}: still holds {}".format(SEARCH_DIR, [str(a.asset_name) for a in left]))
log("Done. Foliage Mode: add FT_Rock_Sandstone and paint.")
