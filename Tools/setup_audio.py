"""
Imports the sounds and wires them up (run headless, editor closed; run Tools/convert_audio.py first):

    UnrealEditor-Cmd.exe MortarSim.uproject -run=pythonscript -script="<full path>\\Tools\\setup_audio.py" -unattended -NullRHI

- /Game/Art/Audio: SW_ sound waves (ambient and gear sound looping) + attenuation assets:
    SA_LongRange  shot and explosions, still audible at 800 m (the mortar reaches ~650 m)
    SA_Mechanism  the barrel's gear sound, only heard near the mortar
- GC_Mortar_Fire          + cannon shot (3D)
- GC_Mortar_Impact        explosion effect (moved from the projectile) + one of two explosion sounds at random (3D)
- GC_Observer_MarkTarget  "target marked" sound, 2D for both players
- SW_Ambient              looping; played by an AmbientSound actor placed in OpenWorldMap (not set by this script)
- BP_MortarPawn.AimSound  gear loop while the barrel turns or tilts
"""
import os
import unreal

lib = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()

PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMPORT_DIR = os.path.join(PROJECT_DIR, "Saved", "AudioImport")
AUDIO = "/Game/Art/Audio"
CUES = "/Game/MortarSim/Cues"
EXPLOSION = "/Game/Art/VFX/Explosion/Niagara/EXP/NS_Sub_EXP_Large_001_01"
LOOPING = {"SW_Ambient", "SW_CannonHeightAdjustment"}


def log(message):
    unreal.log("[Audio] " + message)


# ---------------------------------------------------------------------------
# 1. Import
# ---------------------------------------------------------------------------
tasks = []
for file_name in sorted(os.listdir(IMPORT_DIR)):
    if file_name.lower().endswith((".wav", ".ogg")):   # Unreal imports Ogg Vorbis directly
        task = unreal.AssetImportTask()
        task.filename = os.path.join(IMPORT_DIR, file_name)
        task.destination_path = AUDIO
        task.destination_name = os.path.splitext(file_name)[0]
        task.replace_existing = True
        task.automated = True
        task.save = True
        tasks.append(task)
tools.import_asset_tasks(tasks)

sounds = {}
for task in tasks:
    sound = lib.load_asset("{}/{}".format(AUDIO, task.destination_name))
    sound.set_editor_property("looping", task.destination_name in LOOPING)
    lib.save_loaded_asset(sound, False)
    sounds[task.destination_name] = sound
    log("{} {:.1f}s looping={}".format(task.destination_name, sound.get_editor_property("duration"), sound.get_editor_property("looping")))


# ---------------------------------------------------------------------------
# 2. Attenuation
# ---------------------------------------------------------------------------
def make_attenuation(name, inner_radius, falloff_distance):
    path = "{}/{}".format(AUDIO, name)
    if lib.does_asset_exist(path):
        asset = lib.load_asset(path)
    else:
        asset = tools.create_asset(name, AUDIO, unreal.SoundAttenuation, unreal.SoundAttenuationFactory())
    settings = asset.get_editor_property("attenuation")
    settings.set_editor_property("attenuate", True)
    settings.set_editor_property("spatialize", True)
    settings.set_editor_property("attenuation_shape", unreal.AttenuationShape.SPHERE)
    settings.set_editor_property("attenuation_shape_extents", unreal.Vector(inner_radius, 0.0, 0.0))  # full volume inside this
    settings.set_editor_property("falloff_distance", falloff_distance)                                # then fades to 0 over this
    settings.set_editor_property("distance_algorithm", unreal.AttenuationDistanceModel.LINEAR)
    settings.set_editor_property("attenuate_with_lpf", True)   # far away sounds lose their highs, like in air
    asset.set_editor_property("attenuation", settings)
    lib.save_loaded_asset(asset, False)
    log("{}: full volume to {:.0f} m, silent at {:.0f} m".format(name, inner_radius / 100, (inner_radius + falloff_distance) / 100))
    return asset


long_range = make_attenuation("SA_LongRange", 3000.0, 77000.0)    # 30 m full, silent at 800 m
mechanism = make_attenuation("SA_Mechanism", 300.0, 2700.0)       # 3 m full, silent at 30 m


# ---------------------------------------------------------------------------
# 3. Gameplay Cues
# ---------------------------------------------------------------------------
def make_tag(name):
    tag = unreal.GameplayTag()
    tag.import_text('(TagName="{}")'.format(name))
    return tag


def cue(name, tag_name):
    path = "{}/{}".format(CUES, name)
    if not lib.does_asset_exist(path):
        factory = unreal.BlueprintFactory()
        factory.set_editor_property("parent_class", unreal.GameplayCueNotify_OneShotEffects)
        tools.create_asset(name, CUES, unreal.Blueprint, factory)
    blueprint = lib.load_asset(path)
    defaults = unreal.get_default_object(blueprint.generated_class())
    defaults.set_editor_property("gameplay_cue_tag", make_tag(tag_name))
    return blueprint, defaults


def save_cue(blueprint, defaults):
    unreal.BlueprintEditorLibrary.compile_blueprint(blueprint)
    lib.save_loaded_asset(blueprint, False)
    log("{} tag={} sounds={} 2D={} effects={}".format(blueprint.get_name(), defaults.get_editor_property("gameplay_cue_tag").export_text(),
        [s.get_name() for s in defaults.get_editor_property("sounds")], defaults.get_editor_property("play_sound_in2d"),
        len(defaults.get_editor_property("effects"))))


# Fire: keep the tuned effects, add the shot.
fire, fire_defaults = cue("GC_Mortar_Fire", "GameplayCue.Mortar.Fire")
fire_defaults.set_editor_property("sounds", [sounds["SW_CannonShot"]])
fire_defaults.set_editor_property("sound_attenuation", long_range)
save_cue(fire, fire_defaults)

# Impact: the explosion effect moves here from the projectile (same tuning: 5x, EXP_Size + Glow_Size).
impact, impact_defaults = cue("GC_Mortar_Impact", "GameplayCue.Mortar.Impact")
explosion = unreal.OneShotEffect()
explosion.set_editor_property("system", lib.load_asset(EXPLOSION))
explosion.set_editor_property("scale", 5.0)
explosion.set_editor_property("size_parameters", ["EXP_Size", "Glow_Size"])
explosion.set_editor_property("duration", 1.0)
impact_defaults.set_editor_property("effects", [explosion])
impact_defaults.set_editor_property("sounds", [sounds["SW_Explosion_01"], sounds["SW_Explosion_02"]])
impact_defaults.set_editor_property("sound_attenuation", long_range)
save_cue(impact, impact_defaults)

# Mark: 2D "beep" for both players.
mark, mark_defaults = cue("GC_Observer_MarkTarget", "GameplayCue.Observer.MarkTarget")
mark_defaults.set_editor_property("sounds", [sounds["SW_MarkerMarked"]])
mark_defaults.set_editor_property("play_sound_in2d", True)
save_cue(mark, mark_defaults)


# ---------------------------------------------------------------------------
# 4. The barrel's gear sound (mortar). The ambient is an AmbientSound actor in the level, placed by hand.
# ---------------------------------------------------------------------------

mortar = lib.load_asset("/Game/MortarSim/Blueprints/BP_MortarPawn")
subsystem = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
for handle in subsystem.k2_gather_subobject_data_for_blueprint(mortar):
    component = unreal.SubobjectDataBlueprintFunctionLibrary.get_associated_object(unreal.SubobjectDataBlueprintFunctionLibrary.get_data(handle))
    if isinstance(component, unreal.AudioComponent) and component.get_name().startswith("AimSound"):
        component.set_editor_property("sound", sounds["SW_CannonHeightAdjustment"])
        component.set_editor_property("attenuation_settings", mechanism)
        log("BP_MortarPawn.AimSound = SW_CannonHeightAdjustment, SA_Mechanism")
lib.save_loaded_asset(mortar, False)

# The projectile's ImpactEffect property was removed (the explosion is GC_Mortar_Impact now): resave to drop the old value.
projectile = lib.load_asset("/Game/MortarSim/Blueprints/BP_MortarProjectile")
unreal.BlueprintEditorLibrary.compile_blueprint(projectile)
lib.save_loaded_asset(projectile, False)

log("Done.")
