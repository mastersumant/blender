"""
Car drive -> explode -> explain -> reassemble. 30 seconds at 30 fps.
In Blender: Scripting tab > Open this file > Run Script (Alt+P), then press Space in the 3D view.
WARNING: it deletes everything in the current file, so use a new, empty project.
"""
import bpy, math

# ===== 1. SETTINGS: change these first =====
FPS = 30
DURATION = 30
EXPLODE_AT, EXPLODE_END = 9, 11
BACK_AT, BACK_END = 25, 27
SPEED = 9
TALK = [("engine", "Engine - creates power"),
        ("drive", "Drivetrain - sends power to wheels"),
        ("cooling", "Radiator - removes heat"),
        ("wheels", "Wheels and brakes"),
        ("exhaust", "Exhaust - removes burnt gases"),
        ("body", "Body panels - shape and safety")]

# ===== 2. CLEAN SCENE =====
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
scene = bpy.context.scene
scene.render.fps = FPS
scene.frame_start, scene.frame_end = 1, DURATION * FPS
scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
bpy.context.preferences.edit.keyframe_new_interpolation_type = 'LINEAR'

def material(name, rgb):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*rgb, 1)
    bsdf.inputs["Roughness"].default_value = 0.4
    m.diffuse_color = (*rgb, 1)
    return m

RED = ("red", (0.6, 0.02, 0.02)); SILVER = ("silver", (0.5, 0.55, 0.6))
DARK = ("dark", (0.02, 0.022, 0.025)); GLASS = ("glass", (0.2, 0.5, 0.8))
GOLD = ("gold", (0.7, 0.35, 0.03)); BLUE = ("blue", (0.03, 0.15, 0.6))
BROWN = ("brown", (0.1, 0.03, 0.015)); GREEN = ("green", (0.05, 0.25, 0.12))
WHITE = ("white", (0.8, 0.8, 0.8)); ROAD = ("road", (0.035, 0.037, 0.04))

# Note: in Blender Z is up. x = front/back, y = left/right.
def finish(obj, name, color):
    obj.name = name
    obj.data.materials.append(material(*color))
    return obj

def box(name, size, pos, color):
    bpy.ops.mesh.primitive_cube_add(size=1, location=pos)
    o = bpy.context.object
    o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish(o, name, color)

def cyl(name, radius, length, pos, color, axis="Z"):
    rot = {"X": (0, math.pi/2, 0), "Y": (math.pi/2, 0, 0), "Z": (0, 0, 0)}[axis]
    bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=length, location=pos, rotation=rot, vertices=32)
    return finish(bpy.context.object, name, color)

# ===== 3. CAR PARTS: (object, group, home position, fly offset) =====
parts, wheels = [], []
def add(group, obj, fly):
    parts.append((obj, group, tuple(obj.location), fly))
    return obj

for y in (-.6, .6):
    add("frame", box("rail", (4.2, .14, .12), (0, y, .55), DARK), (0, y*.4, 0))
add("body", box("hood", (1.4, 1.75, .14), (1.45, 0, 1.2), RED), (1.4, 0, 2.6))
add("body", box("boot", (1.0, 1.75, .14), (-1.75, 0, 1.2), RED), (-1.4, 0, 2.4))
add("body", box("roof", (1.6, 1.6, .1), (-.35, 0, 1.95), RED), (0, 0, 3.2))
for s in (-1, 1):
    add("body", box("door", (1.7, .08, .6), (-.25, s*.9, .92), RED), (0, s*2.4, .9))
    add("body", box("front_fender", (1.2, .1, .55), (1.55, s*.9, .92), RED), (1.1, s*1.8, 1.1))
    add("body", box("rear_fender", (1.2, .1, .55), (-1.7, s*.9, .92), RED), (-1.1, s*1.8, 1.1))
    add("body", box("side_glass", (1.5, .04, .5), (-.35, s*.8, 1.6), GLASS), (0, s*1.9, 1.9))
add("body", box("front_bumper", (.18, 1.85, .4), (2.2, 0, .78), SILVER), (2.6, 0, 0))
add("body", box("rear_bumper", (.18, 1.85, .4), (-2.3, 0, .78), SILVER), (-2.2, 0, 0))

add("engine", box("engine_block", (.75, .7, .45), (1.45, 0, .85), SILVER), (.5, 0, 1.55))
for i in range(4):
    add("engine", cyl("cylinder_head", .09, .25, (1.18+i*.18, 0, 1.11), GOLD), (.5+(i-1.5)*.15, 0, 2.05))
add("cooling", box("radiator", (.1, 1.2, .5), (2.02, 0, .88), BLUE), (1.9, 0, 1.1))
add("drive", cyl("gearbox", .22, .55, (.75, 0, .7), GOLD, "X"), (.2, -1.6, .9))
add("drive", cyl("drive_shaft", .07, 1.9, (-.45, 0, .55), SILVER, "X"), (0, -2.0, .55))
for x in (-1.45, 1.45):
    add("drive", cyl("axle", .05, 1.8, (x, 0, .45), DARK, "Y"), (0, 0, .25))
add("exhaust", cyl("exhaust_pipe", .08, 3.3, (-.75, .4, .42), SILVER, "X"), (0, 2.3, .2))
add("exhaust", cyl("muffler", .17, .8, (-1.9, .4, .45), DARK, "X"), (-1, 2.3, .3))
add("fuel", box("fuel_tank", (.7, .9, .3), (-1.9, -.1, .8), GREEN), (-1.8, 0, 1.5))
for y in (-.42, .42):
    add("interior", box("seat_base", (.55, .55, .16), (-.35, y, .78), BROWN), (-.2, y*1.5, 1.25))
    add("interior", box("seat_back", (.14, .55, .75), (-.68, y, 1.18), BROWN), (-.6, y*1.5, 1.45))

for x in (-1.45, 1.45):
    for s in (-1, 1):
        bpy.ops.mesh.primitive_torus_add(major_radius=.32, minor_radius=.13,
                                         location=(x, s, .45), rotation=(math.pi/2, 0, 0))
        tyre = finish(bpy.context.object, "tyre", DARK)
        # bake the rotation so that rotating around Y now spins the wheel
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
        for i in range(3):
            spoke = box("spoke", (.42, .14, .06), (x, s, .45), SILVER)
            spoke.rotation_euler.y = i * math.pi/3
            spoke.parent = tyre
            spoke.location = (0, 0, 0)
        add("wheels", tyre, (x*.35, s*1.9, 0))
        wheels.append(tyre)
        add("wheels", cyl("brake_disc", .22, .05, (x, s*.82, .45), RED, "Y"), (x*.2, s*1.1, 0))

# ===== 4. ROAD =====
box("ground", (200, 200, .02), (0, 0, -.06), ("grass", (0.07, 0.2, 0.04)))
box("road", (200, 9, .02), (0, 0, -.03), ROAD)
dashes = [(box("dash", (2, .18, .01), (0, 0, 0), WHITE), i*4) for i in range(20)]

# ===== 5. CAMERA, LIGHT, SKY =====
target = bpy.data.objects.new("camera_target", None); scene.collection.objects.link(target)
cam = bpy.data.objects.new("camera", bpy.data.cameras.new("camera")); scene.collection.objects.link(cam)
cam.data.lens = 45
scene.camera = cam
look = cam.constraints.new('TRACK_TO')
look.target, look.track_axis, look.up_axis = target, 'TRACK_NEGATIVE_Z', 'UP_Y'
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", 'SUN')); scene.collection.objects.link(sun)
sun.data.energy = 3
sun.rotation_euler = (math.radians(35), math.radians(20), 0)
world = scene.world or bpy.data.worlds.new("sky")
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.45, 0.62, 0.8, 1)

# labels are attached to the camera so they stay at the bottom of the screen
labels = []
for _, text in TALK:
    curve = bpy.data.curves.new("label", 'FONT')
    curve.body, curve.align_x, curve.size = text, 'CENTER', .035
    label = bpy.data.objects.new("label", curve); scene.collection.objects.link(label)
    label.parent = cam
    label.location = (0, -.17, -1)
    curve.materials.append(material("label_yellow", (1.0, 0.7, 0.05)))
    labels.append(label)


# ===== 6. ANIMATION: one keyframe per frame, all driven by time t =====
def ease(x):
    x = min(1, max(0, x))
    return x*x*(3 - 2*x)

def distance(t):
    burst = EXPLODE_END - EXPLODE_AT
    if t < EXPLODE_AT:
        return SPEED*t
    u = min(t, EXPLODE_END) - EXPLODE_AT
    d = SPEED*EXPLODE_AT + SPEED*(u - u*u/(2*burst))
    if t > BACK_END:
        d += SPEED*(t - BACK_END)
    return d

slot = (BACK_AT - EXPLODE_END) / len(TALK)
for frame in range(1, DURATION*FPS + 1):
    t = (frame - 1) / FPS
    k = ease((t-EXPLODE_AT)/(EXPLODE_END-EXPLODE_AT)) - ease((t-BACK_AT)/(BACK_END-BACK_AT))
    d = distance(t)
    active = int((t-EXPLODE_END)//slot) if EXPLODE_END <= t < BACK_AT else -1

    for obj, group, home, fly in parts:
        obj.location = [home[i] + fly[i]*k for i in range(3)]
        obj.keyframe_insert("location", frame=frame)
        hot = active >= 0 and group == TALK[active][0]
        s = 1 + (0.12*abs(math.sin(t*5)) if hot else 0)
        obj.scale = (s, s, s)
        obj.keyframe_insert("scale", frame=frame)
    for w in wheels:
        w.rotation_euler.y = d/.45
        w.keyframe_insert("rotation_euler", frame=frame)
    for obj, x0 in dashes:
        obj.location.x = (x0 - d) % 80 - 40
        obj.keyframe_insert("location", frame=frame)
    for n, label in enumerate(labels):
        label.hide_viewport = label.hide_render = (n != active)
        label.keyframe_insert("hide_viewport", frame=frame)
        label.keyframe_insert("hide_render", frame=frame)

    a = .75 + (t/DURATION)*.35
    r = 9.5 + k*5
    cam.location = (math.sin(a)*r, -math.cos(a)*r, 3 + k*2.5)
    cam.keyframe_insert("location", frame=frame)
    target.location = (0, 0, 1 + k*.7)
    target.keyframe_insert("location", frame=frame)

# ===== 7. VIDEO OUTPUT (then use menu Render > Render Animation) =====
img = scene.render.image_settings
if hasattr(img, "media_type"):          # Blender 5.x
    img.media_type = 'VIDEO'
img.file_format = 'FFMPEG'
scene.render.ffmpeg.format = 'MPEG4'
scene.render.ffmpeg.codec = 'H264'
scene.render.filepath = "//car_explode_"
scene.frame_set(1)
print("Done. Press Space to play.")
