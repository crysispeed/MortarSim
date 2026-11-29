"""Footsteps: notifies on the walk / jog animations, sounds on the character.

Run inside the open editor after building the C++: Tools > Execute Python Script. Safe to re-run
(it clears its own "Footsteps" notify track first).

1. SA_Footsteps: full volume within 1.5 m, silent at 25 m (only players nearby hear steps).
2. BP_MortarSimCharacter: Footstep Sounds = SW_Footstep_01 / 02, Footstep Attenuation = SA_Footsteps.
3. Every walk / jog animation in Unarmed/Walk and Unarmed/Jog gets a Footstep notify (UAnimNotify_Footstep) at each
   foot sync marker. The UE5 mannequin animations carry sync markers where each foot plants (they keep blended
   animations in step), so the steps land exactly where the feet touch down. Marker names are logged; an animation
   without markers is skipped and listed. The landing step comes from AMortarSimCharacter::Landed, not a notify.
4. BS_Idle_Walk_Run: Notify Trigger Mode = Highest Weighted Animation. A blend space plays several animations at
   once; by default all of them fire their notifies, which would play two or three steps per foot plant.
"""
import unreal

lib = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
anim_lib = unreal.AnimationLibrary
registry = unreal.AssetRegistryHelpers.get_asset_registry()

AUDIO = "/Game/Art/Audio"
SOUNDS = [AUDIO + "/SW_Footstep_01", AUDIO + "/SW_Footstep_02"]
CHARACTER = "/Game/MortarSim/Blueprints/BP_MortarSimCharacter"
ANIMS = "/Game/Characters/Mannequins/Anims/Unarmed"
LOCOMOTION_FOLDERS = [ANIMS + "/Walk", ANIMS + "/Jog"]
BLEND_SPACE = ANIMS + "/BS_Idle_Walk_Run"
TRACK = "Footsteps"


def log(message):
    unreal.log("[Footsteps] " + message)


if not hasattr(unreal, "AnimNotify_Footstep"):
    raise RuntimeError("[Footsteps] UAnimNotify_Footstep not found: build the C++ project first, then run this again.")

# ---------------------------------------------------------------------------
# 1. Attenuation
# ---------------------------------------------------------------------------
attenuation_path = AUDIO + "/SA_Footsteps"
if lib.does_asset_exist(attenuation_path):
    attenuation = lib.load_asset(attenuation_path)
else:
    attenuation = tools.create_asset("SA_Footsteps", AUDIO, unreal.SoundAttenuation, unreal.SoundAttenuationFactory())
settings = attenuation.get_editor_property("attenuation")
settings.set_editor_property("attenuate", True)
settings.set_editor_property("spatialize", True)
settings.set_editor_property("attenuation_shape", unreal.AttenuationShape.SPHERE)
settings.set_editor_property("attenuation_shape_extents", unreal.Vector(150.0, 0.0, 0.0))   # full volume within 1.5 m
settings.set_editor_property("falloff_distance", 2350.0)                                    # silent at 25 m
settings.set_editor_property("distance_algorithm", unreal.AttenuationDistanceModel.LINEAR)
attenuation.set_editor_property("attenuation", settings)
lib.save_loaded_asset(attenuation, False)
log("SA_Footsteps: full volume to 1.5 m, silent at 25 m")

# ---------------------------------------------------------------------------
# 2. Character
# ---------------------------------------------------------------------------
sounds = [lib.load_asset(path) for path in SOUNDS]
if None in sounds:
    raise RuntimeError("[Footsteps] Missing sounds: {}".format(SOUNDS))
blueprint = lib.load_asset(CHARACTER)
defaults = unreal.get_default_object(blueprint.generated_class())
defaults.set_editor_property("footstep_sounds", sounds)
defaults.set_editor_property("footstep_attenuation", attenuation)
unreal.BlueprintEditorLibrary.compile_blueprint(blueprint)
lib.save_loaded_asset(blueprint, False)
log("BP_MortarSimCharacter: sounds {}, landing x{:.1f}".format(
    [s.get_name() for s in defaults.get_editor_property("footstep_sounds")], defaults.get_editor_property("landing_volume")))


# ---------------------------------------------------------------------------
# 3. Notifies at the foot sync markers
# ---------------------------------------------------------------------------
def is_foot_marker(name):
    """'L', 'R', 'lfoot', 'Foot_R', 'left_plant', ... : any marker that names a foot."""
    lower = name.lower()
    return lower in ("l", "r", "left", "right") or "foot" in lower or lower.startswith(("l_", "r_", "left", "right")) \
        or lower.endswith(("_l", "_r"))


for folder in LOCOMOTION_FOLDERS:
    for asset_data in registry.get_assets_by_path(folder, recursive=False):
        if str(asset_data.asset_class_path.asset_name) != "AnimSequence":
            continue
        anim = lib.load_asset(str(asset_data.package_name))
        markers = anim_lib.get_animation_sync_markers(anim)
        names = sorted(set(str(m.get_editor_property("marker_name")) for m in markers))
        times = sorted(m.get_editor_property("time") for m in markers if is_foot_marker(str(m.get_editor_property("marker_name"))))
        if not times:
            log("SKIPPED {}: no foot sync markers (markers: {})".format(anim.get_name(), names))
            continue
        if anim_lib.is_valid_anim_notify_track_name(anim, TRACK):
            anim_lib.remove_animation_notify_track(anim, TRACK)
        anim_lib.add_animation_notify_track(anim, TRACK, unreal.LinearColor(0.9, 0.6, 0.2, 1.0))
        for time in times:
            anim_lib.add_animation_notify_event(anim, TRACK, time, unreal.AnimNotify_Footstep)
        lib.save_loaded_asset(anim, False)
        log("{}: {} steps at {} (markers {})".format(anim.get_name(), len(times), ", ".join("{:.2f}s".format(t) for t in times), names))

# ---------------------------------------------------------------------------
# 4. Blend space: only the strongest animation fires notifies
# ---------------------------------------------------------------------------
blend_space = lib.load_asset(BLEND_SPACE)
blend_space.set_editor_property("notify_trigger_mode", unreal.NotifyTriggerMode.HIGHEST_WEIGHTED_ANIMATION)
lib.save_loaded_asset(blend_space, False)
log("BS_Idle_Walk_Run: notify trigger mode = {}".format(blend_space.get_editor_property("notify_trigger_mode")))
log("Done. Walk around in PIE.")
