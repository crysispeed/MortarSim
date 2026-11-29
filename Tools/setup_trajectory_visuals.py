"""Meshes and materials for the mortar's trajectory preview (dashed line + impact ring).

Run inside the open editor after building the C++: Tools > Execute Python Script. Safe to re-run.

- M_TrajectoryLine: unlit, glowing orange (stands apart from the beige ground and the blue sky). Parameters:
  Color, Glow.
- Both materials are translucent with Responsive AA. The preview is rebuilt on every aim change (its instances are
  cleared and added again, with no motion vectors), and TSR then left a fading ghost of the old line. Responsive AA
  tells TSR not to blend these pixels with older frames; it only works on translucent materials.
- M_ImpactMarker: unlit, translucent ring drawn by the material on a flat plane: a bright ring, a faint fill and a
  centre dot. Parameters: Color, Glow, RingWidth.
- BP_MortarPawn: TrajectoryPreview = the engine cylinder (each dash is one stretched instance) + M_TrajectoryLine,
  ImpactMarker = the engine plane + M_ImpactMarker.
"""
import unreal

lib = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
subobjects = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)

MATERIALS = "/Game/MortarSim/Materials"
MORTAR = "/Game/MortarSim/Blueprints/BP_MortarPawn"
CYLINDER = "/Engine/BasicShapes/Cylinder"
PLANE = "/Engine/BasicShapes/Plane"
ORANGE = unreal.LinearColor(1.0, 0.35, 0.05, 1.0)


def log(message):
    unreal.log("[Trajectory] " + message)


def fresh_material(name):
    path = "{}/{}".format(MATERIALS, name)
    material = lib.load_asset(path) if lib.does_asset_exist(path) else \
        tools.create_asset(name, MATERIALS, unreal.Material, unreal.MaterialFactoryNew())
    mel.delete_all_material_expressions(material)
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    return material


def node(material, expression_class, x, y):
    return mel.create_material_expression(material, expression_class, x, y)


def connect(source, target, target_input):
    if mel.connect_material_expressions(source, "", target, target_input):
        return
    names = [str(n) for n in mel.get_material_expression_input_names(target)]
    raise RuntimeError("[Trajectory] could not connect {} -> {}.{} (pins: {})".format(
        source.get_name(), target.get_name(), target_input, names))


def scalar(material, name, value, x, y):
    parameter = node(material, unreal.MaterialExpressionScalarParameter, x, y)
    parameter.set_editor_property("parameter_name", name)
    parameter.set_editor_property("default_value", value)
    return parameter


def glow_color(material, y):
    """Color parameter x Glow parameter: the emissive colour."""
    color = node(material, unreal.MaterialExpressionVectorParameter, -600, y)
    color.set_editor_property("parameter_name", "Color")
    color.set_editor_property("default_value", ORANGE)
    multiply = node(material, unreal.MaterialExpressionMultiply, -300, y)
    connect(color, multiply, "A")
    connect(scalar(material, "Glow", 4.0, -600, y + 150), multiply, "B")
    return multiply


# ---------------------------------------------------------------------------
# Line
# ---------------------------------------------------------------------------
line = fresh_material("M_TrajectoryLine")
line.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)   # opacity input left at its default, 1
line.set_editor_property("enable_responsive_aa", True)
mel.connect_material_property(glow_color(line, 0), "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
line.set_editor_property("used_with_instanced_static_meshes", True)
mel.recompile_material(line)
lib.save_loaded_asset(line, False)
log("M_TrajectoryLine")

# ---------------------------------------------------------------------------
# Impact ring
# ---------------------------------------------------------------------------
ring = fresh_material("M_ImpactMarker")
ring.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
ring.set_editor_property("enable_responsive_aa", True)
mel.connect_material_property(glow_color(ring, 0), "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

shape = node(ring, unreal.MaterialExpressionCustom, -300, 400)
shape.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT1)
shape.set_editor_property("description", "Impact ring")
shape.set_editor_property("code", """
float d = length(UV - 0.5) * 2.0;                       // 0 at the centre, 1 at the plane's edge
float ringLine = saturate(1.0 - abs(d - 0.85) / RingWidth);
float fill = d < 0.85 ? 0.12 : 0.0;                     // faint inside, so the area reads
float centre = saturate(1.0 - d / 0.08);                // small dot on the exact impact point
return max(max(ringLine, fill), centre);
""")
inputs = []
for input_name in ("UV", "RingWidth"):
    custom_input = unreal.CustomInput()
    custom_input.set_editor_property("input_name", input_name)
    inputs.append(custom_input)
shape.set_editor_property("inputs", inputs)
connect(node(ring, unreal.MaterialExpressionTextureCoordinate, -600, 400), shape, "UV")
connect(scalar(ring, "RingWidth", 0.06, -600, 500), shape, "RingWidth")
mel.connect_material_property(shape, "", unreal.MaterialProperty.MP_OPACITY)
mel.recompile_material(ring)
lib.save_loaded_asset(ring, False)
log("M_ImpactMarker")

# ---------------------------------------------------------------------------
# BP_MortarPawn
# ---------------------------------------------------------------------------
mortar = lib.load_asset(MORTAR)
components = {}
for handle in subobjects.k2_gather_subobject_data_for_blueprint(mortar):
    component = unreal.SubobjectDataBlueprintFunctionLibrary.get_associated_object(
        unreal.SubobjectDataBlueprintFunctionLibrary.get_data(handle))
    if isinstance(component, unreal.StaticMeshComponent):
        components[component.get_name().split("_GEN")[0]] = component

for name, mesh_path, material in (("TrajectoryPreview", CYLINDER, line), ("ImpactMarker", PLANE, ring)):
    component = components.get(name)
    if component is None:
        raise RuntimeError("[Trajectory] {} not found on BP_MortarPawn (build the C++ first). Found: {}".format(
            name, sorted(components)))
    component.set_editor_property("static_mesh", lib.load_asset(mesh_path))
    component.set_editor_property("override_materials", [material])
    log("{}: {} + {}".format(name, mesh_path.rsplit("/", 1)[-1], material.get_name()))
unreal.BlueprintEditorLibrary.compile_blueprint(mortar)
lib.save_loaded_asset(mortar, False)
log("Done. Aim the mortar: dashes along the arc, an orange ring where it lands.")
