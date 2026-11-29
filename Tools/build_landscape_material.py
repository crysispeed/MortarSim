"""
Builds the ground material and puts it on the landscape.

Either inside the open editor (Tools > Execute Python Script, with OpenWorldMap open), or headless with the editor closed:

    UnrealEditor-Cmd.exe MortarSim.uproject -run=pythonscript -script="<full path>\\Tools\\build_landscape_material.py" -unattended -NullRHI

Then resave the landscape's World Partition pieces so they all pick it up:

    UnrealEditor-Cmd.exe MortarSim.uproject /Game/Maps/OpenWorldMap -run=WorldPartitionBuilderCommandlet -Builder=WorldPartitionResaveActorsBuilder -SCCProvider=None -unattended -NullRHI

1. Moves the Fab "Gravel on Soil" textures to /Game/Art/Landscape/GravelOnSoil (T_GravelOnSoil_D / _N / _ORM).
2. M_Landscape_GravelOnSoil: the scan is only 39 cm wide, so it repeats a lot. Three tricks hide that:
   - near tiling (default 60 cm) for detail up close,
   - a larger tiling (default 6 m) blended in with distance, so far ground is not a dense grid,
   - a very large colour variation (default 50 m) so the ground is not uniformly the same tone.
   The sizes are parameters: tune them in MI_Landscape_GravelOnSoil without recompiling.
   Slopes get their own layer, blended by how steep the ground is (the vertex normal), with a ragged edge from the
   large colour variation. Its textures are parameters (SlopeColor / SlopeNormal / SlopeORM, default: the same
   gravel at a coarser tiling with a darker earth tint), so a real rock surface can be swapped in the instance.
   Landscape Grass: LGT_Ground (our WildGrass / TundraGrass meshes) is spawned by the engine around the camera only,
   from a density the material outputs: full on flat ground, thinning on slopes, in patches (a world-space noise),
   and thinner in the game area so small things on the ground stay visible. Nothing is saved in the level.
3. Sets MI_Landscape_GravelOnSoil as the Landscape Material (only if it is not already), puts the game area's
   centre and radius into it, and removes the old hand-painted grass (Landscape Grass replaces it).
"""
import unreal

lib = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()

FAB_DIR = "/Game/Fab/Megascans/Surfaces/Gravel_on_Soil_rmsigwp0"
FAB_TEXTURES = FAB_DIR + "/Medium/rmsigwp0_tier_2/Textures/T_rmsigwp0_2K_"
FAB_MATERIAL = FAB_DIR + "/Medium/rmsigwp0_tier_2/Materials/MI_rmsigwp0"
OUT_DIR = "/Game/Art/Landscape/GravelOnSoil"
MATERIAL_PATH = "/Game/Art/Landscape/M_Landscape_GravelOnSoil"
INSTANCE_PATH = "/Game/Art/Landscape/MI_Landscape_GravelOnSoil"
MAP_PATH = "/Game/Maps/OpenWorldMap"
GRASS_DIR = "/Game/Art/Foliage/Grass"
GRASS_TYPE_PATH = GRASS_DIR + "/LGT_Ground"
GRASS_MESHES = [GRASS_DIR + "/WildGrass/SM_WildGrass_" + v for v in "ABC"] + \
               [GRASS_DIR + "/TundraGrass/SM_TundraGrass_" + v for v in "ABC"]
GRASS_DENSITY_PER_MESH = 3.5     # instances per 10 m2 for each mesh (6 meshes: ~21 per 10 m2 before patches).
                                 # The material's GrassAmount can only lower this (grass maps store 0..1).
GRASS_CULL_CM = (8000, 12000)    # same fade as the old painted grass
GAME_AREA_FOLDERS = ("Gameplay/Stations", "Gameplay/PlayerStarts", "Environment/Trenches")
GAME_AREA_MARGIN_CM = 3000.0
REMOVE_PAINTED_GRASS = True


def log(message):
    unreal.log("[Landscape] " + message)


# ---------------------------------------------------------------------------
# 1. Textures into /Game/Art (the Fab material instance is not used: delete it first so nothing points at the textures)
# ---------------------------------------------------------------------------
if lib.does_asset_exist(FAB_MATERIAL):
    lib.delete_asset(FAB_MATERIAL)

renames = []
for fab_suffix, our_suffix in (("B", "D"), ("N", "N"), ("ORM", "ORM")):
    if lib.does_asset_exist(FAB_TEXTURES + fab_suffix):
        renames.append(unreal.AssetRenameData(lib.load_asset(FAB_TEXTURES + fab_suffix), OUT_DIR, "T_GravelOnSoil_" + our_suffix))
if renames:
    tools.rename_assets(renames)
    log("moved {} textures to {}".format(len(renames), OUT_DIR))

color_texture = lib.load_asset(OUT_DIR + "/T_GravelOnSoil_D")
normal_texture = lib.load_asset(OUT_DIR + "/T_GravelOnSoil_N")
orm_texture = lib.load_asset(OUT_DIR + "/T_GravelOnSoil_ORM")

# ---------------------------------------------------------------------------
# 1b. Landscape Grass Type
# ---------------------------------------------------------------------------
def per_platform(struct_class, value):
    struct = struct_class()
    struct.set_editor_property("default", value)
    return struct


if lib.does_asset_exist(GRASS_TYPE_PATH):
    grass_type = lib.load_asset(GRASS_TYPE_PATH)
else:
    factory_class = getattr(unreal, "LandscapeGrassTypeFactory", None)
    grass_type = tools.create_asset(GRASS_TYPE_PATH.rsplit("/", 1)[1], GRASS_DIR, unreal.LandscapeGrassType,
                                    factory_class() if factory_class else None)
    if grass_type is None:
        raise RuntimeError("[Landscape] could not create " + GRASS_TYPE_PATH)

varieties = []
for mesh_path in GRASS_MESHES:
    variety = unreal.GrassVariety()
    variety.set_editor_property("grass_mesh", lib.load_asset(mesh_path))
    variety.set_editor_property("grass_density", per_platform(unreal.PerPlatformFloat, GRASS_DENSITY_PER_MESH))
    variety.set_editor_property("grass_density_quality", per_platform(unreal.PerQualityLevelFloat, GRASS_DENSITY_PER_MESH))
    variety.set_editor_property("start_cull_distance", per_platform(unreal.PerPlatformInt, GRASS_CULL_CM[0]))
    variety.set_editor_property("start_cull_distance_quality", per_platform(unreal.PerQualityLevelInt, GRASS_CULL_CM[0]))
    variety.set_editor_property("end_cull_distance", per_platform(unreal.PerPlatformInt, GRASS_CULL_CM[1]))
    variety.set_editor_property("end_cull_distance_quality", per_platform(unreal.PerQualityLevelInt, GRASS_CULL_CM[1]))
    variety.set_editor_property("use_grid", True)
    variety.set_editor_property("placement_jitter", 1.0)
    variety.set_editor_property("scaling", unreal.GrassScaling.UNIFORM)
    scale = unreal.FloatInterval()
    scale.min, scale.max = 0.8, 1.3
    variety.set_editor_property("scale_x", scale)
    variety.set_editor_property("random_rotation", True)
    variety.set_editor_property("align_to_surface", True)
    variety.set_editor_property("cast_dynamic_shadow", False)   # grass shadows cost a lot and are barely visible
    varieties.append(variety)
grass_type.set_editor_property("grass_varieties", varieties)
lib.save_loaded_asset(grass_type, False)
log("grass type {} with {} meshes".format(GRASS_TYPE_PATH, len(varieties)))

# ---------------------------------------------------------------------------
# 2. Material
# ---------------------------------------------------------------------------
if lib.does_asset_exist(MATERIAL_PATH):
    material = lib.load_asset(MATERIAL_PATH)
else:
    material = tools.create_asset("M_Landscape_GravelOnSoil", "/Game/Art/Landscape", unreal.Material, unreal.MaterialFactoryNew())
mel.delete_all_material_expressions(material)


def node(expression_class, x, y):
    return mel.create_material_expression(material, expression_class, x, y)


def scalar_parameter(name, value, y):
    parameter = node(unreal.MaterialExpressionScalarParameter, -1800, y)
    parameter.set_editor_property("parameter_name", name)
    parameter.set_editor_property("default_value", value)
    return parameter


def connect(source, source_output, target, target_input):
    if mel.connect_material_expressions(source, source_output, target, target_input):
        return
    # Some pins are renamed at runtime (Noise's "Position" is called after its world-position mode, e.g.
    # "Absolute World Position"): retry with the real pin name that contains the requested one.
    names = [str(n) for n in mel.get_material_expression_input_names(target)]
    matches = [n for n in names if target_input and target_input.lower() in n.lower()]
    if len(matches) == 1 and mel.connect_material_expressions(source, source_output, target, matches[0]):
        return
    raise RuntimeError("[Landscape] could not connect {} -> {}.{} (pins: {})".format(
        source.get_name(), target.get_name(), target_input, names))


def channel_mask(x, y, r=False, g=False, b=False, a=False):
    """Component Mask with every channel set explicitly (a new mask node has R and G ticked by default)."""
    mask = node(unreal.MaterialExpressionComponentMask, x, y)
    for channel, enabled in (("r", r), ("g", g), ("b", b), ("a", a)):
        mask.set_editor_property(channel, enabled)
    return mask


def world_uv(tile_size_parameter, y):
    """World XY (cm) / tile size (cm) = UVs that tile every tile_size cm, the same on every landscape piece."""
    world_position = node(unreal.MaterialExpressionWorldPosition, -1600, y)
    mask = node(unreal.MaterialExpressionComponentMask, -1400, y)
    mask.set_editor_property("r", True)
    mask.set_editor_property("g", True)
    connect(world_position, "", mask, "")
    divide = node(unreal.MaterialExpressionDivide, -1200, y)
    connect(mask, "", divide, "A")
    connect(tile_size_parameter, "", divide, "B")
    return divide


def sample(texture, sampler_type, uvs, x, y):
    texture_sample = node(unreal.MaterialExpressionTextureSample, x, y)
    texture_sample.set_editor_property("texture", texture)
    texture_sample.set_editor_property("sampler_type", sampler_type)
    connect(uvs, "", texture_sample, "UVs")
    return texture_sample


def lerp(a, a_output, b, b_output, alpha, x, y):
    blend = node(unreal.MaterialExpressionLinearInterpolate, x, y)
    connect(a, a_output, blend, "A")
    connect(b, b_output, blend, "B")
    connect(alpha, "", blend, "Alpha")
    return blend


near_tile = scalar_parameter("NearTileSize", 60.0, -600)
far_tile = scalar_parameter("FarTileSize", 600.0, 0)
macro_tile = scalar_parameter("MacroTileSize", 5000.0, 600)
blend_start = scalar_parameter("FarBlendStart", 1000.0, 900)
blend_length = scalar_parameter("FarBlendLength", 3000.0, 1000)
macro_strength = scalar_parameter("MacroVariation", 0.35, 1100)
slope_tile = scalar_parameter("SlopeTileSize", 300.0, 1300)
slope_start = scalar_parameter("SlopeStart", 0.06, 1400)        # 1 - cos(angle): 0.06 is about 20 degrees
slope_softness = scalar_parameter("SlopeSoftness", 0.08, 1500)  # how gradually the slope layer takes over
slope_breakup = scalar_parameter("SlopeEdgeBreakup", 0.12, 1600)
slope_roughness = scalar_parameter("SlopeRoughness", 0.9, 1700)

near_uv = world_uv(near_tile, -600)
far_uv = world_uv(far_tile, 0)
macro_uv = world_uv(macro_tile, 600)
slope_uv = world_uv(slope_tile, 1300)

COLOR = unreal.MaterialSamplerType.SAMPLERTYPE_COLOR
NORMAL = unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL
MASKS = unreal.MaterialSamplerType.SAMPLERTYPE_MASKS

near_color = sample(color_texture, COLOR, near_uv, -900, -800)
near_normal = sample(normal_texture, NORMAL, near_uv, -900, -550)
near_orm = sample(orm_texture, MASKS, near_uv, -900, -300)
far_color = sample(color_texture, COLOR, far_uv, -900, -50)
far_normal = sample(normal_texture, NORMAL, far_uv, -900, 200)
far_orm = sample(orm_texture, MASKS, far_uv, -900, 450)
macro_color = sample(color_texture, COLOR, macro_uv, -900, 700)


def sample_parameter(name, texture, sampler_type, uvs, x, y):
    """Like sample(), but the texture can be swapped in the material instance."""
    texture_sample = node(unreal.MaterialExpressionTextureSampleParameter2D, x, y)
    texture_sample.set_editor_property("parameter_name", name)
    texture_sample.set_editor_property("texture", texture)
    texture_sample.set_editor_property("sampler_type", sampler_type)
    connect(uvs, "", texture_sample, "UVs")
    return texture_sample


slope_color = sample_parameter("SlopeColor", color_texture, COLOR, slope_uv, -900, 1300)
slope_normal = sample_parameter("SlopeNormal", normal_texture, NORMAL, slope_uv, -900, 1550)
slope_orm = sample_parameter("SlopeORM", orm_texture, MASKS, slope_uv, -900, 1800)
slope_tint = node(unreal.MaterialExpressionVectorParameter, -900, 2050)
slope_tint.set_editor_property("parameter_name", "SlopeTint")
slope_tint.set_editor_property("default_value", unreal.LinearColor(0.62, 0.46, 0.36, 1.0))   # darker, redder earth

# Distance blend: 0 up close, 1 from FarBlendStart + FarBlendLength away.
depth = node(unreal.MaterialExpressionPixelDepth, -1600, 900)
subtract = node(unreal.MaterialExpressionSubtract, -1400, 900)
connect(depth, "", subtract, "A")
connect(blend_start, "", subtract, "B")
divide = node(unreal.MaterialExpressionDivide, -1200, 950)
connect(subtract, "", divide, "A")
connect(blend_length, "", divide, "B")
far_alpha = node(unreal.MaterialExpressionSaturate, -1000, 950)
connect(divide, "", far_alpha, "")

# Large colour variation: the texture's own brightness at 50 m scale, centred on 1 so it only shifts the tone.
macro_brightness = node(unreal.MaterialExpressionDesaturation, -650, 700)
connect(macro_color, "RGB", macro_brightness, "")
macro_tint = node(unreal.MaterialExpressionLinearInterpolate, -450, 700)
macro_tint.set_editor_property("const_a", 1.0)
connect(macro_brightness, "", macro_tint, "B")
connect(macro_strength, "", macro_tint, "Alpha")
# Desaturated texture averages ~0.5, so the tint is ~(1 - 0.5 * strength): brighten back by the same amount.
macro_scale = node(unreal.MaterialExpressionDivide, -300, 700)
connect(macro_tint, "", macro_scale, "A")
macro_average = node(unreal.MaterialExpressionLinearInterpolate, -450, 820)
macro_average.set_editor_property("const_a", 1.0)
macro_average.set_editor_property("const_b", 0.5)
connect(macro_strength, "", macro_average, "Alpha")
connect(macro_average, "", macro_scale, "B")

base_color = lerp(near_color, "RGB", far_color, "RGB", far_alpha, -500, -400)
tinted_color = node(unreal.MaterialExpressionMultiply, -150, -400)
connect(base_color, "", tinted_color, "A")
connect(macro_scale, "", tinted_color, "B")

normal = lerp(near_normal, "RGB", far_normal, "RGB", far_alpha, -500, -150)
roughness = lerp(near_orm, "G", far_orm, "G", far_alpha, -500, 100)
occlusion = lerp(near_orm, "R", far_orm, "R", far_alpha, -500, 300)

# Slope mask: 0 on flat ground, 1 on hillsides. Steepness = 1 - normal.z; the large colour variation shifts the
# threshold a little so the edge is ragged instead of a clean contour line.
vertex_normal = node(unreal.MaterialExpressionVertexNormalWS, -1600, 2300)
normal_z = channel_mask(-1400, 2300, b=True)
connect(vertex_normal, "", normal_z, "")
steepness = node(unreal.MaterialExpressionOneMinus, -1200, 2300)
connect(normal_z, "", steepness, "")
macro_brightness_r = channel_mask(-1400, 2450, r=True)   # one channel: keeps the mask scalar
connect(macro_brightness, "", macro_brightness_r, "")
edge_noise = node(unreal.MaterialExpressionSubtract, -1200, 2450)
connect(macro_brightness_r, "", edge_noise, "A")
edge_noise.set_editor_property("const_b", 0.5)
edge_offset = node(unreal.MaterialExpressionMultiply, -1000, 2450)
connect(edge_noise, "", edge_offset, "A")
connect(slope_breakup, "", edge_offset, "B")
ragged_steepness = node(unreal.MaterialExpressionAdd, -850, 2300)
connect(steepness, "", ragged_steepness, "A")
connect(edge_offset, "", ragged_steepness, "B")
above_start = node(unreal.MaterialExpressionSubtract, -700, 2300)
connect(ragged_steepness, "", above_start, "A")
connect(slope_start, "", above_start, "B")
over_softness = node(unreal.MaterialExpressionDivide, -550, 2300)
connect(above_start, "", over_softness, "A")
connect(slope_softness, "", over_softness, "B")
slope_alpha = node(unreal.MaterialExpressionSaturate, -400, 2300)
connect(over_softness, "", slope_alpha, "")

tinted_slope_color = node(unreal.MaterialExpressionMultiply, -500, 1300)
connect(slope_color, "RGB", tinted_slope_color, "A")
connect(slope_tint, "", tinted_slope_color, "B")
macro_slope_color = node(unreal.MaterialExpressionMultiply, -300, 1300)
connect(tinted_slope_color, "", macro_slope_color, "A")
connect(macro_scale, "", macro_slope_color, "B")
slope_rough = node(unreal.MaterialExpressionMultiply, -500, 1800)
connect(slope_orm, "G", slope_rough, "A")
connect(slope_roughness, "", slope_rough, "B")

final_color = lerp(tinted_color, "", macro_slope_color, "", slope_alpha, 0, -400)
final_normal = lerp(normal, "", slope_normal, "RGB", slope_alpha, 0, -150)
final_roughness = lerp(roughness, "", slope_rough, "", slope_alpha, 0, 100)
final_occlusion = lerp(occlusion, "", slope_orm, "R", slope_alpha, 0, 300)

# Landscape Grass density: flat ground only, in patches, thinner inside the game area.
grass_amount = scalar_parameter("GrassAmount", 1.0, 2700)
grass_patch_threshold = scalar_parameter("GrassPatchThreshold", 0.25, 2800)   # 0..1, higher = more bare patches
grass_patch_size = scalar_parameter("GrassPatchSize", 3000.0, 2850)           # cm, size of the grassy / bare patches
game_area_radius = scalar_parameter("GameAreaRadius", 10000.0, 2900)
game_area_grass = scalar_parameter("GameAreaGrass", 0.5, 3000)                # density inside the game area
game_area_center = node(unreal.MaterialExpressionVectorParameter, -1800, 3100)
game_area_center.set_editor_property("parameter_name", "GameAreaCenter")

flat = node(unreal.MaterialExpressionOneMinus, -200, 2300)
connect(slope_alpha, "", flat, "")
# Patches from a world-space noise in 0..1. (Not the ground texture's brightness: sampled in linear space it is
# only ~0.15-0.3, which was below the threshold everywhere, so no grass spawned at all.) The density is only
# evaluated when the engine maps where grass goes, so the noise costs nothing in normal rendering.
patch_position = node(unreal.MaterialExpressionDivide, -1300, 2650)
connect(node(unreal.MaterialExpressionWorldPosition, -1500, 2650), "", patch_position, "A")
connect(grass_patch_size, "", patch_position, "B")
patch_noise = node(unreal.MaterialExpressionNoise, -1150, 2650)
patch_noise.set_editor_property("scale", 1.0)
patch_noise.set_editor_property("levels", 3)
patch_noise.set_editor_property("turbulence", False)
patch_noise.set_editor_property("output_min", 0.0)
patch_noise.set_editor_property("output_max", 1.0)
connect(patch_position, "", patch_noise, "Position")
patch_offset = node(unreal.MaterialExpressionSubtract, -1000, 2700)
connect(patch_noise, "", patch_offset, "A")
connect(grass_patch_threshold, "", patch_offset, "B")
patch_scaled = node(unreal.MaterialExpressionMultiply, -850, 2700)
connect(patch_offset, "", patch_scaled, "A")
patch_scaled.set_editor_property("const_b", 4.0)   # soft edges: full grass 0.25 above the threshold
patch = node(unreal.MaterialExpressionSaturate, -700, 2700)
connect(patch_scaled, "", patch, "")

world_xy = channel_mask(-1400, 3000, r=True, g=True)
connect(node(unreal.MaterialExpressionWorldPosition, -1600, 3000), "", world_xy, "")
center_xy = channel_mask(-1400, 3100, r=True, g=True)
connect(game_area_center, "", center_xy, "")
distance_to_game = node(unreal.MaterialExpressionDistance, -1200, 3050)
connect(world_xy, "", distance_to_game, "A")
connect(center_xy, "", distance_to_game, "B")
outside_by = node(unreal.MaterialExpressionSubtract, -1050, 3050)
connect(distance_to_game, "", outside_by, "A")
connect(game_area_radius, "", outside_by, "B")
outside_fade = node(unreal.MaterialExpressionDivide, -900, 3050)
connect(outside_by, "", outside_fade, "A")
outside_fade.set_editor_property("const_b", 3000.0)   # 30 m blend
outside = node(unreal.MaterialExpressionSaturate, -750, 3050)
connect(outside_fade, "", outside, "")
full_grass = node(unreal.MaterialExpressionConstant, -750, 3150)
full_grass.set_editor_property("r", 1.0)
game_factor = lerp(game_area_grass, "", full_grass, "", outside, -600, 3050)   # GameAreaGrass inside, 1 outside

grass_density = node(unreal.MaterialExpressionMultiply, -400, 2700)
connect(flat, "", grass_density, "A")
connect(patch, "", grass_density, "B")
grass_density_game = node(unreal.MaterialExpressionMultiply, -250, 2750)
connect(grass_density, "", grass_density_game, "A")
connect(game_factor, "", grass_density_game, "B")
grass_density_final = node(unreal.MaterialExpressionMultiply, -100, 2750)
connect(grass_density_game, "", grass_density_final, "A")
connect(grass_amount, "", grass_density_final, "B")

grass_output = node(unreal.MaterialExpressionLandscapeGrassOutput, 200, 2750)
grass_input = unreal.GrassInput()
grass_input.set_editor_property("name", "Ground")
grass_input.set_editor_property("grass_type", grass_type)
grass_output.set_editor_property("grass_types", [grass_input])
connect(grass_density_final, "", grass_output, "Ground")

mel.connect_material_property(final_color, "", unreal.MaterialProperty.MP_BASE_COLOR)
mel.connect_material_property(final_normal, "", unreal.MaterialProperty.MP_NORMAL)
mel.connect_material_property(final_roughness, "", unreal.MaterialProperty.MP_ROUGHNESS)
mel.connect_material_property(final_occlusion, "", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)
material.set_editor_property("used_with_instanced_static_meshes", False)
mel.recompile_material(material)
lib.save_loaded_asset(material, False)
log("built " + MATERIAL_PATH)

if lib.does_asset_exist(INSTANCE_PATH):
    instance = lib.load_asset(INSTANCE_PATH)
else:
    instance = tools.create_asset("MI_Landscape_GravelOnSoil", "/Game/Art/Landscape", unreal.MaterialInstanceConstant,
                                  unreal.MaterialInstanceConstantFactoryNew())
mel.set_material_instance_parent(instance, material)
lib.save_loaded_asset(instance, False)
log("instance " + INSTANCE_PATH)

# ---------------------------------------------------------------------------
# 3. Landscape (the main actor; its World Partition pieces copy it when resaved)
# ---------------------------------------------------------------------------
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
if world is None or world.get_name() != MAP_PATH.split("/")[-1]:
    unreal.EditorLoadingAndSavingUtils.load_map(MAP_PATH)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
changed = False
for landscape in [a for a in actors if a.get_class().get_name() == "Landscape"]:
    current = landscape.get_editor_property("landscape_material")
    if current != instance:
        landscape.set_editor_property("landscape_material", instance)
        changed = True
    log("{} material = {}".format(landscape.get_name(), landscape.get_editor_property("landscape_material").get_path_name()))

# Game area for the grass density: a circle around everything in the game-area folders.
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
game_points = [a.get_actor_location() for a in actors if str(a.get_folder_path()).startswith(GAME_AREA_FOLDERS)]
if game_points:
    cx = sum(p.x for p in game_points) / len(game_points)
    cy = sum(p.y for p in game_points) / len(game_points)
    radius = max(((p.x - cx) ** 2 + (p.y - cy) ** 2) ** 0.5 for p in game_points) + GAME_AREA_MARGIN_CM
    mel.set_material_instance_vector_parameter_value(instance, "GameAreaCenter", unreal.LinearColor(cx, cy, 0.0, 0.0))
    mel.set_material_instance_scalar_parameter_value(instance, "GameAreaRadius", radius)
    mel.update_material_instance(instance)
    lib.save_loaded_asset(instance, False)
    log("game area for grass: centre ({:.0f}, {:.0f}) m, radius {:.0f} m".format(cx / 100, cy / 100, radius / 100))
else:
    log("No game-area actors found: grass is not thinned anywhere.")

# Landscape Grass replaces the hand-painted grass.
if REMOVE_PAINTED_GRASS:
    registry = unreal.AssetRegistryHelpers.get_asset_registry()
    for asset_data in registry.get_assets_by_path(GRASS_DIR, recursive=True):
        if str(asset_data.asset_class_path.asset_name) == "FoliageType_InstancedStaticMesh":
            unreal.InstancedFoliageActor.remove_all_instances(world, lib.load_asset(str(asset_data.package_name)))
    log("removed the hand-painted grass")

if changed:
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    log("Landscape material changed: now run the WorldPartitionResaveActorsBuilder (see the docstring).")
log("Done. Save All to keep the grass removal.")
