"""Sets up the Megascans "Dead Shrubs" (8 variants) for scattering.

Run inside the open editor after adding it from Fab and saving (Save All): Tools > Execute Python Script.
Safe to re-run.

1. Moves it out of /Game/Fab into /Game/Art/Foliage/Shrubs/DeadShrubs with our names:
   SM_DeadShrub_A..H, FT_DeadShrub_A..H, MI_DeadShrub(_Billboard), T_DeadShrub_<map>.
2. Reparents the materials to our project copies of Fab's foliage masters (M_Grass_Foliage / M_Grass_Billboard,
   made for the grass): they carry "Used with Instanced Static Meshes", which Fab's plugin masters cannot save.
3. Foliage type settings: shadows on, no collision (shells and the observer's trace go through a dry bush),
   fade at 200-300 m (the meshes end in a billboard LOD, so distant ones are cheap).
4. Deletes Fab's extra BP_GlobalFoliageActor (the project already has one) and the empty Fab folder.
"""
import unreal

lib = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
registry = unreal.AssetRegistryHelpers.get_asset_registry()

SEARCH_DIR = "/Game/Fab"
KEYWORD = "dead_shrubs"
OUT_DIR = "/Game/Art/Foliage/Shrubs/DeadShrubs"
NAME = "DeadShrub"
MASTER_COPIES = {   # Fab master -> our project copy with the instanced-mesh flag
    "M_MS_Foliage": "/Game/Art/Foliage/Grass/Materials/M_Grass_Foliage",
    "M_MS_Billboard": "/Game/Art/Foliage/Grass/Materials/M_Grass_Billboard",
}
TEXTURE_MAPS = {"B": "D", "Billboard_B-O": "Billboard_DO", "Billboard_N-T": "Billboard_NT"}


def log(message):
    unreal.log("[Shrubs] " + message)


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


def new_name(asset_name, asset_class):
    """SM_vdknafgha_VarA -> SM_DeadShrub_A, T_vdknafgha_1K_Billboard_B-O -> T_DeadShrub_Billboard_DO, ..."""
    if asset_class in ("StaticMesh", "FoliageType_InstancedStaticMesh"):
        prefix = "SM" if asset_class == "StaticMesh" else "FT"
        return "{}_{}_{}".format(prefix, NAME, asset_name.rsplit("Var", 1)[-1])
    if asset_class == "MaterialInstanceConstant":
        return "MI_{}{}".format(NAME, "_Billboard" if asset_name.endswith("_Billboard") else "")
    if asset_class == "Texture2D":
        map_name = asset_name.split("_1K_", 1)[-1] if "_1K_" in asset_name else asset_name.rsplit("_", 1)[-1]
        return "T_{}_{}".format(NAME, TEXTURE_MAPS.get(map_name, map_name))
    return None


# ---------------------------------------------------------------------------
# 1. Move and rename
# ---------------------------------------------------------------------------
fab_assets = [a for a in assets_under(SEARCH_DIR) if KEYWORD in str(a.package_name).lower()]
if fab_assets:
    renames = []
    for asset_data in fab_assets:
        name = new_name(str(asset_data.asset_name), class_name(asset_data))
        if name is None:
            log("left in place: {} ({})".format(asset_data.package_name, class_name(asset_data)))
            continue
        renames.append(unreal.AssetRenameData(lib.load_asset(str(asset_data.package_name)), OUT_DIR, name))
    tools.rename_assets(renames)
    for rename in renames:
        log("moved " + str(rename.get_editor_property("new_name")))
elif lib.does_directory_exist(OUT_DIR):
    log("already moved to " + OUT_DIR)
else:
    raise RuntimeError("[Shrubs] Nothing matching '{}' under {}. Add Dead Shrubs from Fab, then Save All.".format(KEYWORD, SEARCH_DIR))

ours = assets_under(OUT_DIR)

# ---------------------------------------------------------------------------
# 2. Materials onto our foliage masters
# ---------------------------------------------------------------------------
for asset_data in [a for a in ours if class_name(a) == "MaterialInstanceConstant"]:
    instance = lib.load_asset(str(asset_data.package_name))
    parent = instance.get_editor_property("parent")
    target = MASTER_COPIES.get(parent.get_name()) if parent else None
    if target and parent.get_path_name().split(".")[0] != target:
        mel.set_material_instance_parent(instance, lib.load_asset(target))
        lib.save_loaded_asset(instance, False)
        log("{} -> {}".format(asset_data.asset_name, target))
    else:
        log("{} parent {}".format(asset_data.asset_name, parent.get_path_name() if parent else None))

# ---------------------------------------------------------------------------
# 3. Foliage types and meshes
# ---------------------------------------------------------------------------
for asset_data in [a for a in ours if class_name(a) == "FoliageType_InstancedStaticMesh"]:
    foliage_type = lib.load_asset(str(asset_data.package_name))
    foliage_type.set_editor_property("cull_distance", int32_interval(20000, 30000))
    foliage_type.set_editor_property("cast_shadow", True)
    body = foliage_type.get_editor_property("body_instance")
    body.set_editor_property("collision_profile_name", "NoCollision")
    foliage_type.set_editor_property("body_instance", body)
    lib.save_loaded_asset(foliage_type, False)
for asset_data in [a for a in ours if class_name(a) == "StaticMesh"]:
    mesh = lib.load_asset(str(asset_data.package_name))
    extent = mesh.get_bounds().box_extent
    log("{}: {:.0f} x {:.0f} x {:.0f} cm, Nanite {}".format(asset_data.asset_name, extent.x * 2, extent.y * 2, extent.z * 2,
                                                            mesh.get_editor_property("nanite_settings").get_editor_property("enabled")))
log("{} foliage types set up".format(len([a for a in ours if class_name(a) == "FoliageType_InstancedStaticMesh"])))

# ---------------------------------------------------------------------------
# 4. Clean up Fab leftovers
# ---------------------------------------------------------------------------
for asset_data in assets_under(SEARCH_DIR):
    if str(asset_data.asset_name) == "BP_GlobalFoliageActor":
        referencers = [r for r in (registry.get_referencers(asset_data.package_name, unreal.AssetRegistryDependencyOptions(
            include_hard_package_references=True, include_soft_package_references=True)) or [])
            if str(r) != str(asset_data.package_name)]
        if referencers:
            log("kept {}: used by {}".format(asset_data.package_name, referencers))
        else:
            lib.delete_asset(str(asset_data.package_name))
            log("deleted the extra " + str(asset_data.package_name))
left = [a for a in assets_under(SEARCH_DIR) if class_name(a) != "ObjectRedirector"]
if not left and lib.does_directory_exist(SEARCH_DIR):
    lib.delete_directory(SEARCH_DIR)
    log("removed " + SEARCH_DIR)
elif left:
    log("kept {}: still holds {}".format(SEARCH_DIR, [str(a.asset_name) for a in left]))
log("Done. Next: scatter_props.py")
