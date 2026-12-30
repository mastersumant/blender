"""
CLUTCH VISUAL: adds a large animated clutch and gearbox diagram to 04_clutch.blend.
Open 04_clutch.blend, open this script in the Scripting tab, press Alt+P, then save.
Safe to run again: it rebuilds only the diagram and the subtitles.
The first two sentences stay on the 3D car. The diagram starts at the third.
"""
import bpy, math
from mathutils import Vector

EXPLANATION = """# Part 4: Clutch
# seconds | sentence   (the diagram follows these times when you run clutch_visual.py)
7.7 | At the end of the crankshaft is the flywheel, a heavy disc that keeps the rotation smooth.
9.3 | Next to it sit the clutch disc and the pressure plate, a spring-loaded plate that clamps the disc against the flywheel.
8.0 | Pedal up: springs clamp the disc to the flywheel, so the engine turns the gearbox input shaft.
8.0 | Pedal pressed: the clamp releases. The engine keeps spinning, but it is now separated from the shaft.
10.0 | In neutral, no gear is locked to the output shaft, so no engine power reaches the wheels, even with the pedal up.
7.0 | To move off, press the pedal and select first gear. The collar locks that gear to the output shaft.
11.0 | Now release gently. The clutch's job here is to match speeds: the disc slips while the two sides come together.
8.0 | Once engine and shaft turn at the same speed, the clutch locks. Through the gear, the engine now drives the wheels.
"""

scene = bpy.context.scene
cam = scene.camera
fps = scene.render.fps
text_block = bpy.data.texts.get("EXPLANATION") or bpy.data.texts.new("EXPLANATION")
if "Pedal up:" not in text_block.as_string():          # keep your own later edits
    text_block.clear()
    text_block.write(EXPLANATION)
rows = [l.split("|", 1) for l in text_block.as_string().splitlines() if l.strip() and not l.startswith("#")]
if len(rows) != 8:
    raise RuntimeError("The diagram expects 8 sentences in EXPLANATION")
starts, clock = [], 0.0
for secs, _ in rows:
    starts.append(clock)
    clock += float(secs)
starts.append(clock)
exec(compile(bpy.data.texts["APPLY_EXPLANATION.py"].as_string(), "apply", "exec"), {})
END = scene.frame_end
frame_of = lambda seconds: min(END, int(seconds*fps) + 1)
CUT = frame_of(starts[2])

# ---------- clean up an earlier run ----------
NAME = "45 Clutch diagram"
old = bpy.data.collections.get(NAME)
if old:
    for o in list(old.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    bpy.data.collections.remove(old)
for m in [m for m in bpy.data.materials if m.name.startswith("cd ")]:
    bpy.data.materials.remove(m)
col = bpy.data.collections.new(NAME)
scene.collection.children.link(col)

Z = 40.0                                  # the diagram floats high above the street

def mat(name, rgb):
    m = bpy.data.materials.get("cd " + name)
    if not m:
        m = bpy.data.materials.new("cd " + name)
        m.diffuse_color = (*rgb, 1)
        m.roughness = 0.5
    return m

ORANGE, GREY, WHITE = (0.85, 0.28, 0.02), (0.23, 0.25, 0.28), (0.85, 0.85, 0.85)
white, dim, dark = mat("white", WHITE), mat("dim", (0.4, 0.45, 0.5)), mat("dark", (0.04, 0.045, 0.055))
steel, iron, brown = mat("steel", (0.45, 0.47, 0.5)), mat("iron", (0.16, 0.17, 0.19)), mat("friction", (0.2, 0.07, 0.03))
eng, inp, out = mat("engine power", ORANGE), mat("input power", ORANGE), mat("output power", GREY)
green, red, blue = mat("green", (0.05, 0.55, 0.15)), mat("red", (0.7, 0.04, 0.03)), mat("blue", (0.03, 0.3, 0.8))

def add(o, parent=None):
    col.objects.link(o)
    if parent:
        o.parent = parent
    return o

def empty(name, pos, parent=None):
    o = add(bpy.data.objects.new(name, None), parent)
    o.location = pos
    o.empty_display_size = 0.1
    return o

def mesh(name, verts, faces, m, pos, parent=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.materials.append(m)
    o = add(bpy.data.objects.new(name, me), parent)
    o.location = pos
    return o

def box(name, size, pos, m, parent=None):
    x, y, z = (s/2 for s in size)
    v = [(a, b, c) for a in (-x, x) for b in (-y, y) for c in (-z, z)]
    f = [(0,1,3,2), (4,6,7,5), (0,4,5,1), (2,3,7,6), (0,2,6,4), (1,5,7,3)]
    return mesh(name, v, f, m, pos, parent)

def wheel(name, r, width, pos, m, parent=None, stripes=8):
    """A cylinder lying along X, with stripes so that you can see it turning."""
    n = 40
    v = [(x, r*math.sin(2*math.pi*i/n), r*math.cos(2*math.pi*i/n)) for x in (-width/2, width/2) for i in range(n)]
    f = [(i, i+n, (i+1) % n + n, (i+1) % n) for i in range(n)]
    f += [tuple(range(n)), tuple(range(2*n-1, n-1, -1))]
    o = mesh(name, v, f, m, pos, parent)
    for k in range(stripes):
        a = 2*math.pi*k/stripes
        s = box(name + " stripe", (width*0.9, 0.012, min(0.07, r*0.35)), (0, r*math.sin(a), r*math.cos(a)), white, o)
        s.rotation_euler.x = -a
    return o

def text(body, pos, size=0.2, m=white, align='CENTER', parent=None):
    cu = bpy.data.curves.new("cd text", 'FONT')
    cu.body, cu.size, cu.align_x, cu.align_y = body, size, align, 'CENTER'
    cu.materials.append(m)
    o = add(bpy.data.objects.new("cd " + body.split("\n")[0], cu), parent)
    o.location, o.rotation_euler = pos, (math.pi/2, 0, 0)
    return o

def at(x, z, y=0.0):
    return (x, y, Z + z)

def show(o, first, last):
    for frame, hidden in ((1, first > 1), (first, False), (last + 1, True)):
        if frame <= END:
            o.hide_viewport = o.hide_render = hidden
            o.keyframe_insert("hide_viewport", frame=frame)
            o.keyframe_insert("hide_render", frame=frame)

# ---------- engine, flywheel, clutch ----------
box("engine block", (1.3, 0.8, 1.5), at(-4.35, 0), iron)
text("ENGINE", at(-4.35, 0, -0.45), 0.24)
wheel("crankshaft", 0.13, 0.75, at(-3.35, 0), eng)
flywheel = wheel("flywheel", 0.95, 0.26, at(-2.85, 0), eng, stripes=14)
disc = wheel("clutch disc", 0.80, 0.14, at(-2.64, 0), brown, stripes=12)
plate = wheel("pressure plate", 0.87, 0.18, at(-2.47, 0), steel, stripes=12)
springs = []
for z in (-0.55, 0.55):
    pts = [(i/48*0.5, 0.11*math.cos(i*math.pi/4), 0.11*math.sin(i*math.pi/4)) for i in range(49)]
    cu = bpy.data.curves.new("cd spring", 'CURVE')
    cu.dimensions, cu.bevel_depth = '3D', 0.022
    sp = cu.splines.new('POLY')
    sp.points.add(len(pts) - 1)
    for p, co in zip(sp.points, pts):
        p.co = (*co, 1)
    cu.materials.append(mat("spring", (0.8, 0.55, 0.02)))
    o = add(bpy.data.objects.new("cd clamp spring", cu))
    o.location = at(-2.36, z, -0.1)
    springs.append(o)
box("clutch cover", (0.08, 0.5, 1.6), at(-1.84, 0, 0.15), dark)

# ---------- gearbox: input gear drives the layshaft; a collar locks the output gear ----------
input_shaft = wheel("input shaft", 0.11, 2.15, at(-1.45, 0), inp, stripes=6)
box("gearbox case", (3.0, 0.1, 2.35), at(0.55, -0.42, 0.55), dark)
text("GEARBOX", at(0.55, -1.62), 0.2, dim)
input_gear = wheel("input gear", 0.42, 0.22, at(-0.45, 0), inp, stripes=10)
layshaft = wheel("layshaft", 0.09, 1.9, at(0.35, -0.9), inp, stripes=6)
lay_in = wheel("layshaft gear A", 0.48, 0.22, at(-0.45, -0.9), inp, stripes=10)
lay_first = wheel("layshaft gear B", 0.30, 0.22, at(0.75, -0.9), inp, stripes=8)
first_gear = wheel("first gear", 0.60, 0.22, at(0.75, 0), inp, stripes=14)
output_shaft = wheel("output shaft", 0.11, 3.5, at(1.95, 0), out, stripes=6)
collar = wheel("collar", 0.27, 0.22, at(1.30, 0), mat("collar", (0.05, 0.5, 0.2)), stripes=6)
tyre = wheel("road wheel", 0.85, 0.45, at(4.1, 0), mat("tyre", (0.03, 0.03, 0.035)), stripes=16)
wheel("hub", 0.3, 0.5, (0, 0, 0), out, tyre, 4)
text("WHEELS", at(4.1, -1.15), 0.24)

# ---------- labels, only while each thing is being talked about ----------
def label(body, x, z, tx, tz, first, last):
    a, b = Vector(at(x, z, -0.75)), Vector(at(tx, tz, -0.75))
    cu = bpy.data.curves.new("cd leader", 'CURVE')
    cu.dimensions, cu.bevel_depth = '3D', 0.008
    sp = cu.splines.new('POLY')
    sp.points.add(1)
    end = a + (b - a)*0.82
    sp.points[0].co, sp.points[1].co = (*a, 1), (*end, 1)
    cu.materials.append(dim)
    for o in (add(bpy.data.objects.new("cd leader", cu)), text(body, b, 0.17)):
        show(o, frame_of(first), frame_of(last) - 1 if last < starts[8] else END)

A, B = starts[2], starts[8]
label("Flywheel", -2.85, -0.9, -3.6, -1.45, A, B)
label("Clutch disc", -2.64, -0.75, -2.5, -1.55, A, B)
label("Pressure plate", -2.47, 0.82, -1.7, 1.2, A, starts[4])
label("Input shaft", -1.45, -0.1, -1.55, -1.15, A, B)
label("First gear\n(spins freely)", 0.75, 0.58, 0.0, 1.3, starts[4], starts[5])
label("Collar\n(in the middle)", 1.30, 0.26, 2.2, 1.15, starts[4], starts[5])
label("Collar locks\nfirst gear", 1.05, 0.26, 2.2, 1.15, starts[5], B)
label("Output shaft", 2.6, -0.1, 2.4, -1.15, starts[4], B)

# ---------- pedal, status and speed bars ----------
for body, first, last in (("Pedal UP", starts[2], starts[3]), ("Pedal PRESSED", starts[3], starts[4]),
                          ("Pedal UP, gear in NEUTRAL", starts[4], starts[5]),
                          ("Pedal PRESSED, select 1st", starts[5], starts[6]),
                          ("Releasing pedal slowly", starts[6], starts[7]), ("Pedal UP, in 1st gear", starts[7], B)):
    show(text(body, at(-4.9, 2.08), 0.25, white, 'LEFT'), frame_of(first), frame_of(last) - 1 if last < B else END)
for body, m, first, last in (("ENGINE CONNECTED TO INPUT SHAFT", green, starts[2], starts[3]),
                             ("ENGINE SEPARATED FROM SHAFT", red, starts[3], starts[4]),
                             ("NEUTRAL: NO DRIVE TO WHEELS", red, starts[4], starts[5]),
                             ("ENGINE SEPARATED FROM SHAFT", red, starts[5], starts[6]),
                             ("SLIPPING: MATCHING SPEEDS", mat("amber", (0.9, 0.55, 0.0)), starts[6], starts[7]),
                             ("LOCKED: POWER TO WHEELS", green, starts[7], B)):
    show(text(body, at(-4.9, 1.72), 0.21, m, 'LEFT'), frame_of(first), frame_of(last) - 1 if last < B else END)

bars = []
for i, (body, m) in enumerate((("Engine", eng), ("Input shaft", blue), ("Wheels", green))):
    z = 2.75 - i*0.3
    text(body, at(2.2, z), 0.18, white, 'RIGHT')
    box("bar track", (2.4, 0.02, 0.17), at(3.6, z, 0.05), dark)
    bar = mesh("speed bar", [(0,0,-0.085), (2.4,0,-0.085), (2.4,0,0.085), (0,0,0.085)], [(0,1,2,3)], m, at(2.4, z, -0.02))
    bars.append(bar)
text("speed (not to scale)", at(3.6, 1.87), 0.13, dim)

# ---------- motion ----------
def smooth(x):
    x = max(0.0, min(1.0, x))
    return x*x*(3 - 2*x)

def ramp(t, t0, length):
    return smooth((t - t0)/length)

RATIO_IN, RATIO_FIRST = 0.42/0.48, 0.30/0.60     # input to layshaft, layshaft to first gear
angle = [0.0, 0.0, 0.0, 0.0]                     # engine, input shaft, first gear, output shaft
s3, s4, s5, s6, s7, s8 = starts[2:8]
for f in range(CUT, END + 1):
    t = (f - 1)/fps
    # pedal: 0 = up (clamped), 1 = pressed (open)
    pedal = ramp(t, s4 + 0.3, 1.0) - ramp(t, s5 + 0.3, 1.0) + ramp(t, s6 + 0.3, 1.0) - ramp(t, s7 + 0.8, 6.5)
    gear = ramp(t, s6 + 2.6, 1.4)                # 0 = neutral, 1 = first gear
    engine = 1.0
    if s7 <= t < s8:                             # engine dips a little as it takes up the load
        engine = 1.0 - 0.22*math.sin(math.pi*ramp(t, s7 + 1.5, 7.0))
    engine += 0.25*ramp(t, s8 + 1.0, 4.0)
    if t < s4 + 0.8:
        shaft = engine
    elif t < s5 + 0.3:
        shaft = 1 - ramp(t, s4 + 0.8, 4.0)       # coasts to a stop
    elif t < s6:
        shaft = ramp(t, s5 + 0.6, 1.0)
    elif t < s7:
        shaft = 1 - ramp(t, s6 + 0.6, 1.8)
    else:
        shaft = engine*ramp(t, s7 + 2.5, 6.0)
    loose = shaft*RATIO_IN*RATIO_FIRST           # first gear is always driven by the layshaft
    output = loose if gear > 0.99 else 0.0
    step = 2*math.pi*0.3/fps                     # 0.3 turns a second at idle
    for i, speed in enumerate((engine, shaft, loose, output)):
        angle[i] += speed*step
    e, s, g, o = angle
    for obj, a in ((flywheel, e), (input_shaft, s), (input_gear, s), (layshaft, -s*RATIO_IN), (lay_in, -s*RATIO_IN),
                   (lay_first, -s*RATIO_IN), (first_gear, g), (output_shaft, o), (collar, o), (tyre, o)):
        obj.rotation_euler.x = a
        obj.keyframe_insert("rotation_euler", index=0, frame=f)
    bpy.data.objects["crankshaft"].rotation_euler.x = e
    bpy.data.objects["crankshaft"].keyframe_insert("rotation_euler", index=0, frame=f)
    # clutch opening (exaggerated so you can see it)
    disc.location.x = -2.64 + 0.17*pedal
    plate.location.x = -2.47 + 0.36*pedal
    disc.rotation_euler.x = s                    # the disc is splined to the input shaft
    disc.keyframe_insert("rotation_euler", index=0, frame=f)
    plate.rotation_euler.x = e                   # the pressure plate turns with the flywheel
    plate.keyframe_insert("rotation_euler", index=0, frame=f)
    disc.keyframe_insert("location", frame=f)
    plate.keyframe_insert("location", frame=f)
    for sp in springs:
        left = -2.36 + 0.36*pedal
        sp.location.x, sp.scale.x = left, (-1.88 - left)/0.5
        sp.keyframe_insert("location", frame=f)
        sp.keyframe_insert("scale", frame=f)
    collar.location.x = 1.30 - 0.32*gear
    collar.keyframe_insert("location", frame=f)
    for bar, speed in zip(bars, (engine, shaft, output/(RATIO_IN*RATIO_FIRST) if gear > 0.99 else 0.0)):
        bar.scale.x = max(0.012, 0.75*speed)
        bar.keyframe_insert("scale", frame=f)
    clamped = 1 - pedal                          # partly orange while slipping
    drive = clamped if gear > 0.99 else 0.0
    for m, k in ((inp, clamped), (out, drive)):
        m.diffuse_color = (*[GREY[i] + (ORANGE[i] - GREY[i])*k for i in range(3)], 1)
        m.keyframe_insert("diffuse_color", frame=f)

# ---------- camera: keep the 3D car view, then cut to the diagram ----------
def curves(action):
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                yield from bag.fcurves

if "clutch_car_view" not in cam:                 # remember the original view for re-runs
    scene.frame_set(1)
    cam["clutch_car_view"] = [*cam.location, *cam.rotation_euler]
view = list(cam["clutch_car_view"])
cam.animation_data_clear()
for frame, loc, rot in ((1, view[:3], view[3:]), (CUT - 1, view[:3], view[3:]),
                        (CUT, (0, -14.2, Z - 0.15), (math.pi/2, 0, 0))):
    cam.location, cam.rotation_euler = loc, rot
    cam.keyframe_insert("location", frame=frame)
    cam.keyframe_insert("rotation_euler", frame=frame)
for c in curves(cam.animation_data.action):
    for k in c.keyframe_points:
        k.interpolation = 'CONSTANT'
scene.frame_set(1)
print("Clutch diagram built:", round(END/fps, 1), "seconds")
