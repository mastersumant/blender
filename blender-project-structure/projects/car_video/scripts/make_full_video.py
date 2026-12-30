"""
MAKE FULL VIDEO: joins all part files into one timeline that plays in the Layout view.
1. Keep this script in scripts/; it reads ../parts and writes ../full.
2. In Blender: File > New > General (do not save), Scripting tab, open this script, press Alt+P.
It creates 00_full_video.blend and does not change your part files.
Run it again (in a new file) after you edit any part.
"""
import bpy, os, glob

FPS = 24
ORDER = ["01-02", "03", "04", "05", "06", "07", "08", "09"]

def folder():
    space = getattr(bpy.context, "space_data", None)
    if space and getattr(space, "text", None) and space.text.filepath:
        return os.path.dirname(bpy.path.abspath(space.text.filepath))
    for t in bpy.data.texts:
        if t.filepath and t.filepath.endswith("make_full_video.py"):
            return os.path.dirname(bpy.path.abspath(t.filepath))
    if "__file__" in globals():
        return os.path.dirname(os.path.abspath(__file__))
    raise RuntimeError("Open this script from disk with Text > Open, then run it")

PROJECT = os.path.dirname(folder())
FOLDER = os.path.join(PROJECT, "parts")
if bpy.data.filepath:
    raise RuntimeError("Use File > New > General first, so no saved work is touched")

def part_file(prefix):
    found = sorted(glob.glob(os.path.join(FOLDER, prefix + "_*.blend")))
    if not found:
        raise RuntimeError("No file starting with '%s_' in %s" % (prefix, FOLDER))
    cutaway = [f for f in found if "cutaway" in f]
    return (cutaway or found)[0]

files = [part_file(p) for p in ORDER]        # check all files exist before doing anything

def fcurves(action):
    if hasattr(action, "layers"):
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    yield from bag.fcurves
    else:
        yield from action.fcurves

def retime(actions, factor):
    """Stretch keyframes so a 12 fps part plays at the same speed at 24 fps."""
    for action in actions:
        for curve in fcurves(action):
            for k in curve.keyframe_points:
                for point in (k.co, k.handle_left, k.handle_right):
                    point.x = (point.x - 1)*factor + 1
            curve.update()

old_scenes = list(bpy.data.scenes)
parts = []
for path in files:
    before = set(bpy.data.actions)
    with bpy.data.libraries.load(path, link=False) as (source, target):
        target.scenes = source.scenes[:1]
    scene = target.scenes[0]
    scene.name = os.path.splitext(os.path.basename(path))[0]
    factor = FPS / scene.render.fps
    length = scene.frame_end
    if factor != 1:
        retime(set(bpy.data.actions) - before, factor)
        length = round(scene.frame_end * factor)
        for marker in scene.timeline_markers:
            marker.frame = round((marker.frame - 1)*factor) + 1
    scene.render.fps = FPS
    scene.frame_start, scene.frame_end = 1, length
    scene.render.resolution_x, scene.render.resolution_y = 1280, 720
    scene.render.resolution_percentage = 100
    parts.append(scene)
    print("added", scene.name, round(length/FPS, 1), "seconds")

# ---------- merge every part into one scene, so it plays in the Layout view ----------
GAP = 420           # parts stand apart in two rows, so each camera sees only its own part

def animated(scene):
    """All actions used by the objects, materials and cameras of one scene."""
    blocks = []
    for o in scene.objects:
        blocks += [o, o.data]
        for slot in o.material_slots:
            if slot.material:
                blocks += [slot.material, slot.material.node_tree]
    return {b.animation_data.action for b in blocks
            if b is not None and getattr(b, "animation_data", None) and b.animation_data.action}

master = bpy.data.scenes.new("00 Full video")
world = bpy.data.worlds.new("full video sky")
master.world = world
world.use_nodes = True
background = world.node_tree.nodes["Background"]
start, sun_kept = 1, False
for number, scene in enumerate(parts):
    offsets = ((number % 4 - 1.5)*GAP, (number // 4 - 0.5)*GAP)      # x, y
    shift = start - 1
    actions = animated(scene)
    objects = list(scene.collection.all_objects)
    for action in actions:
        for curve in fcurves(action):
            for k in curve.keyframe_points:
                k.co.x += shift
                k.handle_left.x += shift
                k.handle_right.x += shift
            curve.update()
    for o in objects:
        if o.parent is not None:
            continue
        ad = o.animation_data
        for axis, offset in enumerate(offsets):
            moving = False
            if ad and ad.action:
                for curve in fcurves(ad.action):
                    if curve.data_path == "location" and curve.array_index == axis:
                        for k in curve.keyframe_points:
                            k.co.y += offset
                            k.handle_left.y += offset
                            k.handle_right.y += offset
                        curve.update()
                        moving = True
            if not moving:
                o.location[axis] += offset
    if scene.camera:
        scene.camera.data.clip_end = 200        # never see as far as the next part

    holder = bpy.data.collections.new(scene.name)
    master.collection.children.link(holder)
    for o in objects:
        if o.type == 'LIGHT' and o.data.type == 'SUN':
            if sun_kept:                       # one sun is enough for all parts
                bpy.data.objects.remove(o, do_unlink=True)
                continue
            sun_kept = True
        holder.objects.link(o)

    marker = master.timeline_markers.new(scene.name, frame=start)
    marker.camera = scene.camera               # switches the camera automatically

    sky = tuple(scene.world.color) if scene.world else (0.3, 0.45, 0.66)
    end = start + scene.frame_end - 1
    for frame in (start, end):
        world.color = sky
        world.keyframe_insert("color", frame=frame)
        background.inputs["Color"].default_value = (*sky, 1)
        background.inputs["Color"].keyframe_insert("default_value", frame=frame)
    if number == 0:
        master.camera = scene.camera
    start = end + 1

first = parts[0]
r = master.render
r.engine = first.render.engine
r.fps = FPS
r.resolution_x, r.resolution_y = 1280, 720          # change to 1920, 1080 for the final export
master.frame_start, master.frame_end = 1, start - 1
master.sync_mode = 'FRAME_DROP'                     # keep real speed on a slower computer
master.view_settings.view_transform = 'Standard'
master.view_settings.exposure = first.view_settings.exposure
shade = master.display.shading
shade.light, shade.color_type, shade.show_shadows, shade.show_cavity = 'STUDIO', 'MATERIAL', False, True
shade.background_type = 'WORLD'
if hasattr(r.image_settings, "media_type"):
    r.image_settings.media_type = 'VIDEO'
r.image_settings.file_format = 'FFMPEG'
r.ffmpeg.format, r.ffmpeg.codec, r.ffmpeg.audio_codec = 'MPEG4', 'H264', 'AAC'
r.filepath = "//../renders/full_video_"

window = bpy.context.window
if window:
    window.scene = master
    if "Layout" in bpy.data.workspaces:
        window.workspace = bpy.data.workspaces["Layout"]
for screen in bpy.data.screens:                      # camera view with colours, ready to play
    for area in screen.areas:
        if area.type == 'VIEW_3D':
            space = area.spaces.active
            space.shading.type = 'SOLID'
            space.shading.light, space.shading.color_type = 'STUDIO', 'MATERIAL'
            space.shading.background_type = 'WORLD'
            space.overlay.show_overlays = False
            space.region_3d.view_perspective = 'CAMERA'
for scene in list(bpy.data.scenes):
    if scene != master:
        bpy.data.scenes.remove(scene)
master.frame_set(1)

output = os.path.join(PROJECT, "full", "00_full_video.blend")
os.makedirs(os.path.dirname(output), exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=output)
print("Saved", output, "-", round((start - 1)/FPS), "seconds in total")