"""Sets up the Fab "Mortar Shells" model as the projectile's mesh.

Run inside the open editor: Tools > Execute Python Script. Safe to re-run.

1. Renames the assets in /Game/Art/Weapons/MortarShell (any subfolder, where they are) to our names:
   SM_MortarShell, M_MortarShell_<part> (or MI_), T_MortarShell_<n>. Textures are capped at 1K (a shell is small
   on screen).
2. Logs the mesh's real size. If it is one shell (one long axis), BP_MortarProjectile's ProjectileMesh gets it:
   scaled to SHELL_LENGTH_CM, its long axis turned onto the projectile's forward axis (+X: the shell turns to follow
   its velocity, so the nose leads the arc) and centred on the collision sphere. Only the look changes: collision
   stays the 10 cm sphere the trajectory preview also uses.
   If it looks like several shells side by side, nothing is assigned and the log says so.
"""
import unreal

lib = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
registry = unreal.AssetRegistryHelpers.get_asset_registry()
subobjects = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)

OUT_DIR = "/Game/Art/Weapons/MortarShell"
PROJECTILE = "/Game/MortarSim/Blueprints/BP_MortarProjectile"
SHELL_LENGTH_CM = 70.0      # a real 81-120 mm bomb is 45-70 cm; the long end reads better in flight
NOSE_FLIP = False           # set True and re-run if the shell flies tail-first
MAX_TEXTURE_SIZE = 1024


def log(message):
    unreal.log("[MortarShell] " + message)


def assets_under(folder):
    registry.scan_paths_synchronous([folder], True)
    return registry.get_assets_by_path(folder, recursive=True)


def class_name(asset_data):
    return str(asset_data.asset_class_path.asset_name)


# ---------------------------------------------------------------------------
# 1. Rename in place
# ---------------------------------------------------------------------------
def our_name(name, kind):
    if kind == "StaticMesh":
        return "SM_MortarShell"
    if kind == "Material":
        return name if name.startswith("M_MortarShell_") else "M_MortarShell_" + name
    if kind == "MaterialInstanceConstant":
        return name if name.startswith("MI_MortarShell_") else "MI_MortarShell_" + name
    if kind == "Texture2D":
        return name if name.startswith("T_MortarShell_") else "T_MortarShell_" + name.rsplit("_", 1)[-1]
    return None


renames = []
for asset_data in assets_under(OUT_DIR):
    name, kind = str(asset_data.asset_name), class_name(asset_data)
    new_name = our_name(name, kind)
    if new_name is None:
        if kind != "ObjectRedirector":
            log("left as is: {} ({})".format(asset_data.package_name, kind))
        continue
    if new_name != name:
        renames.append(unreal.AssetRenameData(lib.load_asset(str(asset_data.package_name)), str(asset_data.package_path), new_name))
if renames:
    tools.rename_assets(renames)
log("renamed {} assets".format(len(renames)))

ours = [a for a in assets_under(OUT_DIR) if class_name(a) != "ObjectRedirector"]
meshes = [a for a in ours if class_name(a) == "StaticMesh"]
if len(meshes) != 1:
    raise RuntimeError("[MortarShell] Expected one static mesh under {}, found {}".format(OUT_DIR, [str(m.package_name) for m in meshes]))
MESH_PATH = str(meshes[0].package_name)

capped = 0
for asset_data in [a for a in ours if class_name(a) == "Texture2D"]:
    texture = lib.load_asset(str(asset_data.package_name))
    if max(texture.blueprint_get_size_x(), texture.blueprint_get_size_y()) > MAX_TEXTURE_SIZE:
        texture.set_editor_property("max_texture_size", MAX_TEXTURE_SIZE)
        lib.save_loaded_asset(texture, False)
        capped += 1
log("{} textures, {} capped at {} px".format(len([a for a in ours if class_name(a) == "Texture2D"]), capped, MAX_TEXTURE_SIZE))

# ---------------------------------------------------------------------------
# 2. The mesh on the projectile
# ---------------------------------------------------------------------------
mesh = lib.load_asset(MESH_PATH)
bounds = mesh.get_bounds()
size = bounds.box_extent * 2.0
origin = bounds.origin
materials = mesh.get_editor_property("static_materials")
log("SM_MortarShell: {:.1f} x {:.1f} x {:.1f} cm, {} material slots, {} sections".format(
    size.x, size.y, size.z, len(materials), mesh.get_num_sections(0)))

axes = sorted([("x", size.x), ("y", size.y), ("z", size.z)], key=lambda axis: axis[1], reverse=True)
long_axis, long_size = axes[0]

# Rotations that turn the mesh's long axis onto +X, the projectile's forward. In UE a rotator turns a vector by
# roll, then pitch, then yaw: pitch -90 takes +Z to +X, pitch +90 takes -Z to +X, yaw -90 takes +Y to +X, ...
TO_FORWARD = {
    ("x", False): unreal.Rotator(roll=0.0, pitch=0.0, yaw=0.0),
    ("x", True): unreal.Rotator(roll=0.0, pitch=0.0, yaw=180.0),
    ("y", False): unreal.Rotator(roll=0.0, pitch=0.0, yaw=-90.0),
    ("y", True): unreal.Rotator(roll=0.0, pitch=0.0, yaw=90.0),
    ("z", False): unreal.Rotator(roll=0.0, pitch=-90.0, yaw=0.0),
    ("z", True): unreal.Rotator(roll=0.0, pitch=90.0, yaw=0.0),
}


def find_projectile_mesh(blueprint):
    for handle in subobjects.k2_gather_subobject_data_for_blueprint(blueprint):
        candidate = unreal.SubobjectDataBlueprintFunctionLibrary.get_associated_object(
            unreal.SubobjectDataBlueprintFunctionLibrary.get_data(handle))
        if isinstance(candidate, unreal.StaticMeshComponent) and candidate.get_name().startswith("ProjectileMesh"):
            return candidate
    raise RuntimeError("[MortarShell] ProjectileMesh not found on BP_MortarProjectile")


if long_size < 1.8 * axes[1][1]:
    log("NOT ASSIGNED: no clear long axis ({}), this may be several shells side by side. Send me this log.".format(
        ", ".join("{} {:.1f} cm".format(a, s) for a, s in axes)))
else:
    rotation = TO_FORWARD[(long_axis, NOSE_FLIP)]
    scale = SHELL_LENGTH_CM / long_size
    # Centre the mesh's bounds on the collision sphere: rotate and scale the bounds centre, then move it back to 0.
    centre = unreal.MathLibrary.greater_greater_vector_rotator(origin * scale, rotation)

    projectile = lib.load_asset(PROJECTILE)
    component = find_projectile_mesh(projectile)
    component.set_editor_property("static_mesh", mesh)
    component.set_editor_property("override_materials", [])
    component.set_editor_property("relative_scale3d", unreal.Vector(scale, scale, scale))
    component.set_editor_property("relative_rotation", rotation)
    component.set_editor_property("relative_location", centre * -1.0)
    unreal.BlueprintEditorLibrary.compile_blueprint(projectile)
    lib.save_loaded_asset(projectile, False)
    log("BP_MortarProjectile: long axis {} -> forward, {:.0f} cm long (scale {:.3f}), nose flip {}".format(
        long_axis, SHELL_LENGTH_CM, scale, NOSE_FLIP))
    log("Done. Fire a shell: if it flies tail-first, set NOSE_FLIP = True and run again.")
