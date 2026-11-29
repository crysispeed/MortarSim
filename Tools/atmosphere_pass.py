"""Fog and sky pass for OpenWorldMap: distant haze so the horizon fades out instead of looking empty.

Run in the open editor with OpenWorldMap loaded: Tools > Execute Python Script.
- Logs the current values first (search the Output Log for "[Atmosphere]").
- All changes are one undo step: Ctrl+Z reverts them.
- Nothing is saved: look around, then Ctrl+S to keep it.

Performance: height fog and aerial perspective are a few cheap per-pixel terms.
Volumetric fog stays off on purpose (it is the expensive one).
"""
import unreal

PREFIX = "[Atmosphere] "

# Height fog density thins out exponentially ABOVE the fog actor's Z, so the actor must sit at ground level.
FOG_ACTOR_Z = 0.0                    # the landscape is around Z = 100

# Height fog: clear near the player, hazy towards the horizon. The map is only ~2 km across,
# so it needs more density than the engine default to show haze within that distance.
HEIGHT_FOG = {
    "fog_density": 0.035,            # density at the fog actor's height (thinner once the hills were added)
    "fog_height_falloff": 0.2,       # lower = fog reaches higher up the hills
    "fog_max_opacity": 0.75,         # never fully opaque, distant hills stay readable as shapes
    "start_distance": 3000.0,        # 30 m: the stations and the area around them stay crisp
    "enable_volumetric_fog": False,  # expensive, not needed for haze
}

# Sky atmosphere: stronger aerial perspective = far terrain takes on the sky colour.
# The engine property really is spelled "Pespective" (typo in USkyAtmosphereComponent).
SKY_ATMOSPHERE = {
    "aerial_pespective_view_distance_scale": 1.5,
}

# The sun angle was set by hand in the level (DirectionalLight rotation, about -25 pitch: a low sun gives the
# hills a lit and a shadowed side). This script does not touch it.


def log(message):
    unreal.log(PREFIX + message)


def show(component, names):
    for name in names:
        try:
            log("  {} = {}".format(name, component.get_editor_property(name)))
        except Exception as error:  # property name differs in this engine version
            log("  {} = <not found: {}>".format(name, error))


def apply(component, values):
    component.modify()
    for name, value in values.items():
        try:
            component.set_editor_property(name, value)
        except Exception as error:
            log("  could not set {}: {}".format(name, error))


actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()

# --- Report what the level has -------------------------------------------------
log("Level: " + unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world().get_name())
for actor in actors:
    if isinstance(actor, (unreal.DirectionalLight, unreal.SkyLight, unreal.SkyAtmosphere,
                          unreal.ExponentialHeightFog, unreal.VolumetricCloud, unreal.Landscape)):
        origin, extent = actor.get_actor_bounds(False)
        log("{} '{}' at {} (half size {:.0f} x {:.0f} m)".format(
            actor.get_class().get_name(), actor.get_actor_label(), actor.get_actor_location(),
            extent.x / 100.0, extent.y / 100.0))

fogs = [a for a in actors if isinstance(a, unreal.ExponentialHeightFog)]
skies = [a for a in actors if isinstance(a, unreal.SkyAtmosphere)]
if not fogs:
    log("No ExponentialHeightFog in the level: add one (Place Actors > Visual Effects) and run again.")
if not skies:
    log("No SkyAtmosphere in the level.")

# --- Apply ---------------------------------------------------------------------
with unreal.ScopedEditorTransaction("Atmosphere pass"):
    for fog in fogs:
        fog.modify()
        location = fog.get_actor_location()
        log("Height fog actor Z {:.0f} -> {:.0f}".format(location.z, FOG_ACTOR_Z))
        fog.set_actor_location(unreal.Vector(location.x, location.y, FOG_ACTOR_Z), False, False)

        component = fog.get_component_by_class(unreal.ExponentialHeightFogComponent)
        log("Height fog '{}' before:".format(fog.get_actor_label()))
        show(component, HEIGHT_FOG.keys())
        apply(component, HEIGHT_FOG)
        log("after:")
        show(component, HEIGHT_FOG.keys())

    for sky in skies:
        component = sky.get_component_by_class(unreal.SkyAtmosphereComponent)
        log("Sky atmosphere '{}' before:".format(sky.get_actor_label()))
        show(component, SKY_ATMOSPHERE.keys())
        apply(component, SKY_ATMOSPHERE)
        log("after:")
        show(component, SKY_ATMOSPHERE.keys())

log("Done. Look around (G hides editor icons), Ctrl+Z to revert, Ctrl+S to keep.")
