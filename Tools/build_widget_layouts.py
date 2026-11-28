"""
Builds the starting layouts of the three Widget Blueprints (run headless, editor closed):

    UnrealEditor-Cmd.exe MortarSim.uproject -run=pythonscript -script="<full path>\\Tools\\build_widget_layouts.py" -unattended -NullRHI

- Uses UWidgetBlueprintBuilderLibrary (editor module MortarSimEditor) for the parts Python can't reach.
- Only builds a Widget Blueprint whose tree is EMPTY, so it never overwrites a layout you already tuned.
  To rebuild one from scratch, delete all its widgets in the designer (or delete the asset) and run again.
- Widget names that the C++ binds (BindWidget) must not change.
"""
import unreal

lib = unreal.EditorAssetLibrary
builder = unreal.WidgetBlueprintBuilderLibrary
layout = unreal.WidgetLayoutLibrary
UI_DIR = "/Game/MortarSim/UI"
MASK_MATERIAL = "/Game/MortarSim/Materials/M_BinocularMask"

PANEL_COLOR = unreal.LinearColor(0.02, 0.03, 0.02, 0.78)
ACCENT_COLOR = unreal.LinearColor(1.0, 0.75, 0.1, 1.0)
CROSSHAIR_COLOR = unreal.LinearColor(1.0, 0.15, 0.1, 0.9)
SHADOW_COLOR = unreal.LinearColor(0.0, 0.0, 0.0, 0.8)


def log(message):
    unreal.log("[WidgetLayout] " + message)


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def add(blueprint, widget_class, name, parent=None, bound=False):
    widget = builder.add_widget(blueprint, widget_class, name, parent, bound)
    if widget is None:
        raise RuntimeError("Could not create {} in {}".format(name, blueprint.get_name()))
    return widget


def style_text(text_block, text, size=16, center=False, color=None):
    text_block.set_text(unreal.Text(text))
    font = text_block.get_editor_property("font")
    font.set_editor_property("size", size)
    text_block.set_editor_property("font", font)
    text_block.set_shadow_offset(unreal.Vector2D(1.0, 1.0))
    text_block.set_shadow_color_and_opacity(SHADOW_COLOR)
    if center:
        text_block.set_editor_property("justification", unreal.TextJustify.CENTER)
    if color is not None:
        slate_color = unreal.SlateColor()
        slate_color.set_editor_property("specified_color", color)
        text_block.set_color_and_opacity(slate_color)


def place_on_canvas(widget, anchor, alignment, position=(0.0, 0.0), size=None):
    """anchor/alignment: (x, y) in 0..1. size=None means 'size to content'."""
    slot = layout.slot_as_canvas_slot(widget)
    point = unreal.Vector2D(anchor[0], anchor[1])
    slot.set_anchors(unreal.Anchors(minimum=point, maximum=point))
    slot.set_alignment(unreal.Vector2D(alignment[0], alignment[1]))
    slot.set_position(unreal.Vector2D(position[0], position[1]))
    if size is None:
        slot.set_auto_size(True)
    else:
        slot.set_size(unreal.Vector2D(size[0], size[1]))
    return slot


def fill_canvas(widget):
    slot = layout.slot_as_canvas_slot(widget)
    slot.set_anchors(unreal.Anchors(minimum=unreal.Vector2D(0.0, 0.0), maximum=unreal.Vector2D(1.0, 1.0)))
    slot.set_offsets(unreal.Margin(0.0, 0.0, 0.0, 0.0))


def stack(widget, top=4.0, bottom=4.0):
    """Vertical box child: full width, a little space above and below."""
    slot = layout.slot_as_vertical_box_slot(widget)
    slot.set_padding(unreal.Margin(0.0, top, 0.0, bottom))
    slot.set_horizontal_alignment(unreal.HorizontalAlignment.H_ALIGN_FILL)
    return slot


def begin(name):
    blueprint = lib.load_asset(UI_DIR + "/" + name)
    if blueprint is None:
        log("MISSING " + name + " (run create_mortarsim_assets.py first)")
        return None
    if not builder.is_widget_tree_empty(blueprint):
        log("SKIP {} (already has widgets; delete them to rebuild)".format(name))
        return None
    return blueprint


def finish(blueprint):
    unreal.BlueprintEditorLibrary.compile_blueprint(blueprint)
    lib.save_loaded_asset(blueprint)
    log("BUILT " + blueprint.get_name())


# ---------------------------------------------------------------------------
# WBP_InteractionPrompt: one line of text at the bottom centre
# ---------------------------------------------------------------------------

blueprint = begin("WBP_InteractionPrompt")
if blueprint:
    root = add(blueprint, unreal.CanvasPanel, "RootCanvas")
    prompt = add(blueprint, unreal.TextBlock, "PromptText", root, bound=True)
    style_text(prompt, "Press F to operate", size=22, center=True)
    place_on_canvas(prompt, anchor=(0.5, 1.0), alignment=(0.5, 1.0), position=(0.0, -140.0))
    finish(blueprint)

# ---------------------------------------------------------------------------
# WBP_MortarUI: control panel on the right side
# ---------------------------------------------------------------------------

blueprint = begin("WBP_MortarUI")
if blueprint:
    root = add(blueprint, unreal.CanvasPanel, "RootCanvas")

    panel = add(blueprint, unreal.Border, "ControlPanel", root)
    panel.set_brush_color(PANEL_COLOR)
    panel.set_padding(unreal.Margin(18.0, 14.0, 18.0, 16.0))
    place_on_canvas(panel, anchor=(1.0, 0.5), alignment=(1.0, 0.5), position=(-32.0, 0.0), size=(360.0, 520.0))

    rows = add(blueprint, unreal.VerticalBox, "ControlRows", panel)

    title = add(blueprint, unreal.TextBlock, "TitleText", rows)
    style_text(title, "HAVAN / MORTAR", size=22, color=ACCENT_COLOR)
    stack(title, top=0.0, bottom=10.0)

    speed_label = add(blueprint, unreal.TextBlock, "LaunchSpeedLabel", rows)
    style_text(speed_label, "Initial speed (m/s)", size=14)
    stack(speed_label)

    speed = add(blueprint, unreal.SpinBox, "LaunchSpeedSpinBox", rows, bound=True)
    speed.set_editor_property("delta", 1.0)            # whole m/s steps when dragging
    stack(speed, bottom=10.0)

    pitch_text = add(blueprint, unreal.TextBlock, "PitchValueText", rows, bound=True)
    style_text(pitch_text, "Pitch: 45.0 deg", size=16)
    stack(pitch_text)

    pitch = add(blueprint, unreal.Slider, "PitchSlider", rows, bound=True)
    pitch.set_editor_property("is_focusable", False)   # arrow keys must keep turning the mortar
    pitch.set_editor_property("step_size", 0.5)
    stack(pitch, bottom=10.0)

    yaw_text = add(blueprint, unreal.TextBlock, "YawValueText", rows, bound=True)
    style_text(yaw_text, "Yaw: 0.0 deg   (Left / Right arrows)", size=16)
    stack(yaw_text, bottom=12.0)

    fire = add(blueprint, unreal.Button, "FireButton", rows, bound=True)
    fire.set_editor_property("is_focusable", False)    # Space must not also "click" the button
    fire.set_background_color(unreal.LinearColor(0.75, 0.12, 0.08, 1.0))
    fire_label = add(blueprint, unreal.TextBlock, "FireButtonText", fire)
    style_text(fire_label, "ATES ET / FIRE  (Space)", size=18, center=True)
    stack(fire, top=4.0, bottom=16.0)

    target_title = add(blueprint, unreal.TextBlock, "TargetTitleText", rows)
    style_text(target_title, "TARGET (from observer)", size=14, color=ACCENT_COLOR)
    stack(target_title)

    target_coordinates = add(blueprint, unreal.TextBlock, "TargetCoordinatesText", rows, bound=True)
    style_text(target_coordinates, "Target: waiting for observer", size=14)
    target_coordinates.set_auto_wrap_text(True)
    stack(target_coordinates)

    target_distance = add(blueprint, unreal.TextBlock, "TargetDistanceText", rows, bound=True)
    style_text(target_distance, "", size=14)
    stack(target_distance)

    hint = add(blueprint, unreal.TextBlock, "ExitHintText", rows)
    style_text(hint, "F: leave the mortar", size=12)
    stack(hint, top=12.0)

    finish(blueprint)

# ---------------------------------------------------------------------------
# WBP_ForwardObserverUI: scope mask, crosshair, read-outs at the bottom
# ---------------------------------------------------------------------------

blueprint = begin("WBP_ForwardObserverUI")
if blueprint:
    root = add(blueprint, unreal.CanvasPanel, "RootCanvas")

    mask = add(blueprint, unreal.Image, "ScopeMask", root)
    mask_material = lib.load_asset(MASK_MATERIAL)
    if mask_material:
        mask.set_brush_from_material(mask_material)
    mask.set_visibility(unreal.SlateVisibility.HIT_TEST_INVISIBLE)
    fill_canvas(mask)

    for name, size in (("CrosshairHorizontal", (40.0, 2.0)), ("CrosshairVertical", (2.0, 40.0))):
        line = add(blueprint, unreal.Image, name, root)
        line.set_color_and_opacity(CROSSHAIR_COLOR)
        line.set_visibility(unreal.SlateVisibility.HIT_TEST_INVISIBLE)
        place_on_canvas(line, anchor=(0.5, 0.5), alignment=(0.5, 0.5), size=size)

    readouts = add(blueprint, unreal.VerticalBox, "Readouts", root)
    place_on_canvas(readouts, anchor=(0.5, 1.0), alignment=(0.5, 1.0), position=(0.0, -40.0))

    for name, text, size in (("LookAtCoordinatesText", "Out of range", 18),
                             ("LookAtDistanceText", "", 18),
                             ("ZoomText", "FOV: 20.0 deg  (mouse wheel)", 14),
                             ("MarkedTargetText", "Press L to mark a target", 16)):
        text_block = add(blueprint, unreal.TextBlock, name, readouts, bound=True)
        style_text(text_block, text, size=size, center=True)
        stack(text_block, top=2.0, bottom=2.0)

    hint = add(blueprint, unreal.TextBlock, "ControlsHintText", readouts)
    style_text(hint, "Mouse: look   Wheel or Q / E: zoom   L: mark   C: clear   F: leave", size=12, center=True, color=ACCENT_COLOR)
    stack(hint, top=8.0)

    finish(blueprint)

# ---------------------------------------------------------------------------
# WBP_TargetIndicator: diamond + distance over the marked target (the C++ moves it every frame)
# ---------------------------------------------------------------------------

blueprint = begin("WBP_TargetIndicator")
if blueprint:
    root = add(blueprint, unreal.CanvasPanel, "RootCanvas")

    indicator = add(blueprint, unreal.VerticalBox, "TargetIndicator", root, bound=True)
    indicator.set_visibility(unreal.SlateVisibility.HIT_TEST_INVISIBLE)
    # Top-left anchor: the code places it with a render translation in screen units.
    # Alignment puts the diamond (not the middle of the whole box) on the target.
    place_on_canvas(indicator, anchor=(0.0, 0.0), alignment=(0.5, 0.25))

    icon = add(blueprint, unreal.Image, "TargetIndicatorIcon", indicator)
    icon.set_desired_size_override(unreal.Vector2D(18.0, 18.0))
    icon.set_color_and_opacity(CROSSHAIR_COLOR)
    icon.set_render_transform_angle(45.0)          # a square turned 45 degrees reads as a diamond
    icon_slot = layout.slot_as_vertical_box_slot(icon)
    icon_slot.set_horizontal_alignment(unreal.HorizontalAlignment.H_ALIGN_CENTER)
    icon_slot.set_padding(unreal.Margin(0.0, 0.0, 0.0, 6.0))

    label = add(blueprint, unreal.TextBlock, "TargetIndicatorText", indicator, bound=True)
    style_text(label, "TARGET 0 m", size=16, center=True, color=CROSSHAIR_COLOR)
    layout.slot_as_vertical_box_slot(label).set_horizontal_alignment(unreal.HorizontalAlignment.H_ALIGN_CENTER)

    finish(blueprint)

log("Done.")
