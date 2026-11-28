"""
Keeps only the effects we use from the VFX packs, moves them into /Game/Art/VFX, deletes the rest, and sets them
on the fire Gameplay Cue (GC_Mortar_Fire: muzzle flashes, shock wave) and the shell (impact effect) (run headless, editor closed):

    UnrealEditor-Cmd.exe MortarSim.uproject -run=pythonscript -script="<full path>\\Tools\\organize_vfx.py" -unattended -NullRHI

For each kept effect, everything it depends on inside its pack (materials, textures, meshes...) moves with it,
keeping the pack's sub-folders. Anything else in the pack is deleted, but only if nothing outside the pack uses it.
"""
import unreal

lib = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
registry = unreal.AssetRegistryHelpers.get_asset_registry()

# (pack folder, effects to keep, target folder)
EXPLOSION = "/Game/Fire_EXP_Vol01_Free/Niagara/EXP/NS_Sub_EXP_Large_001_01"
MUZZLE_FLASH_A = "/Game/NW_MuzzleFX/Particle_FX/FXS_NS_MuzzleFlash_00"
MUZZLE_FLASH_B = "/Game/NW_MuzzleFX/Particle_FX/FXS_NS_MuzzleFlash_02"
SONIC_BOOM = "/Game/NW_MuzzleFX/Particle_FX/FXS_Sonicboom_2"
KEEP = [
    ("/Game/Fire_EXP_Vol01_Free", [EXPLOSION], "/Game/Art/VFX/Explosion"),
    ("/Game/NW_MuzzleFX", [MUZZLE_FLASH_A, MUZZLE_FLASH_B, SONIC_BOOM], "/Game/Art/VFX/MuzzleFlash"),
]
PROJECTILE = "/Game/MortarSim/Blueprints/BP_MortarProjectile"
FIRE_CUE = "/Game/MortarSim/Cues/GC_Mortar_Fire"


def log(message):
    unreal.log("[VFX] " + message)


def refresh():
    registry.search_all_assets(True)
    registry.wait_for_completion()


def dependencies_inside(package, pack):
    """package and everything it (indirectly) depends on that lives inside the pack folder."""
    options = unreal.AssetRegistryDependencyOptions(include_soft_package_references=True, include_hard_package_references=True)
    found, stack = set(), [package]
    while stack:
        current = stack.pop()
        if current in found:
            continue
        found.add(current)
        for dependency in registry.get_dependencies(current, options) or []:
            dependency = str(dependency)
            if dependency.startswith(pack + "/"):
                stack.append(dependency)
    return found


def referencers(package):
    options = unreal.AssetRegistryDependencyOptions(include_soft_package_references=True, include_hard_package_references=True)
    return [str(r) for r in (registry.get_referencers(package, options) or [])]


refresh()
moved_effects = {}
for pack, effects, target in KEEP:
    for effect in effects:
        moved_effects[effect] = target + effect[len(pack):]
    if not lib.does_asset_exist(effects[0]):
        log("already organised: " + pack)
        continue

    keep = set()
    for effect in effects:
        if not lib.does_asset_exist(effect):
            raise RuntimeError("Missing " + effect)
        keep |= dependencies_inside(effect, pack)
    log("{}: keeping {} assets".format(pack, len(keep)))

    # Delete the rest of the pack first (demo maps, unused effects), so nothing left points at what we move.
    everything = {str(a.package_name) for a in registry.get_assets_by_path(pack, recursive=True)}
    to_delete = everything - keep
    for package in sorted(to_delete):
        outside = [r for r in referencers(package) if not r.startswith(pack + "/")]
        if outside:
            log("KEEP (used outside the pack by {}): {}".format(outside[:2], package))
            keep.add(package)
            continue
    deleted = 0
    for package in sorted(everything - keep):
        if lib.does_asset_exist(package) and lib.delete_asset(package):
            deleted += 1
    log("deleted {} unused assets from {}".format(deleted, pack))

    # Move what we keep, preserving the pack's sub-folders.
    renames = []
    for package in sorted(keep):
        relative = package[len(pack):]
        new_path, new_name = (target + relative).rsplit("/", 1)
        renames.append(unreal.AssetRenameData(lib.load_asset(package), new_path, new_name))
    tools.rename_assets(renames)
    log("moved {} assets to {}".format(len(renames), target))
    refresh()

unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)

# ---------------------------------------------------------------------------
# The effects on the Blueprints (the C++ properties became FOneShotEffect structs, so values are set again)
# ---------------------------------------------------------------------------
def make_effect(system_path, scale=1.0, size_parameters=(), duration=1.0, forward_offset=0.0):
    effect = unreal.OneShotEffect()
    effect.set_editor_property("system", lib.load_asset(moved_effects[system_path]))
    effect.set_editor_property("scale", scale)
    effect.set_editor_property("size_parameters", list(size_parameters))
    effect.set_editor_property("duration", duration)
    effect.set_editor_property("forward_offset", forward_offset)
    return effect


projectile = lib.load_asset(PROJECTILE)
projectile_defaults = unreal.get_default_object(projectile.generated_class())
projectile_defaults.set_editor_property("impact_effect", make_effect(EXPLOSION, scale=5.0, size_parameters=["EXP_Size", "Glow_Size"]))
lib.save_loaded_asset(projectile, False)

# GC_Mortar_Fire: the fire ability executes GameplayCue.Mortar.Fire at the muzzle; this cue plays the effects.
if not lib.does_asset_exist(FIRE_CUE):
    factory = unreal.BlueprintFactory()
    factory.set_editor_property("parent_class", unreal.GameplayCueNotify_OneShotEffects)
    cue_path, cue_name = FIRE_CUE.rsplit("/", 1)
    tools.create_asset(cue_name, cue_path, unreal.Blueprint, factory)
fire_cue = lib.load_asset(FIRE_CUE)
cue_defaults = unreal.get_default_object(fire_cue.generated_class())
fire_tag = unreal.GameplayTag()
fire_tag.import_text('(TagName="GameplayCue.Mortar.Fire")')   # native tag from MortarSimGameplayTags
cue_defaults.set_editor_property("gameplay_cue_tag", fire_tag)
cue_defaults.set_editor_property("effects", [
    make_effect(MUZZLE_FLASH_A),
    make_effect(MUZZLE_FLASH_B),
    make_effect(SONIC_BOOM, forward_offset=200.0),   # shock wave 2 m in front of the muzzle
])
unreal.BlueprintEditorLibrary.compile_blueprint(fire_cue)
lib.save_loaded_asset(fire_cue, False)
log("cue tag = {}".format(cue_defaults.get_editor_property("gameplay_cue_tag")))

for effect in list(cue_defaults.get_editor_property("effects")) + [projectile_defaults.get_editor_property("impact_effect")]:
    log("{} scale={} sizes={} duration={} offset={}".format(effect.get_editor_property("system").get_path_name(),
        effect.get_editor_property("scale"), list(effect.get_editor_property("size_parameters")),
        effect.get_editor_property("duration"), effect.get_editor_property("forward_offset")))
log("Done.")
