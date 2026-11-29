"""Find (and optionally delete) the project assets nothing in the game uses.

Run inside the open editor: Tools > Execute Python Script. Writes Saved/UnusedAssets.txt and logs a summary
([Unused] in the Output Log).

DELETE = False (default): report only.
DELETE = True: first clears editor-only links that keep big assets alive (the mannequin meshes' Default Animating
Rig, a Sequencer-only setting), scans, then deletes the unused assets that sit under DELETE_ONLY_UNDER and are not in
KEEP. Anything else that turns out unused is only reported. An asset is only deleted if everything that references it
is deleted too (the editor's delete would otherwise force it and blank the references). Git history keeps every
deleted file.

How "used" is decided: start from the roots the game is guaranteed to load, then follow the Asset Registry's
package dependencies (hard and soft) until nothing new is found. Everything under /Game that was never reached is
unused. Roots:
- the map OpenWorldMap and every World Partition actor / object package of it (actors, foliage, landscape, HLODs)
- assets named in Config/*.ini (game mode, maps)
- every asset in the Gameplay Cue folder (GAS finds cues by scanning the folder, nothing references them)
Redirectors are listed separately (they are only forwarding stubs).
The report also lists the largest USED assets with the chain of references that keeps each one alive, to spot big
assets that are only reached through editor-only links (e.g. an animation Blueprint's preview mesh).
"""
import os
import re
import unreal

PREFIX = "[Unused] "
MAP = "/Game/Maps/OpenWorldMap"
EXTERNAL_FOLDERS = ["__ExternalActors__/Maps/OpenWorldMap", "__ExternalObjects__/Maps/OpenWorldMap"]
CUE_FOLDER = "/Game/MortarSim/Cues"
SKIP_FOLDERS = ("/Game/__ExternalActors__", "/Game/__ExternalObjects__", "/Game/Developers", "/Game/Collections")

DELETE = False   # True: clean up (see the docstring); False: report only
# Only unused assets under these are deleted (the reviewed clean-up: template leftovers, Quinn, the body rig,
# hand-painting grass types, the old trajectory dot material).
DELETE_ONLY_UNDER = (
    "/Game/FirstPerson/", "/Game/Input/", "/Game/LevelPrototyping/", "/Game/Characters/Mannequins/",
    "/Game/Art/Foliage/Grass/", "/Game/MortarSim/Materials/M_TrajectoryDot",
)
# Unused by the game but read by our setup scripts: never deleted.
KEEP = {
    "/Game/Art/Weapons/Mortar/SM_Mortar_Source",                  # split_station_meshes.py
    "/Game/Art/Optics/ObserverCamera/SM_ObserverCamera_Source",   # split_station_meshes.py
    "/Game/FirstPerson/Blueprints/BP_FirstPersonCharacter",       # create_mortarsim_assets.py copies its meshes
    "/Game/Input/IMC_Default",                                    # create_mortarsim_assets.py copies its mappings
    "/Game/Art/Foliage/Grass/WildGrass/FT_WildGrass_A",           # template for new foliage types (setup_rocks.py, ...)
}

registry = unreal.AssetRegistryHelpers.get_asset_registry()
content_dir = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir())
config_dir = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_config_dir())
report_path = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "UnusedAssets.txt")


def log(message):
    unreal.log(PREFIX + message)


def file_size(package_name):
    relative = package_name[len("/Game/"):]
    total = 0
    for extension in (".uasset", ".umap", ".uexp", ".ubulk"):
        path = os.path.join(content_dir, relative + extension)
        if os.path.exists(path):
            total += os.path.getsize(path)
    return total


registry.search_all_assets(True)
registry.wait_for_completion()

# --- Editor-only links that keep big assets alive ------------------------------------------------------------
if DELETE:
    for asset_data in registry.get_assets_by_path("/Game/Characters", recursive=True):
        if str(asset_data.asset_class_path.asset_name) != "SkeletalMesh":
            continue
        mesh = unreal.EditorAssetLibrary.load_asset(str(asset_data.package_name))
        rig = mesh.get_editor_property("default_animating_rig")
        if rig is not None and str(rig) not in ("", "None"):
            mesh.set_editor_property("default_animating_rig", None)
            unreal.EditorAssetLibrary.save_loaded_asset(mesh, False)
            log("cleared Default Animating Rig on {} (was {})".format(asset_data.asset_name, rig))
    # The registry does not re-read a package's dependencies the moment it is saved: rescan the meshes so this
    # run already sees the rig as free.
    mesh_files = [os.path.join(content_dir, str(a.package_name)[len("/Game/"):] + ".uasset")
                  for a in registry.get_assets_by_path("/Game/Characters", recursive=True)
                  if str(a.asset_class_path.asset_name) == "SkeletalMesh"]
    registry.scan_files_synchronous(mesh_files, True)

options =unreal.AssetRegistryDependencyOptions(include_soft_package_references=True, include_hard_package_references=True)

# --- Roots ------------------------------------------------------------------------------------
roots = {MAP}
for folder in EXTERNAL_FOLDERS:
    for directory, _, files in os.walk(os.path.join(content_dir, folder)):
        for name in files:
            if name.endswith(".uasset"):
                relative = os.path.relpath(os.path.join(directory, name[:-len(".uasset")]), content_dir).replace("\\", "/")
                roots.add("/Game/" + relative)
external_roots = len(roots) - 1
for ini in os.listdir(config_dir):
    if ini.endswith(".ini"):
        with open(os.path.join(config_dir, ini), encoding="utf-8", errors="ignore") as handle:
            for match in re.findall(r"/Game/[A-Za-z0-9_/]+", handle.read()):
                roots.add(match.split(".")[0])
for asset_data in registry.get_assets_by_path(CUE_FOLDER, recursive=True):
    roots.add(str(asset_data.package_name))
log("{} roots ({} World Partition packages of the map)".format(len(roots), external_roots))

# --- Walk the dependency graph -------------------------------------------------------------------
reached = set()
parent = {root: None for root in roots}   # who first reached each package (breadth first: shortest chain)
queue = list(roots)
while queue:
    next_queue = []
    for package in queue:
        if package in reached:
            continue
        reached.add(package)
        for dependency in registry.get_dependencies(package, options) or []:
            dependency = str(dependency)
            if dependency.startswith("/Game/") and dependency not in parent:
                parent[dependency] = package
                next_queue.append(dependency)
    queue = next_queue


def chain(package):
    links = []
    while package is not None:
        links.append(package.rsplit("/", 1)[-1])
        package = parent.get(package)
    return " <- ".join(links)
log("{} /Game packages reached from the roots".format(len(reached)))

# --- Everything else ---------------------------------------------------------------------------------
unused, redirectors = [], []
for asset_data in registry.get_assets_by_path("/Game", recursive=True):
    package = str(asset_data.package_name)
    if package.startswith(SKIP_FOLDERS) or package in reached:
        continue
    entry = (package, str(asset_data.asset_class_path.asset_name), file_size(package))
    (redirectors if entry[1] == "ObjectRedirector" else unused).append(entry)

by_folder = {}
for package, kind, size in unused:
    folder = package.rsplit("/", 1)[0]
    count, total = by_folder.get(folder, (0, 0))
    by_folder[folder] = (count + 1, total + size)

with open(report_path, "w", encoding="utf-8") as report:
    report.write("Unused assets: {} ({:.1f} MB)\n\n".format(len(unused), sum(s for _, _, s in unused) / 1e6))
    report.write("By folder:\n")
    for folder, (count, total) in sorted(by_folder.items(), key=lambda item: -item[1][1]):
        report.write("  {:8.1f} MB  {:4d}  {}\n".format(total / 1e6, count, folder))
    report.write("\nAssets:\n")
    for package, kind, size in sorted(unused):
        report.write("  {:8.2f} MB  {:28s} {}\n".format(size / 1e6, kind, package))
    report.write("\nLargest used assets and what keeps them (first link = the asset, last = the root):\n")
    used = sorted(((file_size(p), p) for p in reached if not p.startswith(SKIP_FOLDERS)), reverse=True)[:40]
    for size, package in used:
        report.write("  {:8.2f} MB  {}\n             {}\n".format(size / 1e6, package, chain(package)))
    report.write("\nRedirectors ({}):\n".format(len(redirectors)))
    for package, _, _ in sorted(redirectors):
        report.write("  {}\n".format(package))

log("{} unused assets, {:.1f} MB; {} redirectors. Full list: {}".format(
    len(unused), sum(s for _, _, s in unused) / 1e6, len(redirectors), report_path))
for folder, (count, total) in sorted(by_folder.items(), key=lambda item: -item[1][1])[:15]:
    log("  {:6.1f} MB  {:3d} assets  {}".format(total / 1e6, count, folder))

# --- Delete (only the reviewed folders, never KEEP) ------------------------------------------------------------
if DELETE:
    lib = unreal.EditorAssetLibrary
    to_delete = [(p, s) for p, _, s in unused if p.startswith(DELETE_ONLY_UNDER) and p not in KEEP]
    report_only = [p for p, _, _ in unused if not p.startswith(DELETE_ONLY_UNDER) and p not in KEEP]
    deleted, freed = [], 0
    # The editor's DeleteAsset FORCE-deletes (it clears references instead of refusing), so check first: an asset
    # may only go if everything that references it goes too. Repeat until stable: dropping one candidate can make
    # the assets it uses ineligible as well. Kept and report-only assets are never in the set, so nothing they
    # use is removed.
    candidates = {p: s for p, s in to_delete}
    # A World Partition map stores its actors as separate packages (__ExternalActors__/<map path>/...). They belong
    # to the map: if the map goes, they go too, so they don't count as outside referencers.
    def external_folders(world):
        return ["/Game/__ExternalActors__" + world[len("/Game"):] + "/", "/Game/__ExternalObjects__" + world[len("/Game"):] + "/"]
    candidate_worlds = [p for p, kind, _ in unused if kind == "World" and p in candidates]
    belongs_to_map = tuple(folder for world in candidate_worlds for folder in external_folders(world))
    blocked = {}
    changed = True
    while changed:
        changed = False
        for package in list(candidates):
            referencers = {str(r) for r in (registry.get_referencers(package, options) or [])} - {package}
            outside = sorted(r for r in referencers if r.startswith("/Game/") and r not in candidates
                             and not r.startswith(belongs_to_map))
            if outside:
                blocked[package] = outside
                del candidates[package]
                changed = True
    for package, size in candidates.items():
        lib.delete_asset(package)
        # Trust the disk, not the return value: an asset the editor cannot load reports "does not exist" and is
        # skipped by DeleteAsset, while its file stays. Those are listed so they can be removed by hand.
        if file_size(package) == 0:
            deleted.append(package)
            freed += size
    remaining = [(p, s) for p, s in to_delete if p not in deleted]
    # The deleted maps' actor files: nothing loads them any more, remove them from disk.
    import shutil
    for world in [w for w in candidate_worlds if w in deleted]:
        for folder in external_folders(world):
            path = os.path.join(content_dir, folder[len("/Game/"):])
            if os.path.isdir(path):
                count = sum(len(files) for _, _, files in os.walk(path))
                shutil.rmtree(path)
                log("removed {} actor files of the deleted map: {}".format(count, folder))
    for package in deleted:
        log("deleted " + package)
    for package, _ in remaining:
        log("NOT deleted: {} ({})".format(package, "referenced by {}".format(blocked[package]) if package in blocked
                                          else "file still on disk: the editor could not load or delete it"))
    for package in report_only:
        log("unused, left alone (outside the reviewed folders): " + package)
    for folder in sorted({p.rsplit("/", 1)[0] for p in deleted}, key=len, reverse=True):
        if lib.does_directory_exist(folder) and not lib.list_assets(folder, recursive=True, include_folder=False):
            lib.delete_directory(folder)
            log("removed empty folder " + folder)
    log("Deleted {} assets, {:.1f} MB freed. Save All, restart the editor and play once before committing.".format(
        len(deleted), freed / 1e6))
