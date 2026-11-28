"""
MortarSim - one-time editor asset setup.

Run inside the Unreal Editor:  Tools -> Execute Python Script... -> pick this file.
Safe to run again: existing assets are reused, their defaults are re-applied.

Creates under /Game/MortarSim:
  Input/Actions   IA_Interact, IA_ExitStation, IA_MortarRotate, IA_Fire, IA_ObserverLook, IA_Zoom, IA_MarkTarget, IA_ClearTarget
  Input           IMC_Character, IMC_Mortar, IMC_ForwardObserver
  Abilities       GE_MortarFireCooldown, GE_MarkTargetCooldown, GA_MortarFire, GA_MarkTarget
  Blueprints      BP_MortarSimGameMode, BP_MortarSimHUD, BP_MortarSimCharacter, BP_MortarPawn,
                  BP_ForwardObserverPawn, BP_MortarProjectile, BP_TargetMarker, BP_MortarSimGameState

  Materials       M_TrajectoryDot, M_TargetMarker, M_BinocularMask
It also assigns the meshes/materials on the Blueprint components and sets the cooldown durations + tags.

Can also run headless (editor closed):
  UnrealEditor-Cmd.exe MortarSim.uproject -run=pythonscript -script="<path to this file>" -unattended -NullRHI

Only the widget layouts, the HUD table and placing actors in the level stay manual (see SETUP_CHECKLIST.md).
"""

import unreal

ROOT = "/Game/MortarSim"
INPUT_DIR = ROOT + "/Input"
ACTIONS_DIR = INPUT_DIR + "/Actions"
ABILITIES_DIR = ROOT + "/Abilities"
BLUEPRINTS_DIR = ROOT + "/Blueprints"
MATERIALS_DIR = ROOT + "/Materials"

MORTAR_MESH = "/Game/Art/Weapons/Mortar/SM_Mortar_Base"
OPTICS_MESH = "/Game/Art/Optics/ObserverCamera/SM_ObserverCamera_Body"
CYLINDER_MESH = "/Game/LevelPrototyping/Meshes/SM_Cylinder"
SPHERE_MESH = "/Engine/BasicShapes/Sphere"
TEMPLATE_CHARACTER = "/Game/FirstPerson/Blueprints/BP_FirstPersonCharacter"

asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
asset_library = unreal.EditorAssetLibrary


def log(message):
    unreal.log("[MortarSim setup] " + message)


# ---------------------------------------------------------------------------
# Generic helpers
# ---------------------------------------------------------------------------

def load_or_create(name, folder, asset_class, factory):
    path = folder + "/" + name
    if asset_library.does_asset_exist(path):
        return asset_library.load_asset(path)
    log("Creating " + path)
    asset = asset_tools.create_asset(name, folder, asset_class, factory)
    # Save right away: an unsaved asset referenced by another asset would be lost (reference becomes None).
    asset_library.save_loaded_asset(asset)
    return asset


def create_blueprint(name, folder, parent_class):
    factory = unreal.BlueprintFactory()
    factory.set_editor_property("parent_class", parent_class)
    return load_or_create(name, folder, unreal.Blueprint, factory)


def create_ability_blueprint(name, parent_class):
    # Gameplay Ability Blueprints have their own factory; fall back to a plain Blueprint if it is not exposed.
    factory_class = getattr(unreal, "GameplayAbilitiesBlueprintFactory", None)
    if factory_class is None:
        return create_blueprint(name, ABILITIES_DIR, parent_class)
    factory = factory_class()
    factory.set_editor_property("parent_class", parent_class)
    asset_class = getattr(unreal, "GameplayAbilityBlueprint", unreal.Blueprint)
    return load_or_create(name, ABILITIES_DIR, asset_class, factory)


def set_class_defaults(blueprint, **properties):
    """Writes values into the Blueprint's Class Defaults (its CDO) and saves it."""
    defaults = unreal.get_default_object(blueprint.generated_class())
    for property_name, value in properties.items():
        try:
            defaults.set_editor_property(property_name, value)
        except Exception as error:  # Keep going, report what failed.
            unreal.log_warning("[MortarSim setup] Could not set {}.{}: {}".format(blueprint.get_name(), property_name, error))
    asset_library.save_loaded_asset(blueprint)


def make_key(key_name):
    key = unreal.Key()
    key.set_editor_property("key_name", key_name)
    return key


def make_negate(outer, negate_x=True, negate_y=True, negate_z=True):
    # bX/bY/bZ are EditInstanceOnly: Python refuses to edit them on an object created inside an asset.
    # So: create it in the transient package, set the flags, then move it into the asset (it must live
    # inside the asset, otherwise the reference is lost on save).
    modifier = unreal.new_object(unreal.InputModifierNegate)
    modifier.x = negate_x
    modifier.y = negate_y
    modifier.z = negate_z
    modifier.rename(None, outer)
    return modifier


def make_mapping(action, key_name, modifiers=None, triggers=None):
    mapping = unreal.EnhancedActionKeyMapping()
    mapping.set_editor_property("action", action)
    mapping.set_editor_property("key", make_key(key_name))
    if modifiers:
        mapping.set_editor_property("modifiers", modifiers)
    if triggers:
        mapping.set_editor_property("triggers", triggers)
    return mapping


def make_zoom_key_trigger(outer):
    """Pulse: one zoom step on press, then one every 0.1 s while held (a plain key would fire every frame).
    Created like make_negate: set up in the transient package, then moved into the asset so it is saved with it."""
    trigger = unreal.new_object(unreal.InputTriggerPulse)
    trigger.set_editor_property("trigger_on_start", True)
    trigger.set_editor_property("interval", 0.1)
    trigger.rename(None, outer)
    return trigger


def find_component(blueprint, component_name):
    """Returns the editable component template of a Blueprint (inherited C++ or Blueprint-added) by name."""
    subobject_system = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    for handle in subobject_system.k2_gather_subobject_data_for_blueprint(blueprint):
        data = unreal.SubobjectDataBlueprintFunctionLibrary.get_data(handle)
        component = unreal.SubobjectDataBlueprintFunctionLibrary.get_object(data)
        if isinstance(component, unreal.ActorComponent) and component.get_name().split("_GEN_VARIABLE")[0] == component_name:
            return component
    unreal.log_warning("[MortarSim setup] Component {} not found on {}".format(component_name, blueprint.get_name()))
    return None


def list_components(blueprint):
    subobject_system = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    components = []
    for handle in subobject_system.k2_gather_subobject_data_for_blueprint(blueprint):
        data = unreal.SubobjectDataBlueprintFunctionLibrary.get_data(handle)
        component = unreal.SubobjectDataBlueprintFunctionLibrary.get_object(data)
        if isinstance(component, unreal.ActorComponent):
            components.append(component)
    return components


def set_static_mesh(blueprint, component_name, mesh_path, scale=None, material=None):
    component = find_component(blueprint, component_name)
    if component is None:
        return None
    component.set_editor_property("static_mesh", asset_library.load_asset(mesh_path))
    if scale is not None:
        component.set_editor_property("relative_scale3d", scale)
    if material is not None:
        component.set_editor_property("override_materials", [material])
    asset_library.save_loaded_asset(blueprint)
    return component


def get_mappings(mapping_context):
    data = mapping_context.get_editor_property("default_key_mappings")
    return list(data.get_editor_property("mappings"))


def set_mappings(mapping_context, mappings):
    data = mapping_context.get_editor_property("default_key_mappings")
    data.set_editor_property("mappings", mappings)
    mapping_context.set_editor_property("default_key_mappings", data)
    asset_library.save_loaded_asset(mapping_context)


# ---------------------------------------------------------------------------
# Input Actions
# ---------------------------------------------------------------------------

def create_input_action(name, value_type):
    action = load_or_create(name, ACTIONS_DIR, unreal.InputAction, unreal.InputAction_Factory())
    action.set_editor_property("value_type", value_type)
    asset_library.save_loaded_asset(action)
    return action


BOOL = unreal.InputActionValueType.BOOLEAN
AXIS_1D = unreal.InputActionValueType.AXIS1D
AXIS_2D = unreal.InputActionValueType.AXIS2D

ia_interact = create_input_action("IA_Interact", BOOL)
ia_exit_station = create_input_action("IA_ExitStation", BOOL)
ia_mortar_rotate = create_input_action("IA_MortarRotate", AXIS_1D)
ia_fire = create_input_action("IA_Fire", BOOL)
ia_observer_look = create_input_action("IA_ObserverLook", AXIS_2D)
ia_zoom = create_input_action("IA_Zoom", AXIS_1D)
ia_mark_target = create_input_action("IA_MarkTarget", BOOL)
ia_clear_target = create_input_action("IA_ClearTarget", BOOL)

# Template actions we reuse for walking around.
ia_move = asset_library.load_asset("/Game/Input/Actions/IA_Move")
ia_mouse_look = asset_library.load_asset("/Game/Input/Actions/IA_MouseLook")
ia_jump = asset_library.load_asset("/Game/Input/Actions/IA_Jump")

# ---------------------------------------------------------------------------
# Input Mapping Contexts
# ---------------------------------------------------------------------------

# IMC_Character = copy of the template's IMC_Default (WASD + Space) + mouse look + F.
imc_character_path = INPUT_DIR + "/IMC_Character"
if not asset_library.does_asset_exist(imc_character_path):
    log("Creating " + imc_character_path + " from /Game/Input/IMC_Default")
    asset_library.duplicate_asset("/Game/Input/IMC_Default", imc_character_path)
imc_character = asset_library.load_asset(imc_character_path)

character_mappings = [m for m in get_mappings(imc_character)
                      if m.get_editor_property("action") not in (ia_mouse_look, ia_interact)]
# Same as the template's IMC_MouseLook: Mouse XY with only Y negated.
character_mappings.append(make_mapping(ia_mouse_look, "Mouse2D",
                                       [make_negate(imc_character, negate_x=False, negate_y=True, negate_z=False)]))
character_mappings.append(make_mapping(ia_interact, "F"))
set_mappings(imc_character, character_mappings)

imc_mortar = load_or_create("IMC_Mortar", INPUT_DIR, unreal.InputMappingContext, unreal.InputMappingContext_Factory())
set_mappings(imc_mortar, [
    make_mapping(ia_mortar_rotate, "Right"),
    make_mapping(ia_mortar_rotate, "Left", [make_negate(imc_mortar)]),
    make_mapping(ia_fire, "SpaceBar"),
    make_mapping(ia_exit_station, "F"),
])

imc_observer = load_or_create("IMC_ForwardObserver", INPUT_DIR, unreal.InputMappingContext, unreal.InputMappingContext_Factory())
set_mappings(imc_observer, [
    make_mapping(ia_observer_look, "Mouse2D"),
    make_mapping(ia_zoom, "MouseWheelAxis"),
    make_mapping(ia_zoom, "E", triggers=[make_zoom_key_trigger(imc_observer)]),                                       # zoom in
    make_mapping(ia_zoom, "Q", [make_negate(imc_observer)], triggers=[make_zoom_key_trigger(imc_observer)]),  # zoom out
    make_mapping(ia_mark_target, "L"),
    make_mapping(ia_clear_target, "C"),
    make_mapping(ia_exit_station, "F"),
])

# ---------------------------------------------------------------------------
# Gameplay Effects (cooldowns) and Abilities
# ---------------------------------------------------------------------------

def setup_cooldown_effect(name, duration_seconds):
    """A cooldown GE = 'Has Duration' + grants the cooldown tag to its target while it lasts.
    The granted tag is added by hand (see SETUP_CHECKLIST.md): its component's tag property is not reachable from Python."""
    effect_blueprint = create_blueprint(name, ABILITIES_DIR, unreal.GameplayEffect)
    effect = unreal.get_default_object(effect_blueprint.generated_class())

    effect.set_editor_property("duration_policy", unreal.GameplayEffectDurationType.HAS_DURATION)

    duration = effect.get_editor_property("duration_magnitude")
    scalable_float = duration.get_editor_property("scalable_float_magnitude")
    scalable_float.set_editor_property("value", duration_seconds)
    duration.set_editor_property("scalable_float_magnitude", scalable_float)
    effect.set_editor_property("duration_magnitude", duration)

    asset_library.save_loaded_asset(effect_blueprint)
    return effect_blueprint


ge_fire_cooldown = setup_cooldown_effect("GE_MortarFireCooldown", 2.0)
ge_mark_cooldown = setup_cooldown_effect("GE_MarkTargetCooldown", 0.5)

bp_projectile = create_blueprint("BP_MortarProjectile", BLUEPRINTS_DIR, unreal.MortarProjectile)

ga_mortar_fire = create_ability_blueprint("GA_MortarFire", unreal.MortarFireAbility)
set_class_defaults(ga_mortar_fire,
                   projectile_class=bp_projectile.generated_class(),
                   cooldown_gameplay_effect_class=ge_fire_cooldown.generated_class())

ga_mark_target = create_ability_blueprint("GA_MarkTarget", unreal.MarkTargetAbility)
set_class_defaults(ga_mark_target,
                   cooldown_gameplay_effect_class=ge_mark_cooldown.generated_class())

# ---------------------------------------------------------------------------
# Pawns, framework, marker
# ---------------------------------------------------------------------------

bp_character = create_blueprint("BP_MortarSimCharacter", BLUEPRINTS_DIR, unreal.MortarSimCharacter)
set_class_defaults(bp_character,
                   input_mapping_context=imc_character,
                   move_action=ia_move,
                   look_action=ia_mouse_look,
                   jump_action=ia_jump,
                   interact_action=ia_interact)

bp_mortar = create_blueprint("BP_MortarPawn", BLUEPRINTS_DIR, unreal.MortarPawn)
set_class_defaults(bp_mortar,
                   station_display_name=unreal.Text("Mortar"),
                   default_abilities=[ga_mortar_fire.generated_class()],
                   input_mapping_context=imc_mortar,
                   exit_station_action=ia_exit_station,
                   rotate_action=ia_mortar_rotate,
                   fire_action=ia_fire)

bp_observer = create_blueprint("BP_ForwardObserverPawn", BLUEPRINTS_DIR, unreal.ForwardObserverPawn)
set_class_defaults(bp_observer,
                   station_display_name=unreal.Text("Forward Observer"),
                   default_abilities=[ga_mark_target.generated_class()],
                   input_mapping_context=imc_observer,
                   exit_station_action=ia_exit_station,
                   look_action=ia_observer_look,
                   zoom_action=ia_zoom,
                   mark_target_action=ia_mark_target,
                   clear_target_action=ia_clear_target)

bp_marker = create_blueprint("BP_TargetMarker", BLUEPRINTS_DIR, unreal.TargetMarker)

# The GameState spawns the (local, non-replicated) marker on every machine with a screen.
bp_game_state = create_blueprint("BP_MortarSimGameState", BLUEPRINTS_DIR, unreal.MortarSimGameState)
set_class_defaults(bp_game_state, target_marker_class=bp_marker.generated_class())

bp_hud = create_blueprint("BP_MortarSimHUD", BLUEPRINTS_DIR, unreal.MortarSimHUD)

# Widget Blueprints: created with the right C++ parent. Python cannot build their widget tree
# (WidgetTree / RootWidget are not exposed), so the layouts are made by hand (SETUP_CHECKLIST step 4).
UI_DIR = ROOT + "/UI"


def create_widget_blueprint(name, parent_class):
    factory = unreal.WidgetBlueprintFactory()
    factory.set_editor_property("parent_class", parent_class)
    return load_or_create(name, UI_DIR, unreal.WidgetBlueprint, factory)


def make_pawn_widget_entry(pawn_blueprint, widget_blueprint, show_mouse_cursor):
    entry = unreal.PawnWidgetConfig()
    entry.set_editor_property("pawn_class", pawn_blueprint.generated_class())
    entry.set_editor_property("widget_class", widget_blueprint.generated_class())
    entry.set_editor_property("show_mouse_cursor", show_mouse_cursor)
    return entry


wbp_prompt = create_widget_blueprint("WBP_InteractionPrompt", unreal.InteractionPromptUI)
wbp_mortar = create_widget_blueprint("WBP_MortarUI", unreal.MortarUI)
wbp_observer = create_widget_blueprint("WBP_ForwardObserverUI", unreal.ForwardObserverUI)
wbp_target_indicator = create_widget_blueprint("WBP_TargetIndicator", unreal.TargetIndicatorUI)
set_class_defaults(bp_hud, target_indicator_class=wbp_target_indicator.generated_class())
set_class_defaults(bp_hud, pawn_widgets=[
    make_pawn_widget_entry(bp_character, wbp_prompt, False),
    make_pawn_widget_entry(bp_mortar, wbp_mortar, True),
    make_pawn_widget_entry(bp_observer, wbp_observer, False),
])

bp_game_mode = create_blueprint("BP_MortarSimGameMode", BLUEPRINTS_DIR, unreal.MortarSimGameMode)
set_class_defaults(bp_game_mode,
                   default_pawn_class=bp_character.generated_class(),
                   game_state_class=bp_game_state.generated_class(),
                   hud_class=bp_hud.generated_class())

# ---------------------------------------------------------------------------
# Materials (all Unlit: cheapest shading, always clearly visible)
# ---------------------------------------------------------------------------

material_lib = unreal.MaterialEditingLibrary


def create_unlit_emissive_material(name, color):
    material = load_or_create(name, MATERIALS_DIR, unreal.Material, unreal.MaterialFactoryNew())
    material_lib.delete_all_material_expressions(material)
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    # The marker cylinder (SM_Cylinder) is a Nanite mesh; without this flag a packaged build falls back to the default material.
    material.set_editor_property("used_with_nanite", True)
    # The trajectory dots are instances of one InstancedStaticMeshComponent.
    material.set_editor_property("used_with_instanced_static_meshes", True)
    color_node = material_lib.create_material_expression(material, unreal.MaterialExpressionConstant3Vector, -300, 0)
    color_node.set_editor_property("constant", color)
    material_lib.connect_material_property(color_node, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    material_lib.recompile_material(material)
    asset_library.save_loaded_asset(material)
    return material


def create_binocular_mask_material():
    """UI material: black everywhere except two overlapping circles (the binocular eyepieces)."""
    material = load_or_create("M_BinocularMask", MATERIALS_DIR, unreal.Material, unreal.MaterialFactoryNew())
    material_lib.delete_all_material_expressions(material)
    material.set_editor_property("material_domain", unreal.MaterialDomain.MD_UI)
    material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)

    # Engine content is not always in the Asset Registry when running headless, so load the object directly.
    gradient_function = unreal.load_object(None,
        "/Engine/Functions/Engine_MaterialFunctions01/Gradient/RadialGradientExponential.RadialGradientExponential")
    tex_coord = material_lib.create_material_expression(material, unreal.MaterialExpressionTextureCoordinate, -900, 0)

    circles = []
    for index, center_x in enumerate((0.36, 0.64)):
        center = material_lib.create_material_expression(material, unreal.MaterialExpressionConstant2Vector, -900, 150 + index * 150)
        center.set_editor_property("r", center_x)
        center.set_editor_property("g", 0.5)
        radius = material_lib.create_material_expression(material, unreal.MaterialExpressionConstant, -900, 220 + index * 150)
        radius.set_editor_property("r", 0.3)
        density = material_lib.create_material_expression(material, unreal.MaterialExpressionConstant, -900, 260 + index * 150)
        density.set_editor_property("r", 30.0)

        circle = material_lib.create_material_expression(material, unreal.MaterialExpressionMaterialFunctionCall, -600, index * 200)
        circle.set_editor_property("material_function", gradient_function)
        material_lib.connect_material_expressions(tex_coord, "", circle, "UVs")
        material_lib.connect_material_expressions(center, "", circle, "CenterPosition")
        material_lib.connect_material_expressions(radius, "", circle, "Radius")
        material_lib.connect_material_expressions(density, "", circle, "Density")
        circles.append(circle)

    both_circles = material_lib.create_material_expression(material, unreal.MaterialExpressionMax, -350, 100)
    material_lib.connect_material_expressions(circles[0], "", both_circles, "A")
    material_lib.connect_material_expressions(circles[1], "", both_circles, "B")
    outside_circles = material_lib.create_material_expression(material, unreal.MaterialExpressionOneMinus, -200, 100)
    material_lib.connect_material_expressions(both_circles, "", outside_circles, "")
    material_lib.connect_material_property(outside_circles, "", unreal.MaterialProperty.MP_OPACITY)

    black = material_lib.create_material_expression(material, unreal.MaterialExpressionConstant3Vector, -200, -100)
    black.set_editor_property("constant", unreal.LinearColor(0.0, 0.0, 0.0, 1.0))
    material_lib.connect_material_property(black, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

    material_lib.recompile_material(material)
    asset_library.save_loaded_asset(material)
    return material


m_trajectory_dot = create_unlit_emissive_material("M_TrajectoryDot", unreal.LinearColor(5.0, 4.0, 0.0, 1.0))
m_target_marker = create_unlit_emissive_material("M_TargetMarker", unreal.LinearColor(10.0, 0.0, 0.0, 1.0))
m_binocular_mask = create_binocular_mask_material()

# ---------------------------------------------------------------------------
# Meshes on the Blueprint components
# ---------------------------------------------------------------------------

mortar_mesh = set_static_mesh(bp_mortar, "MortarMesh", MORTAR_MESH)
if mortar_mesh is not None:
    # SM_Mortar's barrel points along +Y; the code fires along +X, so turn the mesh -90 degrees.
    mortar_mesh.set_editor_property("relative_rotation", unreal.Rotator(roll=0.0, pitch=0.0, yaw=-90.0))
    # Starting positions for the barrel pivot and muzzle (fine-tune in the Blueprint viewport).
    find_component(bp_mortar, "PitchPivot").set_editor_property("relative_location", unreal.Vector(0.0, 0.0, 110.0))
    find_component(bp_mortar, "MuzzlePoint").set_editor_property("relative_location", unreal.Vector(250.0, 0.0, 0.0))
    asset_library.save_loaded_asset(bp_mortar)
set_static_mesh(bp_mortar, "TrajectoryPreview", SPHERE_MESH, material=m_trajectory_dot)
set_static_mesh(bp_observer, "OpticsMesh", OPTICS_MESH)
set_static_mesh(bp_projectile, "ProjectileMesh", SPHERE_MESH, scale=unreal.Vector(0.2, 0.2, 0.2))

# Tall beam whose bottom sits on the marked point.
marker_scale = unreal.Vector(1.5, 1.5, 30.0)   # 1.5 m wide, 30 m tall
marker_component = set_static_mesh(bp_marker, "MarkerMesh", CYLINDER_MESH, scale=marker_scale, material=m_target_marker)
if marker_component is not None:
    cylinder_bounds = asset_library.load_asset(CYLINDER_MESH).get_bounds()
    bottom_z = (cylinder_bounds.origin.z - cylinder_bounds.box_extent.z) * marker_scale.z
    marker_component.set_editor_property("relative_location", unreal.Vector(0.0, 0.0, -bottom_z))
    asset_library.save_loaded_asset(bp_marker)

# Character: copy body + arms (mesh, anim class, offset) from the template character.
template_character = asset_library.load_asset(TEMPLATE_CHARACTER)
template_skeletal = [c for c in list_components(template_character) if isinstance(c, unreal.SkeletalMeshComponent)]
for component in template_skeletal:
    log("Template skeletal component: {} mesh={} anim={}".format(
        component.get_name(), component.get_editor_property("skeletal_mesh_asset"), component.get_editor_property("anim_class")))


def copy_skeletal_component(source, target_blueprint, target_name):
    target = find_component(target_blueprint, target_name)
    if source is None or target is None:
        return
    for property_name in ("skeletal_mesh_asset", "anim_class", "animation_mode", "relative_location", "relative_rotation", "relative_scale3d"):
        try:
            target.set_editor_property(property_name, source.get_editor_property(property_name))
        except Exception as error:
            unreal.log_warning("[MortarSim setup] Could not copy {}: {}".format(property_name, error))
    asset_library.save_loaded_asset(target_blueprint)


def pick_template_component(predicate):
    return next((c for c in template_skeletal if predicate(c.get_name().lower())), None)


copy_skeletal_component(pick_template_component(lambda n: n.startswith("charactermesh") or n == "mesh"), bp_character, "CharacterMesh0")
copy_skeletal_component(pick_template_component(lambda n: "first" in n or "fp" in n or "arms" in n), bp_character, "FirstPersonMesh")

# ---------------------------------------------------------------------------
# Verification printout (read back what was saved)
# ---------------------------------------------------------------------------

log("--- Verification ---")
for imc in (imc_character, imc_mortar, imc_observer):
    for mapping in get_mappings(imc):
        log("{}: {} -> {} modifiers={}".format(imc.get_name(), mapping.get_editor_property("key").get_editor_property("key_name"),
                                              mapping.get_editor_property("action").get_name() if mapping.get_editor_property("action") else None,
                                              [m.get_class().get_name() for m in mapping.get_editor_property("modifiers")]))

for effect_blueprint in (ge_fire_cooldown, ge_mark_cooldown):
    effect = unreal.get_default_object(effect_blueprint.generated_class())
    seconds = effect.get_editor_property("duration_magnitude").get_editor_property("scalable_float_magnitude").get_editor_property("value")
    components = [c.get_class().get_name() for c in effect.get_editor_property("ge_components")]
    log("{}: duration={} components={}".format(effect_blueprint.get_name(), seconds, components))

for blueprint, names in ((bp_mortar, ("MortarMesh", "TrajectoryPreview")), (bp_observer, ("OpticsMesh",)),
                         (bp_projectile, ("ProjectileMesh",)), (bp_marker, ("MarkerMesh",))):
    for name in names:
        component = find_component(blueprint, name)
        if component is not None:
            log("{}.{}: mesh={}".format(blueprint.get_name(), name, component.get_editor_property("static_mesh")))

for name in ("CharacterMesh0", "FirstPersonMesh"):
    component = find_component(bp_character, name)
    if component is not None:
        log("BP_MortarSimCharacter.{}: mesh={} anim={}".format(name, component.get_editor_property("skeletal_mesh_asset"),
                                                              component.get_editor_property("anim_class")))

log("Done. Continue with SETUP_CHECKLIST.md.")
