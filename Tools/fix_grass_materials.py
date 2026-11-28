"""
Gives the Megascans grass its own master materials with "Used with Instanced Static Meshes" set (run headless, editor closed):

    UnrealEditor-Cmd.exe MortarSim.uproject -run=pythonscript -script="<full path>\\Tools\\fix_grass_materials.py" -unattended -NullRHI

Why: Foliage draws grass as instanced meshes, which needs that usage flag on the MASTER material. The grass
instances use Fab's masters (M_MS_Foliage, M_MS_Billboard), which live in the engine's Fab plugin: the editor
can only add the flag in memory (shader recompile + white grass every session) and a packaged build would show
the default material. Our own copies, saved in the project, fix it for everyone who opens the repo.
"""
import unreal

lib = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
OUT_DIR = "/Game/Art/Foliage/Grass/Materials"
MASTERS = {
    "/Fab/Materials/Standard/M_MS_Foliage": OUT_DIR + "/M_Grass_Foliage",
    "/Fab/Materials/Standard/M_MS_Billboard": OUT_DIR + "/M_Grass_Billboard",
}
INSTANCES = {
    "/Game/Art/Foliage/Grass/WildGrass/MI_WildGrass": OUT_DIR + "/M_Grass_Foliage",
    "/Game/Art/Foliage/Grass/TundraGrass/MI_TundraGrass": OUT_DIR + "/M_Grass_Foliage",
    "/Game/Art/Foliage/Grass/WildGrass/MI_WildGrass_Billboard": OUT_DIR + "/M_Grass_Billboard",
    "/Game/Art/Foliage/Grass/TundraGrass/MI_TundraGrass_Billboard": OUT_DIR + "/M_Grass_Billboard",
}


def log(message):
    unreal.log("[GrassMaterials] " + message)


for source, target in MASTERS.items():
    if not lib.does_asset_exist(target):
        # Plugin content is not always in the Asset Registry when running headless: load it directly.
        original = unreal.load_object(None, "{0}.{1}".format(source, source.rsplit("/", 1)[-1]))
        if original is None:
            raise RuntimeError("Could not load " + source + " (is the Fab plugin enabled?)")
        target_path, target_name = target.rsplit("/", 1)
        unreal.AssetToolsHelpers.get_asset_tools().duplicate_asset(target_name, target_path, original)
    master = lib.load_asset(target)
    master.set_editor_property("used_with_instanced_static_meshes", True)
    mel.recompile_material(master)
    lib.save_loaded_asset(master, False)
    log("{} (instanced meshes: {})".format(target, master.get_editor_property("used_with_instanced_static_meshes")))

for instance_path, master_path in INSTANCES.items():
    instance = lib.load_asset(instance_path)
    mel.set_material_instance_parent(instance, lib.load_asset(master_path))
    lib.save_loaded_asset(instance, False)
    log("{} -> {}".format(instance_path.rsplit("/", 1)[-1], instance.get_editor_property("parent").get_path_name()))

log("Done.")
