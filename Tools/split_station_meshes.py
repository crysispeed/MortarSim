"""
Splits the two one-piece station models so their parts can move separately (run headless, editor closed):

    UnrealEditor-Cmd.exe MortarSim.uproject -run=pythonscript -script="<full path>\\Tools\\split_station_meshes.py" -unattended -NullRHI

- SM_Mortar_Source         -> SM_Mortar_Base (turns left/right)          + SM_Mortar_Barrel (also tilts with the pitch)
- SM_ObserverCamera_Source -> SM_ObserverCamera_Tripod (never moves)     + SM_ObserverCamera_Body (pans and tilts with the view)

The new meshes keep the original coordinates, so the Blueprint transforms below line them up exactly where the
one-piece model was. Needs the Geometry Script plugin (editor only).
The source assets are not changed.

WARNING: re-running this overwrites SM_Mortar_Base and SM_ObserverCamera_Tripod, including the simple collision
added to them by hand in the Static Mesh editor (what makes the stations solid). Add it again afterwards.
"""
import unreal

lib = unreal.EditorAssetLibrary
math = unreal.MathLibrary
Q = unreal.GeometryScript_MeshQueries
MORTAR_DIR = "/Game/Art/Weapons/Mortar"
CAMERA_DIR = "/Game/Art/Optics/ObserverCamera"

MORTAR_SOURCE = "/Game/Art/Weapons/Mortar/SM_Mortar_Source"
CAMERA_SOURCE = "/Game/Art/Optics/ObserverCamera/SM_ObserverCamera_Source"
BP_MORTAR = "/Game/MortarSim/Blueprints/BP_MortarPawn"
BP_OBSERVER = "/Game/MortarSim/Blueprints/BP_ForwardObserverPawn"

# Mortar (asset space: barrel along +Y, its axis at X=0, Z~90). The barrel is everything in front of the gun
# shield (Y >= 75) that stays close to the barrel axis. Measured with a probe of the mesh's loose parts.
BARREL_MIN_Y = 75.0
BARREL_MIN_Z = 55.0
BARREL_MAX_ABS_X = 16.0

# Camera (asset space, before the Blueprint's scale). Each material is one part of the model.
# Top of the tripod's centre column: the head pans and tilts around this point.
TRIPOD_HEAD_POINT = unreal.Vector(21.0, 6.0, 93.0)
# A part that ends below this height belongs to the tripod (legs, column); anything reaching higher is the camera/head.
TRIPOD_MAX_Z = TRIPOD_HEAD_POINT.z + 5.0


def log(message):
    unreal.log("[SplitMeshes] " + message)


def load_dynamic_mesh(static_mesh):
    mesh = unreal.DynamicMesh()
    lod = unreal.GeometryScriptMeshReadLOD()
    lod.lod_type = unreal.GeometryScriptLODType.SOURCE_MODEL
    unreal.GeometryScript_AssetUtils.copy_mesh_from_static_mesh(static_mesh, mesh, unreal.GeometryScriptCopyMeshFromAssetOptions(), lod)
    return mesh


def merge(parts):
    merged = unreal.DynamicMesh()
    for part in parts:
        unreal.GeometryScript_MeshEdits.append_mesh(merged, part, unreal.Transform())
    return merged


def save_static_mesh(dynamic_mesh, path, source_mesh, with_collision):
    name = path.rsplit("/", 1)[-1]
    if lib.does_asset_exist(path):
        lib.delete_asset(path)
    options = unreal.GeometryScriptCreateNewStaticMeshAssetOptions()
    options.enable_recompute_normals = False
    options.enable_recompute_tangents = False
    options.enable_collision = with_collision
    result = unreal.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(dynamic_mesh, path, options)
    static_mesh = result[0] if isinstance(result, tuple) else result

    # Write the geometry again with the source's material list. Each triangle's material ID is its slot index
    # in the source, so this keeps every part on its own material (creating the asset alone renumbers the slots).
    source_slots = source_mesh.get_editor_property("static_materials")
    write_options = unreal.GeometryScriptCopyMeshToAssetOptions()
    write_options.replace_materials = True
    write_options.new_materials = [slot.material_interface for slot in source_slots]
    write_options.new_material_slot_names = [slot.material_slot_name for slot in source_slots]
    unreal.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(dynamic_mesh, static_mesh, write_options, unreal.GeometryScriptMeshWriteLOD())

    lib.save_loaded_asset(static_mesh)
    log("{}: {} triangles".format(name, Q.get_num_triangle_i_ds(dynamic_mesh)))
    return static_mesh


def material_bounds(static_mesh):
    """Material ID -> bounding box of its triangles, as read back from an asset."""
    result = unreal.GeometryScript_MeshDecomposition.split_mesh_by_material_i_ds(load_dynamic_mesh(static_mesh), unreal.DynamicMeshPool())
    bounds = {}
    for part, material_id in zip(result[-2], result[-1]):
        if Q.get_num_triangle_i_ds(part) > 0:
            bounds[material_id] = Q.get_mesh_bounding_box(part)
    return bounds


def check_materials(source_mesh, split_meshes):
    """Every material of every split mesh must cover the same triangles as in the source."""
    expected = material_bounds(source_mesh)
    mismatches = 0
    for split_mesh in split_meshes:
        for material_id, box in material_bounds(split_mesh).items():
            original = expected.get(material_id)
            if original is None or (box.min - original.min).length() > 0.5 or (box.max - original.max).length() > 0.5:
                mismatches += 1
                log("MATERIAL MISMATCH {} slot {}".format(split_mesh.get_name(), material_id))
    log("material check for {}: {}".format(source_mesh.get_name(), "OK" if mismatches == 0 else "{} mismatches".format(mismatches)))


def find_component(blueprint, name):
    subsystem = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    for handle in subsystem.k2_gather_subobject_data_for_blueprint(blueprint):
        component = unreal.SubobjectDataBlueprintFunctionLibrary.get_associated_object(unreal.SubobjectDataBlueprintFunctionLibrary.get_data(handle))
        if isinstance(component, unreal.ActorComponent) and component.get_name().split("_GEN_VARIABLE")[0] == name:
            return component
    raise RuntimeError("{} has no component {} (rebuild the C++ first)".format(blueprint.get_name(), name))


def relative_transform(component):
    return unreal.Transform(component.get_editor_property("relative_location"),
                            component.get_editor_property("relative_rotation"),
                            component.get_editor_property("relative_scale3d"))


def set_relative_transform(component, transform):
    component.set_editor_property("relative_location", transform.translation)
    component.set_editor_property("relative_rotation", transform.rotation.rotator())
    component.set_editor_property("relative_scale3d", transform.scale3d)


# ---------------------------------------------------------------------------
# Mortar: base + barrel
# ---------------------------------------------------------------------------

mortar_source = lib.load_asset(MORTAR_SOURCE)
parts = unreal.GeometryScript_MeshDecomposition.split_mesh_by_components(load_dynamic_mesh(mortar_source), unreal.DynamicMeshPool())[-1]
barrel_parts, base_parts = [], []
for part in parts:
    box = Q.get_mesh_bounding_box(part)
    is_barrel = (box.min.y >= BARREL_MIN_Y and box.min.z >= BARREL_MIN_Z
                 and max(abs(box.min.x), abs(box.max.x)) <= BARREL_MAX_ABS_X)
    (barrel_parts if is_barrel else base_parts).append(part)
log("mortar: {} loose parts -> {} barrel, {} base".format(len(parts), len(barrel_parts), len(base_parts)))

mortar_base = save_static_mesh(merge(base_parts), MORTAR_DIR + "/SM_Mortar_Base", mortar_source, with_collision=True)
mortar_barrel = save_static_mesh(merge(barrel_parts), MORTAR_DIR + "/SM_Mortar_Barrel", mortar_source, with_collision=False)
check_materials(mortar_source, (mortar_base, mortar_barrel))

bp_mortar = lib.load_asset(BP_MORTAR)
mortar_mesh = find_component(bp_mortar, "MortarMesh")
barrel_mesh = find_component(bp_mortar, "BarrelMesh")
pitch_pivot = find_component(bp_mortar, "PitchPivot")
mortar_mesh.set_editor_property("static_mesh", mortar_base)
barrel_mesh.set_editor_property("static_mesh", mortar_barrel)
# At pitch 0 the barrel must sit exactly where it was in the one-piece model:
# Barrel (relative to PitchPivot) = MortarMesh (relative to YawPivot) seen from PitchPivot.
barrel_transform = math.compose_transforms(relative_transform(mortar_mesh), math.invert_transform(relative_transform(pitch_pivot)))
set_relative_transform(barrel_mesh, barrel_transform)
lib.save_loaded_asset(bp_mortar)
log("BarrelMesh relative location={} rotation={}".format(barrel_transform.translation, barrel_transform.rotation.rotator()))

# ---------------------------------------------------------------------------
# Observer: tripod + camera body
# ---------------------------------------------------------------------------

camera_source = lib.load_asset(CAMERA_SOURCE)
result = unreal.GeometryScript_MeshDecomposition.split_mesh_by_material_i_ds(load_dynamic_mesh(camera_source), unreal.DynamicMeshPool())
material_meshes, material_ids = result[-2], result[-1]
tripod_parts, camera_parts = [], []
for part, material_id in zip(material_meshes, material_ids):
    if Q.get_num_triangle_i_ds(part) == 0:
        continue
    box = Q.get_mesh_bounding_box(part)
    is_tripod = box.max.z <= TRIPOD_MAX_Z
    (tripod_parts if is_tripod else camera_parts).append(part)
    log("camera material {:2d}: z [{:.0f}, {:.0f}] -> {}".format(material_id, box.min.z, box.max.z, "tripod" if is_tripod else "camera"))

observer_tripod = save_static_mesh(merge(tripod_parts), CAMERA_DIR + "/SM_ObserverCamera_Tripod", camera_source, with_collision=False)
observer_camera = save_static_mesh(merge(camera_parts), CAMERA_DIR + "/SM_ObserverCamera_Body", camera_source, with_collision=False)
check_materials(camera_source, (observer_tripod, observer_camera))

bp_observer = lib.load_asset(BP_OBSERVER)
tripod_mesh = find_component(bp_observer, "TripodMesh")
optics_mesh = find_component(bp_observer, "OpticsMesh")
head_pivot = find_component(bp_observer, "OpticsHeadPivot")

# The one-piece model's placement: from OpticsMesh the first time, from TripodMesh on a re-run.
placed = tripod_mesh if tripod_mesh.get_editor_property("static_mesh") else optics_mesh
# Copies, not references: OpticsMesh's own location is overwritten below.
location = placed.get_editor_property("relative_location")
scale = placed.get_editor_property("relative_scale3d")
model_location = unreal.Vector(location.x, location.y, location.z)
model_scale = unreal.Vector(scale.x, scale.y, scale.z)
head_offset = unreal.Vector(TRIPOD_HEAD_POINT.x * model_scale.x, TRIPOD_HEAD_POINT.y * model_scale.y, TRIPOD_HEAD_POINT.z * model_scale.z)

tripod_mesh.set_editor_property("static_mesh", observer_tripod)
tripod_mesh.set_editor_property("relative_location", model_location)
tripod_mesh.set_editor_property("relative_scale3d", model_scale)

head_pivot.set_editor_property("relative_location", model_location + head_offset)

optics_mesh.set_editor_property("static_mesh", observer_camera)
optics_mesh.set_editor_property("relative_location", unreal.Vector(-head_offset.x, -head_offset.y, -head_offset.z))
optics_mesh.set_editor_property("relative_scale3d", model_scale)
lib.save_loaded_asset(bp_observer)
log("OpticsHeadPivot at {}".format(model_location + head_offset))

log("Done.")
