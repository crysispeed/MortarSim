"""Raise rolling hills around the play area of OpenWorldMap, keeping the firing area unchanged.

The hills go into their own landscape edit layer, on top of the existing terrain:
edit layers are additive (each stores an offset from the mid value 32768), so the original terrain is never
touched and the layer can be hidden, faded (Alpha) or deleted at any time.

Before running:
 1. World Partition window > select every cell > Load (only loaded landscape regions are written).
 2. Landscape Mode > Edit Layers panel > create a new layer and name it "Hills" (it must be above the base layer).
Then: Tools > Execute Python Script.

How it works:
 1. Finds the mortar and the observer, and adds nothing within a circle around them: the mortar's max range
    + a margin, so every possible impact point and the grass painted there stay exactly as they are.
 2. A small unlit material computes the hill offsets on the GPU (fractal value noise, rising from 0 at the edge
    of the circle to full height further out) and draws them into a float render target, one pixel per
    landscape vertex.
 3. ALandscapeProxy::LandscapeImportHeightmapFromRenderTarget writes that into the "Hills" edit layer.

- One undo step: Ctrl+Z empties the layer again. Nothing is saved: Ctrl+S to keep it.
- Running it again (after tweaking the numbers below) replaces the hills, it never stacks them.
- Performance: a landscape costs the same flat or hilly.
"""
import math
import unreal

PREFIX = "[Hills] "

# --- Tuning (metres) ---------------------------------------------------------------
FLAT_MARGIN_M = 60.0      # extra flat ground beyond the mortar's max range
RAMP_M = 250.0            # distance over which the hills rise from flat to full height
HILL_HEIGHT_M = 70.0      # tallest peaks
HILL_WAVELENGTH_M = 380.0 # size of the biggest hills
SEED = 7.0                # change for a different layout

# Hills across the middle (inside the mortar's range), so it is not a flat plate. Valleys stay at the
# original ground level; peaks reach about half the height of the template's distant mountains.
ROLL_HEIGHT_M = 60.0      # tallest middle peaks
ROLL_WAVELENGTH_M = 300.0 # size of the middle hills
# The game area itself is never touched: nothing is added within GAME_MARGIN_M of the stations, player starts and
# trenches, and the rolling ground fades in over GAME_RAMP_M after that.
GAME_AREA_FOLDERS = ("Gameplay/Stations", "Gameplay/PlayerStarts", "Environment/Trenches")
GAME_MARGIN_M = 30.0
GAME_RAMP_M = 200.0       # long fade-in, so no big hill rises right next to the trenches
HILLS_LAYER_NAME = "Hills"
# Python cannot read the edit layer names, so the index must be set by hand. It is the "Hills" layer's position
# in the Edit Layers panel counted from the BOTTOM, starting at 0. Never guess: a wrong index overwrites
# another layer (the template keeps its terrain shape in its own layers).
HILLS_LAYER_INDEX = 2            # OpenWorldMap: 0 Base Landscape, 1 Flat Middle, 2 Hills
LANDSCAPE_MID_VALUE = 32768.0    # an edit layer pixel at this value adds nothing

GRAVITY_CM = 980.0
MATERIAL_FOLDER = "/Game/MortarSim/Tools"
MATERIAL_NAME = "M_HillsHeightmap_Temp"


def log(message):
    unreal.log(PREFIX + message)


def fail(message):
    raise RuntimeError(PREFIX + message)


world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()

# --- Landscape ------------------------------------------------------------------------
landscape = next((a for a in actors if isinstance(a, unreal.Landscape)), None)
proxies = [a for a in actors if isinstance(a, unreal.LandscapeStreamingProxy)]
if landscape is None or not proxies:
    fail("No landscape (or no loaded landscape regions) found.")

scale = landscape.get_actor_scale3d()
min_x = min_y = float("inf")
max_x = max_y = float("-inf")
for proxy in proxies:
    origin, extent = proxy.get_actor_bounds(False)
    min_x, min_y = min(min_x, origin.x - extent.x), min(min_y, origin.y - extent.y)
    max_x, max_y = max(max_x, origin.x + extent.x), max(max_y, origin.y + extent.y)

vertices_x = int(round((max_x - min_x) / scale.x)) + 1
vertices_y = int(round((max_y - min_y) / scale.y)) + 1
log("Landscape: {} loaded regions, {:.0f} x {:.0f} m, {} x {} vertices, scale {}".format(
    len(proxies), (max_x - min_x) / 100, (max_y - min_y) / 100, vertices_x, vertices_y, scale))

# --- Which edit layer? -------------------------------------------------------------------
layer_index = None
try:
    for index, layer in enumerate(landscape.get_editor_property("landscape_edit_layers")):
        name = str(layer.get_editor_property("edit_layer").get_editor_property("layer_name"))
        log("Edit layer {}: {}".format(index, name))
        if name == HILLS_LAYER_NAME:
            layer_index = index
except Exception as error:
    log("Cannot read the edit layer names from Python ({}).".format(error))
if layer_index is None:
    if HILLS_LAYER_INDEX is None:
        fail("Set HILLS_LAYER_INDEX at the top of the script to the '{}' layer's position in the Edit Layers panel "
             "(counted from the bottom, starting at 0).".format(HILLS_LAYER_NAME))
    layer_index = HILLS_LAYER_INDEX
    log("Writing into edit layer index {}: it must be the empty '{}' layer.".format(layer_index, HILLS_LAYER_NAME))

# Landscape height offset: (raw - 32768) / 128 * scale Z
raw_per_cm = 128.0 / scale.z
base_raw = LANDSCAPE_MID_VALUE

# --- Flat area: around the stations -----------------------------------------------------
stations = [a for a in actors if a.get_class().get_name() in ("BP_MortarPawn_C", "BP_ForwardObserverPawn_C")]
mortar = next((a for a in stations if a.get_class().get_name() == "BP_MortarPawn_C"), None)
if mortar is None:
    fail("No BP_MortarPawn placed in the level.")

try:
    max_speed = mortar.get_editor_property("max_launch_speed")
except Exception:
    max_speed = 8000.0
max_range_cm = max_speed * max_speed / GRAVITY_CM   # 45 deg, flat ground
flat_radius_cm = max_range_cm + FLAT_MARGIN_M * 100.0

centres = [a.get_actor_location() for a in stations]
for station in stations:
    log("{} at ({:.0f}, {:.0f}) m".format(station.get_actor_label(), station.get_actor_location().x / 100, station.get_actor_location().y / 100))
log("Mortar max range {:.0f} m -> flat within {:.0f} m of each station, hills reach full height at {:.0f} m".format(
    max_range_cm / 100, flat_radius_cm / 100, (flat_radius_cm + RAMP_M * 100) / 100))

# The game area: everything placed in the game-area folders.
game_points = [a.get_actor_location() for a in actors
               if str(a.get_folder_path()).startswith(GAME_AREA_FOLDERS)]
if not game_points:
    fail("No actors found in the game-area folders {}.".format(GAME_AREA_FOLDERS))
log("Game area: {} actors, left untouched within {:.0f} m of each, middle hills at full height from {:.0f} m".format(
    len(game_points), GAME_MARGIN_M, GAME_MARGIN_M + GAME_RAMP_M))

# Everything placed out in the future hills would end up buried or floating.
for actor in actors:
    if isinstance(actor, (unreal.Landscape, unreal.LandscapeStreamingProxy)) or actor.get_actor_label().startswith("WorldDataLayers"):
        continue
    location = actor.get_actor_location()
    if location.is_zero():
        continue
    nearest = min(math.hypot(location.x - c.x, location.y - c.y) for c in centres)
    if nearest > flat_radius_cm and min_x <= location.x <= max_x and min_y <= location.y <= max_y:
        log("NOTE: '{}' is in the hill area ({:.0f} m out): check it after".format(actor.get_actor_label(), nearest / 100))

# --- Height material ---------------------------------------------------------------------
def distance_code(variable, points):
    return "\n".join("{0} = min({0}, distance(p, float2({1:.1f}, {2:.1f})));".format(variable, c.x, c.y) for c in points)


def fbm_code(result, wavelength_cm, seed, octaves):
    """HLSL for fractal value noise in 0..1 (the Custom node cannot declare functions, so it is inlined)."""
    return """
float {r} = 0.0;
{{
    float amplitude = 1.0;
    float total = 0.0;
    float2 q = p / {wavelength:.1f} + {seed:.3f};
    for (int i = 0; i < {octaves}; i++)
    {{
        float2 cell = floor(q);
        float2 f = frac(q);
        float2 u = f * f * (3.0 - 2.0 * f);
        float a = frac(sin(dot(cell,                float2(127.1, 311.7))) * 43758.5453);
        float b = frac(sin(dot(cell + float2(1, 0), float2(127.1, 311.7))) * 43758.5453);
        float c = frac(sin(dot(cell + float2(0, 1), float2(127.1, 311.7))) * 43758.5453);
        float e = frac(sin(dot(cell + float2(1, 1), float2(127.1, 311.7))) * 43758.5453);
        {r} += lerp(lerp(a, b, u.x), lerp(c, e, u.x), u.y) * amplitude;
        total += amplitude;
        amplitude *= 0.45;
        q = q * 2.03 + 19.19;
    }}
    {r} /= total;
}}""".format(r=result, wavelength=wavelength_cm, seed=seed, octaves=octaves)


hlsl = """
float2 p = float2({min_x:.1f}, {min_y:.1f}) + (UV * float2({vx}, {vy}) - 0.5) * float2({sx:.4f}, {sy:.4f});

// Big hills: outside the mortar's range only.
float stationDistance = 1e20;
{station_distances}
float hillMask = smoothstep({flat:.1f}, {flat:.1f} + {ramp:.1f}, stationDistance);

// Rolling ground: everywhere except the game area.
float gameDistance = 1e20;
{game_distances}
float rollMask = smoothstep({game_margin:.1f}, {game_margin:.1f} + {game_ramp:.1f}, gameDistance);
{hill_noise}
{roll_noise}
hills = smoothstep(0.15, 0.95, hills);   // broad valleys, rounded tops
roll = smoothstep(0.3, 0.9, roll);       // flat valleys at the original ground, rounded hills between them

float heightCm = hillMask * (0.15 + 0.85 * hills) * {height:.1f}
               + rollMask * roll * {roll_height:.1f};

// 16-bit height split into bytes (high in R, low in G): the material output is capped at 1.0 when drawn,
// so the import reads it back with InImportHeightFromRGChannel.
float raw = round(clamp({base:.3f} + heightCm * {rawPerCm:.6f}, 0.0, 65535.0));
float high = floor(raw / 256.0);
float low = raw - high * 256.0;
return float3(high / 255.0, low / 255.0, 0.0);
""".format(min_x=min_x, min_y=min_y, vx=vertices_x, vy=vertices_y, sx=scale.x, sy=scale.y,
           station_distances=distance_code("stationDistance", centres),
           game_distances=distance_code("gameDistance", game_points),
           flat=flat_radius_cm, ramp=RAMP_M * 100,
           game_margin=GAME_MARGIN_M * 100, game_ramp=GAME_RAMP_M * 100,
           hill_noise=fbm_code("hills", HILL_WAVELENGTH_M * 100, SEED, 5),
           roll_noise=fbm_code("roll", ROLL_WAVELENGTH_M * 100, SEED + 31.7, 4),
           height=HILL_HEIGHT_M * 100, roll_height=ROLL_HEIGHT_M * 100, base=base_raw, rawPerCm=raw_per_cm)

asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
editing = unreal.MaterialEditingLibrary
material_path = MATERIAL_FOLDER + "/" + MATERIAL_NAME
if unreal.EditorAssetLibrary.does_asset_exist(material_path):
    unreal.EditorAssetLibrary.delete_asset(material_path)
material = asset_tools.create_asset(MATERIAL_NAME, MATERIAL_FOLDER, unreal.Material, unreal.MaterialFactoryNew())
material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)

uv = editing.create_material_expression(material, unreal.MaterialExpressionTextureCoordinate, -700, 0)
custom = editing.create_material_expression(material, unreal.MaterialExpressionCustom, -400, 0)
custom.set_editor_property("code", hlsl)
custom.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
custom.set_editor_property("description", "Hill heightmap")
custom_input = unreal.CustomInput()
custom_input.set_editor_property("input_name", "UV")
custom.set_editor_property("inputs", [custom_input])
editing.connect_material_expressions(uv, "", custom, "UV")
editing.connect_material_property(custom, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
editing.recompile_material(material)

# --- Render and import -------------------------------------------------------------------
# The material's shaders compile asynchronously, so wait on the editor tick until the render target shows the
# expected ground height at the mortar (the flat centre). That check also guards the landscape from bad data.
render_target = unreal.RenderingLibrary.create_render_target2d(
    world, vertices_x, vertices_y, unreal.TextureRenderTargetFormat.RTF_RGBA32F, unreal.LinearColor(0, 0, 0, 1), False)
mortar_u = (mortar.get_actor_location().x - min_x) / (max_x - min_x)
mortar_v = (mortar.get_actor_location().y - min_y) / (max_y - min_y)
state = {"waited": 0.0, "next_try": 0.0, "handle": None}
TIMEOUT_S = 120.0


def finish(message):
    unreal.unregister_slate_post_tick_callback(state["handle"])
    unreal.EditorAssetLibrary.delete_asset(material_path)
    log(message)


def try_import(delta_seconds):
    state["waited"] += delta_seconds
    if state["waited"] < state["next_try"]:
        return
    state["next_try"] = state["waited"] + 0.5

    unreal.RenderingLibrary.draw_material_to_render_target(world, render_target, material)
    pixel = unreal.RenderingLibrary.read_render_target_raw_uv(world, render_target, mortar_u, mortar_v)
    value = round(pixel.r * 255.0) * 256 + round(pixel.g * 255.0)
    if abs(value - base_raw) > 1.0:
        if state["waited"] > TIMEOUT_S:
            finish("Gave up: render target shows {} at the mortar (r {:.4f}, g {:.4f}), expected {:.0f}. Landscape NOT changed.".format(
                value, pixel.r, pixel.g, base_raw))
        return

    log("Material ready after {:.1f} s (value at the mortar {}, expected {:.0f}).".format(state["waited"], value, base_raw))
    if landscape.landscape_import_heightmap_from_render_target(render_target, True, layer_index):
        finish("Hills written into edit layer {}.".format(layer_index) + " Fly around, Ctrl+Z to revert, Ctrl+S to keep. "
               "Then Build > Build HLODs so the far hills show in game.")
    else:
        finish("Import failed: see the Message Log (Blueprint). Landscape NOT changed.")


log("Compiling the height material, the landscape updates in a few seconds...")
state["handle"] = unreal.register_slate_post_tick_callback(try_import)
