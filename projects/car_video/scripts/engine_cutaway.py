# ENGINE CUTAWAY: four-stroke cylinder + four-cylinder view.
# It reads the timing from the EXPLANATION text (the "#@" markers), so after editing that text run
# APPLY_EXPLANATION.py first, then this script (Alt+P). It rebuilds only the cutaway and the camera moves.
# Version 2: overhead camshafts open the valves (real valve timing with overlap), the valve springs
# compress, the mixture burns as a growing flame, the crankshaft has counterweights, round parts are
# smooth, and the engine turns faster once the four strokes have been explained. Tested in Blender 5.3.
import bpy, bmesh, math
from mathutils import Vector

scene = bpy.context.scene
cam = scene.camera
FPS = scene.render.fps

# ---------- timing from the explanation ----------
DEFAULT_EXPLANATION = """# Part 3: Engine
# seconds | sentence   (keep the #@ lines: they tell the animation when each step starts)
#@intro
4.0 | This is an internal combustion engine.
#@parts
7.5 | Inside a cylinder, a piston slides up and down. A connecting rod links it to the crankshaft.
7.5 | On top are the inlet valve, the outlet valve, also called the exhaust valve, and the spark plug.
#@intake
9.0 | Intake: the inlet valve opens and the piston moves down, drawing in air and fuel.
#@compression
8.0 | Compression: both valves close and the piston moves up, squeezing the mixture.
#@power
9.0 | Power: just before the top, the spark plug fires. The hot gas pushes the piston down.
#@exhaust
8.0 | Exhaust: the outlet valve opens and the rising piston pushes out the burnt gases.
#@repeat
7.0 | These four strokes repeat again and again. Only the power stroke drives the crankshaft.
#@four
7.0 | Most car engines join several cylinders to one crankshaft. This one has four.
7.0 | They fire in the order one, three, four, two, so one of them is always on its power stroke.
6.0 | The pistons move up and down, but the crankshaft turns. That rotation goes to the clutch.
"""

def find_explanation():
    """The EXPLANATION text of this .blend; found even if it was renamed (e.g. EXPLANATION.001)."""
    t = bpy.data.texts.get("EXPLANATION")
    if t:
        return t
    for t in bpy.data.texts:
        if t.name.upper().startswith("EXPLANATION") and not t.name.lower().endswith(".py"):
            return t
    for t in bpy.data.texts:
        body = t.as_string()
        if "#@intro" in body and "#@four" in body and not t.name.lower().endswith(".py"):
            return t
    t = bpy.data.texts.new("EXPLANATION")          # not in this file: add it with the Part 3 timings
    t.write(DEFAULT_EXPLANATION)
    print("No EXPLANATION text in this file: added one with the Part 3 timings (edit it in the Text Editor).")
    return t

if cam is None:                                     # a file without a camera: add one
    cam = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    scene.collection.objects.link(cam); scene.camera = cam

marks, clock = {}, 0.0
for row in find_explanation().as_string().splitlines():
    if row.startswith("#@"):
        marks[row[2:].strip()] = clock
    elif row.strip() and not row.startswith("#"):
        clock += float(row.split("|", 1)[0])
NEEDED = ["intro", "parts", "intake", "compression", "power", "exhaust", "repeat", "four"]
missing = [m for m in NEEDED if m not in marks]
if missing:
    raise RuntimeError("Missing markers in EXPLANATION: " + ", ".join("#@" + m for m in missing))
END = clock
LAST = int(END*FPS)

# ---------- speeds (degrees of crank rotation per second) ----------
# Intake to exhaust: each stroke is half a turn and lasts exactly as long as its sentence (unchanged).
REPEAT_SPEED = 330    # "these four strokes repeat": the engine spins up to this speed (was about 206)
SPIN_UP = 1.5         # seconds to reach REPEAT_SPEED
FOUR_SPEED = 216      # four-cylinder view (was 144)

# ---------- clean only what this script made before ----------
old_data, old_actions = {}, {}
for o in [o for o in bpy.data.objects if o.get("cutaway")]:
    if o.data is not None:
        old_data[o.data.as_pointer()] = o.data          # each mesh once, some are shared
    if o.animation_data and o.animation_data.action:
        old_actions[o.animation_data.action.as_pointer()] = o.animation_data.action
    bpy.data.objects.remove(o, do_unlink=True)
for d in old_data.values():
    if d.users == 0:
        (bpy.data.meshes if isinstance(d, bpy.types.Mesh) else bpy.data.curves).remove(d)
for a in old_actions.values():
    if a.users == 0:
        bpy.data.actions.remove(a)
for m in [m for m in bpy.data.materials if m.name.startswith("CUT ")]:
    bpy.data.materials.remove(m)
for a in [a for a in bpy.data.actions if a.name.startswith("CUT ")]:
    bpy.data.actions.remove(a)
col = bpy.data.collections.get("03 Engine cutaway")
if not col:
    col = bpy.data.collections.new("03 Engine cutaway"); scene.collection.children.link(col)

def mat(name, rgb, alpha=1.0, metal=0.0, rough=0.5, glow=0.0):
    m = bpy.data.materials.get("CUT " + name)
    if m:
        return m
    m = bpy.data.materials.new("CUT " + name)
    if bpy.app.version < (5, 0, 0):
        m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    if b:
        b.inputs["Base Color"].default_value = (*rgb, 1)
        b.inputs["Alpha"].default_value = alpha
        b.inputs["Metallic"].default_value = metal
        b.inputs["Roughness"].default_value = rough
        if glow:
            (b.inputs.get("Emission Color") or b.inputs.get("Emission")).default_value = (*rgb, 1)
            b.inputs["Emission Strength"].default_value = glow
    m.diffuse_color = (*rgb, alpha)
    m.metallic, m.roughness = metal, rough      # what the Workbench render engine uses for shine
    return m

steel = mat("steel", (0.55, 0.58, 0.62), metal=0.8, rough=0.25)
forged = mat("forged steel", (0.42, 0.44, 0.47), metal=0.5, rough=0.5)
alloy = mat("piston alloy", (0.72, 0.72, 0.70), metal=0.6, rough=0.3)
crown = mat("piston crown", (0.48, 0.45, 0.41), metal=0.4, rough=0.6)
bronze = mat("bronze bush", (0.70, 0.48, 0.22), metal=0.8, rough=0.3)
iron = mat("cylinder wall", (0.16, 0.18, 0.21), metal=0.5)
head_m = mat("cylinder head", (0.30, 0.32, 0.35), metal=0.6, rough=0.4)
back = mat("cylinder back", (0.05, 0.06, 0.08))
dark = mat("dark", (0.02, 0.02, 0.025))
white = mat("ceramic", (0.85, 0.85, 0.8))
blue = mat("intake blue", (0.05, 0.4, 1.0), glow=0.3)
grey = mat("exhaust grey", (0.35, 0.33, 0.32))
orange = mat("orange", (1.0, 0.35, 0.0), glow=1.0)
spark_m = mat("spark", (1.0, 0.95, 0.45), glow=4.0)
text_m = mat("label", (0.92, 0.94, 0.96), glow=1.0)
spring_m = mat("spring", (0.85, 0.5, 0.02), metal=0.6, rough=0.3)
cam_m = mat("camshaft", (0.62, 0.64, 0.68), metal=0.9, rough=0.15)

# ---------- keyframes: collected while animating, written in one go at the end ----------
try:
    from bpy_extras import anim_utils
except ImportError:
    anim_utils = None
KEYS = {}
LINEAR = bpy.types.Keyframe.bl_rna.properties["interpolation"].enum_items["LINEAR"].value

def key(idb, path, frame, value, index=0):
    """Remember one keyframe. A tuple value keys every index (x, y, z...)."""
    values = [(index, value)] if isinstance(value, (int, float)) else list(enumerate(value))
    for i, v in values:
        KEYS.setdefault((idb.as_pointer(), path, i), (idb, []))[1].append((frame, float(v)))

def write_keys():
    """Write all remembered keyframes straight into the F-curves (far faster than keyframe_insert)."""
    by_id = {}
    for (ptr, path, i), (idb, pts) in KEYS.items():
        by_id.setdefault(ptr, (idb, []))[1].append((path, i, pts))
    for idb, channels in by_id.values():
        ad = idb.animation_data or idb.animation_data_create()
        if ad.action is None:
            ad.action = bpy.data.actions.new("CUT " + idb.name)
        act = ad.action
        if hasattr(act, "slots") and anim_utils:              # Blender 4.4 and later
            if ad.action_slot is None:
                ad.action_slot = act.slots.new(id_type=idb.id_type, name=idb.name)
            fcurves = anim_utils.action_ensure_channelbag_for_slot(act, ad.action_slot).fcurves
        else:                                                 # older Blender
            fcurves = act.fcurves
        for path, i, pts in channels:
            pts.sort()
            keep = [p for n, p in enumerate(pts)
                    if n in (0, len(pts) - 1) or not (pts[n-1][1] == p[1] == pts[n+1][1])]
            old = fcurves.find(path, index=i)
            if old:
                fcurves.remove(old)
            fc = fcurves.new(path, index=i)
            fc.keyframe_points.add(len(keep))
            fc.keyframe_points.foreach_set("co", [c for p in keep for c in p])
            fc.keyframe_points.foreach_set("interpolation", [LINEAR]*len(keep))
            fc.update()

# ---------- shapes ----------
def add(obj, parent=None):
    col.objects.link(obj); obj["cutaway"] = True; obj.parent = parent
    return obj

def empty(name, pos, parent=None):
    o = add(bpy.data.objects.new(name, None), parent); o.location = pos
    return o

def fix_normals(me):
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()

def box(name, size, pos, material, parent=None, bevel=0.015, origin_z=0.0):
    x, y, z = (s/2 for s in size)
    lo, hi = -z + origin_z, z + origin_z
    v = [(-x,-y,lo),(x,-y,lo),(x,y,lo),(-x,y,lo),(-x,-y,hi),(x,-y,hi),(x,y,hi),(-x,y,hi)]
    f = [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
    me = bpy.data.meshes.new(name); me.from_pydata(v, [], f); me.materials.append(material)
    o = add(bpy.data.objects.new(name, me), parent); o.location = pos
    if bevel:
        mod = o.modifiers.new("edges", 'BEVEL'); mod.width, mod.segments = bevel, 2
    return o

def cyl(name, r, length, pos, material, axis="Y", parent=None, sides=32):
    v = [(r*math.cos(2*math.pi*i/sides), r*math.sin(2*math.pi*i/sides), h) for h in (-length/2, length/2) for i in range(sides)]
    f = [tuple(range(sides-1, -1, -1)), tuple(range(sides, 2*sides))]
    f += [(i, (i+1) % sides, (i+1) % sides + sides, i+sides) for i in range(sides)]
    if axis == "X": v = [(c, a, b) for a, b, c in v]
    if axis == "Y": v = [(b, c, a) for a, b, c in v]
    me = bpy.data.meshes.new(name); me.from_pydata(v, [], f); me.materials.append(material)
    if sides > 8:                                  # round sides smooth, flat ends stay flat
        me.polygons.foreach_set("use_smooth", [False, False] + [True]*sides)
    o = add(bpy.data.objects.new(name, me), parent); o.location = pos
    return o

def slab(name, outline, thickness, pos, material, plane="XZ", parent=None, bevel=0.0, mesh=None):
    """A flat 2D outline [(u, v), ...] given a thickness. XZ: u is x, thick along y. YZ: u is y, thick along x."""
    if mesh is None:
        n, t = len(outline), thickness/2
        P = (lambda u, v, w: (u, w, v)) if plane == "XZ" else (lambda u, v, w: (w, u, v))
        verts = [P(u, v, -t) for u, v in outline] + [P(u, v, t) for u, v in outline]
        faces = [tuple(range(n)), tuple(range(n, 2*n))] + [(i, (i+1) % n, (i+1) % n + n, i + n) for i in range(n)]
        mesh = bpy.data.meshes.new(name); mesh.from_pydata(verts, [], faces); mesh.materials.append(material)
        fix_normals(mesh)
    o = add(bpy.data.objects.new(name, mesh), parent); o.location = pos
    if bevel:
        mod = o.modifiers.new("edges", 'BEVEL'); mod.width, mod.segments = bevel, 2
    return o

def blob(name, material, parent=None, seg=24, rings=12):
    """A unit sphere, used (squashed) for the flame."""
    v = [(0, 0, -1)]
    for i in range(1, rings):
        s, c = math.sin(math.pi*i/rings), -math.cos(math.pi*i/rings)
        v += [(s*math.cos(2*math.pi*j/seg), s*math.sin(2*math.pi*j/seg), c) for j in range(seg)]
    v.append((0, 0, 1))
    top = len(v) - 1
    f = [(0, 1 + (j+1) % seg, 1 + j) for j in range(seg)]
    for i in range(rings - 2):
        a, b = 1 + i*seg, 1 + (i+1)*seg
        f += [(a + j, a + (j+1) % seg, b + (j+1) % seg, b + j) for j in range(seg)]
    a = 1 + (rings - 2)*seg
    f += [(a + j, a + (j+1) % seg, top) for j in range(seg)]
    me = bpy.data.meshes.new(name); me.from_pydata(v, [], f); me.materials.append(material)
    me.polygons.foreach_set("use_smooth", [True]*len(f)); fix_normals(me)
    o = add(bpy.data.objects.new(name, me), parent); o.scale = (0, 0, 0)
    return o

def hull(points):
    """Convex outline around a set of 2D points (counter-clockwise)."""
    pts = sorted(set((round(x, 5), round(y, 5)) for x, y in points))
    def cross(o, a, b): return (a[0]-o[0])*(b[1]-o[1]) - (a[1]-o[1])*(b[0]-o[0])
    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0: lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0: upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]

def arc(cx, cz, r, a0=0, a1=360, n=32):
    """Points on a circle; angle 0 points up (+z), 90 points to +x."""
    return [(cx + r*math.sin(math.radians(a0 + (a1-a0)*i/n)), cz + r*math.cos(math.radians(a0 + (a1-a0)*i/n))) for i in range(n + 1)]

def line(points, radius, material, parent=None):
    cu = bpy.data.curves.new("line", 'CURVE'); cu.dimensions, cu.bevel_depth, cu.use_fill_caps = '3D', radius, True
    sp = cu.splines.new('POLY'); sp.points.add(len(points)-1)
    for p, co in zip(sp.points, points):
        p.co = (*co, 1)
    cu.materials.append(material)
    return add(bpy.data.objects.new("line", cu), parent)

def text(body, pos, size=0.13, material=None, parent=None, align='CENTER'):
    cu = bpy.data.curves.new(body, 'FONT'); cu.body, cu.size, cu.align_x = body, size, align
    cu.materials.append(material or text_m)
    o = add(bpy.data.objects.new("label " + body, cu), parent); o.location = pos
    if parent is not cam:
        o.rotation_euler.x = math.pi/2
    return o

def show(objects, start, end):
    """Visible only between start and end (seconds)."""
    first, last = int(start*FPS) + 1, int(end*FPS)
    for o in objects:
        for frame, hidden in ((1, first > 1), (first, False), (last + 1, True)):
            o.hide_viewport = o.hide_render = hidden
            o.keyframe_insert("hide_viewport", frame=frame)
            o.keyframe_insert("hide_render", frame=frame)

# ---------- how a real four-stroke engine is timed ----------
R, L = 0.35, 1.0            # crank radius and connecting rod length
HEAD = 1.68                 # underside of the cylinder head
STROKES = [("intake", "1. INTAKE", (0.10, 0.45, 1.0)), ("compression", "2. COMPRESSION", (0.45, 0.10, 0.75)),
           ("power", "3. POWER", (1.0, 0.28, 0.0)), ("exhaust", "4. EXHAUST", (0.30, 0.28, 0.27))]
# Cycle angle 0 = top dead centre at the start of intake. The inlet valve opens a little before top
# and closes after bottom; the outlet valve opens before bottom and closes after top (valve overlap).
INLET_OPENS, OUTLET_OPENS, OPEN_FOR = 712, 492, 236
SPARK = 350                 # the plug fires 10 degrees before top dead centre

def valve_lift(cycle, opens, height):
    u = ((cycle - opens) % 720)/OPEN_FOR
    return height*0.5*(1 - math.cos(2*math.pi*u)) if u < 1 else 0.0

def smooth01(x):
    x = min(1.0, max(0.0, x)); return x*x*(3 - 2*x)

def mix(c1, c2, k):
    return tuple(a + (b - a)*k for a, b in zip(c1, c2))

GAS = [(0, (0.10, 0.45, 1.0)), (180, (0.10, 0.45, 1.0)), (228, (0.20, 0.35, 0.95)),   # fresh air and fuel
       (345, (0.45, 0.10, 0.75)),                                                     # squeezed mixture
       (352, (0.50, 0.12, 0.72)), (370, (0.85, 0.36, 0.05)), (400, (0.80, 0.22, 0.03)),  # it burns
       (470, (0.62, 0.14, 0.04)), (520, (0.40, 0.28, 0.24)), (560, (0.30, 0.28, 0.27)),# it cools and expands
       (700, (0.30, 0.28, 0.27)), (720, (0.10, 0.45, 1.0))]                           # burnt gas pushed out

def gas_colour(cycle):
    for (c0, rgb0), (c1, rgb1) in zip(GAS, GAS[1:]):
        if c0 <= cycle < c1:
            return mix(rgb0, rgb1, (cycle - c0)/(c1 - c0))
    return GAS[0][1]

def flame(cycle):
    """How far the flame front has spread (0 to 1) and its colours, or None when there is no flame."""
    if not SPARK <= cycle < 430:
        return None
    k = (cycle - SPARK)/80
    return smooth01((cycle - SPARK)/30), mix((0.95, 0.42, 0.02), (0.70, 0.13, 0.0), k), mix((1.0, 0.80, 0.18), (0.95, 0.50, 0.04), k)

def lobe(lift_at, base, roller, mirror=False):
    """Exact cam shape for a roller follower right below the shaft. The cam turns at half crank speed."""
    pitch = []
    for i in range(180):
        a = 2*math.pi*i/180
        r = base + roller + lift_at((2*(180 - math.degrees(a))) % 720)
        pitch.append((r*math.sin(a), r*math.cos(a)))
    out = []
    for i, (x, z) in enumerate(pitch):
        tx, tz = pitch[(i+1) % 180][0] - pitch[i-1][0], pitch[(i+1) % 180][1] - pitch[i-1][1]
        nx, nz = tz, -tx
        if nx*x + nz*z < 0:
            nx, nz = -nx, -nz
        d = math.hypot(nx, nz)
        out.append((x - roller*nx/d, z - roller*nz/d))
    return [(-u, v) for u, v in out] if mirror else out

# ---------- A. one cylinder, seen from the front ----------
A = empty("single cylinder", (15, 0, 1.2))

for s in (-1, 1):
    box("cylinder wall", (0.12, 0.55, 1.10), (s*0.49, 0.02, 1.15), iron, A)
    box("water jacket", (0.07, 0.45, 0.85), (s*0.65, 0.05, 1.20), mat("coolant", (0.02, 0.2, 0.45), alpha=0.6), A)
box("back wall", (0.86, 0.04, 1.05), (0, 0.30, 1.17), back, A, 0)
box("head gasket", (1.42, 0.56, 0.012), (0, 0.02, HEAD - 0.005), dark, A, 0)
for x, w in ((-0.47, 0.20), (0.0, 0.14), (0.47, 0.20)):          # head, with room for two valves
    box("cylinder head", (w, 0.55, 0.13), (x, 0.02, HEAD + 0.065), head_m, A)
for s in (-1, 1):
    cyl("head bolt", 0.045, 0.04, (s*0.52, -0.12, HEAD + 0.15), steel, "Z", A, 6)

# inlet (left) and outlet (right) ports
for s in (-1, 1):
    line([(s*0.37, 0.05, HEAD+0.14), (s*0.60, 0.05, HEAD+0.30), (s*1.20, 0.05, HEAD+0.30)], 0.035, iron, A)
    line([(s*0.09, 0.05, HEAD+0.14), (s*0.45, 0.05, HEAD+0.62), (s*1.20, 0.05, HEAD+0.62)], 0.035, iron, A)

# valve train: camshaft lobe -> roller -> valve; the spring sits on the head and pushes the valve shut
VALVE_Y, LIFT, ROLLER, BASE = -0.05, 0.075, 0.03, 0.085
SPRING_H = 0.26
CAM_Z = HEAD + 0.53 + BASE + ROLLER                 # roller centre (0.53 above the closed valve) + base circle

def valve(x, colour):
    g = empty("valve", (x, VALVE_Y, HEAD), A)
    cyl("valve head", 0.135, 0.05, (0, 0, 0.01), colour, "Z", g)
    cyl("valve stem", 0.026, 0.50, (0, 0, 0.25), steel, "Z", g, 16)
    cyl("spring retainer", 0.075, 0.03, (0, 0, 0.465), steel, "Z", g)
    box("roller holder", (0.05, 0.075, 0.06), (0, 0, 0.50), steel, g, 0.008)
    cyl("roller", ROLLER, 0.05, (0, 0, 0.53), cam_m, "Y", g, 16)
    cyl("valve guide", 0.045, 0.09, (x, VALVE_Y, HEAD + 0.155), iron, "Z", A, 16)
    coil = [(0.065*math.cos(i*0.9), 0.065*math.sin(i*0.9), SPRING_H*i/41) for i in range(42)]
    spring = line(coil, 0.012, spring_m, A); spring.name = "valve spring"; spring.location = (x, VALVE_Y, HEAD + 0.20)
    return g, spring

inlet_valve, inlet_spring = valve(-0.23, blue)
outlet_valve, outlet_spring = valve(0.23, mat("exhaust valve", (0.75, 0.12, 0.05)))

def camshaft(x, opens, name):
    c = empty(name, (x, VALVE_Y, CAM_Z), A)
    slab("cam lobe", lobe(lambda cy: valve_lift(cy, opens, LIFT), BASE, ROLLER), 0.09, (0, 0, 0), cam_m, "XZ", c)
    cyl("camshaft", 0.045, 0.34, (0, 0.17, 0), cam_m, "Y", c, 24)
    cyl("dowel", 0.014, 0.10, (0, -0.02, 0.055), dark, "Y", c, 8)          # shows the shaft turning
    box("cam tower", (0.16, 0.10, CAM_Z - HEAD - 0.13), (x, 0.20, (CAM_Z + HEAD + 0.13)/2), head_m, A, 0.01)
    return c

inlet_cam = camshaft(-0.23, INLET_OPENS, "inlet camshaft")
outlet_cam = camshaft(0.23, OUTLET_OPENS, "outlet camshaft")

plug = empty("spark plug", (0, -0.12, HEAD), A)
cyl("electrode", 0.014, 0.10, (0, 0, -0.02), steel, "Z", plug, 8)
cyl("plug thread", 0.055, 0.16, (0, 0, 0.10), steel, "Z", plug)
cyl("plug nut", 0.085, 0.08, (0, 0, 0.22), steel, "Z", plug, 6)
cyl("insulator", 0.048, 0.28, (0, 0, 0.40), white, "Z", plug)
cyl("terminal", 0.025, 0.08, (0, 0, 0.58), dark, "Z", plug, 12)
spark = empty("spark", (0, -0.30, HEAD - 0.08), A)
for i in range(8):
    a = i*math.pi/4
    line([(0, 0, 0), (0.17*math.cos(a)*(1 if i % 2 else 0.6), 0, 0.10*math.sin(a))], 0.014, spark_m, spark)

piston = empty("piston", (0, 0, 0), A)
cyl("piston body", 0.42, 0.34, (0, 0, 0.01), alloy, "Z", piston, 48)
cyl("piston crown", 0.40, 0.012, (0, 0, 0.185), crown, "Z", piston, 48)
for z in (0.14, 0.09, 0.04):
    cyl("piston ring", 0.428, 0.018, (0, 0, z), dark, "Z", piston, 48)
cyl("piston pin", 0.085, 0.50, (0, -0.19, -0.02), steel, "Y", piston)

rod = empty("connecting rod", (0, -0.40, 0), A)
slab("rod beam", [(-0.085, 0.05), (0.085, 0.05), (0.05, L - 0.05), (-0.05, L - 0.05)], 0.08, (0, 0, 0), forged, "XZ", rod, 0.012)
cyl("rod big end", 0.15, 0.11, (0, 0, 0), forged, "Y", rod)
box("big end cap line", (0.31, 0.115, 0.012), (0, 0, -0.02), dark, rod, 0)
for s in (-1, 1):
    cyl("rod bolt", 0.02, 0.22, (s*0.115, -0.02, -0.06), steel, "Z", rod, 12)
    cyl("rod nut", 0.034, 0.04, (s*0.115, -0.02, -0.175), steel, "Z", rod, 6)
cyl("rod small end", 0.11, 0.11, (0, 0, L), forged, "Y", rod)
cyl("small end bush", 0.092, 0.115, (0, 0, L), bronze, "Y", rod)

crank = empty("crankshaft", (0, -0.28, 0), A)
cyl("main journal", 0.14, 0.45, (0, 0, 0), forged, "Y", crank)
web = hull(arc(0, 0, 0.17) + arc(0, R, 0.13) + arc(0, 0, 0.40, 128, 232, 24))   # web with counterweight
slab("crank web", web, 0.09, (0, 0, 0), forged, "XZ", crank, 0.02)
cyl("crank pin", 0.085, 0.34, (0, -0.13, R), alloy, "Y", crank)

# the gas inside the cylinder: its height follows the piston, its colour follows what happens to it
gas_m = mat("gas", (0.1, 0.45, 1.0), alpha=0.55)
gas = box("gas", (0.84, 0.10, 1.0), (0, 0.18, HEAD), gas_m, A, 0, origin_z=-0.5)
flame_m, core_m = mat("flame", (1.0, 0.6, 0.1), rough=1.0), mat("flame core", (1.0, 1.0, 0.8), rough=1.0)
flame_front = blob("flame front", flame_m, A)
flame_core = blob("flame core", core_m, A)

flow_in = [cyl("air and fuel", 0.045, 0.06, (0, 0, 0), blue, "Y", A, 12) for _ in range(9)]
flow_out = [cyl("burnt gas", 0.05, 0.06, (0, 0, 0), grey, "Y", A, 12) for _ in range(9)]
PATH_IN = [(-1.30, HEAD+0.46), (-0.55, HEAD+0.46), (-0.27, HEAD+0.12), (-0.33, HEAD-0.14)]
PATH_OUT = [(0.30, HEAD-0.12), (0.27, HEAD+0.12), (0.55, HEAD+0.46), (1.30, HEAD+0.46)]

def along(path, u):
    n = len(path) - 1
    i = min(int(u*n), n - 1); k = u*n - i
    return (path[i][0] + (path[i+1][0]-path[i][0])*k, -0.16, path[i][1] + (path[i+1][1]-path[i][1])*k)

# labels with pointer lines
NAMES = [("Spark plug", (0.0, 2.72), (0.0, 2.30)), ("Inlet valve", (-1.25, 1.62), (-0.33, 1.69)),
         ("Outlet valve", (1.27, 1.62), (0.33, 1.69)), ("Inlet port", (-1.60, 2.14), (-1.05, 2.14)),
         ("Outlet port", (1.60, 2.14), (1.05, 2.14)), ("Cylinder", (-1.35, 1.10), (-0.55, 1.10)),
         ("Piston", (1.25, 0.98), (0.36, 0.98)), ("Connecting rod", (1.35, 0.55), (0.14, 0.62)),
         ("Crankshaft", (1.25, -0.10), (0.24, -0.10)), ("Camshaft", (-1.15, 2.62), (-0.37, 2.40))]
single_labels = []
for name, (x, z), (px, pz) in NAMES:
    single_labels.append(text(name, (x, -0.5, z - 0.04), 0.13, parent=A))
    edge = x + (0.06 + 0.033*len(name))*(1 if px > x else -1)
    if name != "Spark plug":
        single_labels.append(line([(edge, -0.5, z), (px, -0.5, pz)], 0.006, orange, A))
    else:
        single_labels.append(line([(x, -0.5, z - 0.10), (px, -0.5, pz)], 0.006, orange, A))

def crank_angle(t):
    """Degrees of crank rotation. Each stroke is half a turn and lasts as long as its sentence;
    after that the engine spins up and keeps running faster."""
    keys = [(marks["intro"], 0), (marks["intake"], 0), (marks["compression"], 180), (marks["power"], 360),
            (marks["exhaust"], 540), (marks["repeat"], 720)]
    for (t0, a0), (t1, a1) in zip(keys, keys[1:]):
        if t0 <= t < t1:
            return a0 + (a1 - a0)*(t - t0)/max(t1 - t0, 0.001)
    if t < marks["repeat"]:
        return 0
    v0 = 180/max(marks["repeat"] - marks["exhaust"], 0.001)          # speed during the exhaust stroke
    tau = min(t, marks["four"]) - marks["repeat"]
    ramp = min(tau, SPIN_UP)
    return 720 + v0*tau + (REPEAT_SPEED - v0)*(ramp*ramp/(2*SPIN_UP) + max(0.0, tau - SPIN_UP))

def colour_key(m, rgb, alpha, frame):
    key(m, "diffuse_color", frame, (*rgb, alpha))
    b = m.node_tree.nodes.get("Principled BSDF")
    if b:
        key(m.node_tree, b.inputs["Base Color"].path_from_id("default_value"), frame, (*rgb, 1))

# ---------- B. four cylinders sharing one crankshaft (firing order 1-3-4-2) ----------
B = empty("four cylinders", (24, 0, 1.2))
XS = [-1.65, -0.55, 0.55, 1.65]
OFFSET = [0, 540, 180, 360]                  # how far each cylinder lags behind cylinder 1, in degrees
IN_Y, EX_Y = -0.12, 0.18                     # inlet and outlet camshafts, front and back
LIFT4, ROLLER4, BASE4, SPRING4 = 0.055, 0.025, 0.05, 0.22
CAM4_Z = HEAD + 0.385 + BASE4 + ROLLER4
four = []
cyl("crankshaft centre", 0.09, 4.5, (0, 0, 0), forged, "X", B)
box("engine block", (4.3, 0.04, 2.25), (0, 0.38, 0.60), back, B, 0)
fly = empty("flywheel", (2.40, 0, 0), B)
teeth = []
for k in range(72):
    a0 = 360*k/72
    teeth += [(r*math.sin(math.radians(a0 + 5*d)), r*math.cos(math.radians(a0 + 5*d))) for d, r in ((0, 0.50), (0.3, 0.55), (0.5, 0.55), (0.8, 0.50))]
slab("flywheel", teeth, 0.16, (0, 0, 0), steel, "YZ", fly)
cyl("flywheel hub", 0.15, 0.24, (0, 0, 0), forged, "X", fly)
for k in range(6):
    a = 2*math.pi*k/6
    cyl("flywheel hole", 0.06, 0.012, (0.082, 0.30*math.sin(a), 0.30*math.cos(a)), dark, "X", fly, 16)
for xt in (-2.2, -1.1, 0.0, 1.1, 2.2):
    box("cam bearing", (0.10, 0.52, CAM4_Z - HEAD - 0.12), (xt, 0.03, (CAM4_Z + HEAD + 0.12)/2), head_m, B, 0.01)
cams4 = []
for y, opens, name in ((IN_Y, INLET_OPENS, "inlet camshaft"), (EX_Y, OUTLET_OPENS, "outlet camshaft")):
    c = empty(name, (0, y, CAM4_Z), B)
    cyl("camshaft", 0.035, 4.3, (0, 0, 0), cam_m, "X", c, 20)
    shape = None
    for n, x in enumerate(XS):
        lb = slab("cam lobe", lobe(lambda cy, o=opens: valve_lift(cy, o, LIFT4), BASE4, ROLLER4, mirror=True),
                  0.12, (x, 0, 0), cam_m, "YZ", c, mesh=shape)
        shape = lb.data
        lb.rotation_euler.x = math.radians(-OFFSET[n]/2)              # each cylinder's lobe is turned to its timing
    cams4.append(c)

for n, x in enumerate(XS):
    c = {}
    for s in (-1, 1):
        box("liner", (0.05, 0.45, 1.05), (x + s*0.42, 0.12, 1.15), iron, B)
    box("head", (0.92, 0.45, 0.12), (x, 0.12, HEAD + 0.06), head_m, B)
    box("head gasket", (0.92, 0.45, 0.012), (x, 0.12, HEAD - 0.004), dark, B, 0)
    c["piston"] = empty("piston %d" % (n+1), (x, 0, 0), B)
    cyl("piston body", 0.37, 0.32, (0, 0, 0), alloy, "Z", c["piston"], 40)
    cyl("piston crown", 0.35, 0.012, (0, 0, 0.165), crown, "Z", c["piston"], 40)
    for z in (0.11, 0.06):
        cyl("ring", 0.378, 0.016, (0, 0, z), dark, "Z", c["piston"], 40)
    cyl("piston pin", 0.065, 0.42, (0, 0, -0.03), steel, "X", c["piston"], 16)
    c["rod"] = empty("rod %d" % (n+1), (x, 0, 0), B)
    slab("rod beam", [(-0.07, 0.05), (0.07, 0.05), (0.045, L - 0.05), (-0.045, L - 0.05)], 0.09, (0, 0, 0), forged, "YZ", c["rod"], 0.01)
    cyl("rod big end", 0.12, 0.10, (0, 0, 0), forged, "X", c["rod"], 24)
    cyl("rod small end", 0.085, 0.10, (0, 0, L), forged, "X", c["rod"], 24)
    c["crank"] = empty("throw %d" % (n+1), (x, 0, 0), B)
    web4 = hull(arc(0, 0, 0.13) + arc(0, R, 0.11) + arc(0, 0, 0.34, 130, 230, 20))
    for s in (-1, 1):
        slab("web", web4, 0.08, (s*0.14, 0, 0), forged, "YZ", c["crank"], 0.015)
    cyl("pin", 0.075, 0.34, (0, 0, R), alloy, "X", c["crank"])
    m = mat("gas %d" % (n+1), (0.1, 0.45, 1.0), alpha=0.6)
    c["gas_m"] = m
    c["gas"] = box("gas %d" % (n+1), (0.76, 0.10, 1.0), (x, 0.22, HEAD), m, B, 0, origin_z=-0.5)
    c["spark"] = cyl("flash %d" % (n+1), 0.12, 0.05, (x, -0.2, HEAD - 0.06), spark_m, "Y", B, 8)
    c["flame_m"] = mat("flame %d" % (n+1), (1.0, 0.6, 0.1), rough=1.0)
    c["flame"] = blob("flame %d" % (n+1), c["flame_m"], B)
    c["valves"] = []
    for y, colour, opens in ((IN_Y, blue, INLET_OPENS), (EX_Y, mat("exhaust valve", (0.75, 0.12, 0.05)), OUTLET_OPENS)):
        v = empty("valve %d" % (n+1), (x, y, HEAD), B)
        cyl("valve head", 0.10, 0.04, (0, 0, 0.01), colour, "Z", v, 24)
        cyl("valve stem", 0.022, 0.36, (0, 0, 0.18), steel, "Z", v, 12)
        cyl("spring retainer", 0.055, 0.025, (0, 0, 0.345), steel, "Z", v, 16)
        cyl("roller", ROLLER4, 0.05, (0, 0, 0.385), cam_m, "X", v, 12)
        coil = [(0.05*math.cos(i*0.9), 0.05*math.sin(i*0.9), SPRING4*i/35) for i in range(36)]
        sp = line(coil, 0.01, spring_m, B); sp.name = "valve spring"; sp.location = (x, y, HEAD + 0.12)
        c["valves"].append((v, sp, y, opens))
    p4 = empty("spark plug %d" % (n+1), (x, 0.03, HEAD), B)
    cyl("plug thread", 0.04, 0.14, (0, 0, 0.08), steel, "Z", p4, 16)
    cyl("plug nut", 0.06, 0.06, (0, 0, 0.18), steel, "Z", p4, 6)
    cyl("insulator", 0.034, 0.22, (0, 0, 0.32), white, "Z", p4, 16)
    text("Cylinder %d" % (n+1), (x, -0.2, HEAD + 0.72), 0.14, parent=B)
    four.append(c)
text("Firing order: 1 - 3 - 4 - 2", (0, -0.2, HEAD + 1.02), 0.22, orange, B)

# ---------- animate every frame ----------
for frame in range(1, LAST + 1):
    t = (frame - 1)/FPS
    a = crank_angle(t)
    cycle = a % 720
    stroke = int(cycle // 180)
    moving = marks["intake"] <= t < marks["four"]

    key(crank, "rotation_euler", frame, math.radians(a), 1)
    pin = (R*math.sin(math.radians(a)), R*math.cos(math.radians(a)))
    top = pin[1] + math.sqrt(L*L - pin[0]**2)            # piston pin height (slider-crank)
    key(piston, "location", frame, (0, 0, top))
    key(rod, "location", frame, (pin[0], -0.40, pin[1]))
    key(rod, "rotation_euler", frame, math.atan2(-pin[0], top - pin[1]), 1)
    for c in (inlet_cam, outlet_cam):                    # camshafts turn at half crank speed
        key(c, "rotation_euler", frame, math.radians(a)/2, 1)
    for v, sp, opens in ((inlet_valve, inlet_spring, INLET_OPENS), (outlet_valve, outlet_spring, OUTLET_OPENS)):
        lift = valve_lift(cycle, opens, LIFT) if moving else 0.0
        key(v, "location", frame, (v.location.x, VALVE_Y, HEAD - lift))
        key(sp, "scale", frame, (1, 1, (SPRING_H - lift)/SPRING_H))
    room = HEAD - (top + 0.18)                           # height of the space above the piston
    key(gas, "scale", frame, (1, 1, room))
    colour_key(gas_m, gas_colour(cycle), 0.55 if moving else 0.0, frame)
    firing = moving and SPARK - 2 <= cycle < SPARK + 16
    key(spark, "scale", frame, (1, 1, 1) if firing else (0, 0, 0))

    burn = flame(cycle) if moving else None              # flame front spreading from the spark plug
    if burn:
        grow, front, core = burn
        rx = 0.03 + 0.38*grow
        rz = min(0.03 + 0.7*rx, room/2)
        key(flame_front, "location", frame, (0, 0.11, HEAD - room/2))
        key(flame_front, "scale", frame, (rx, 0.02, rz))
        key(flame_core, "location", frame, (0, 0.09, HEAD - room/2))
        key(flame_core, "scale", frame, (rx*0.55, 0.02, rz*0.6) if cycle < 405 else (0, 0, 0))
        colour_key(flame_m, front, 1.0, frame); colour_key(core_m, core, 1.0, frame)
    else:
        key(flame_front, "scale", frame, (0, 0, 0)); key(flame_core, "scale", frame, (0, 0, 0))

    drift = t*0.45 + max(0.0, a - 720)/500               # the gas flows faster when the engine speeds up
    for flow, path, opens, grows in ((flow_in, PATH_IN, INLET_OPENS, 0), (flow_out, PATH_OUT, OUTLET_OPENS, 0.45)):
        on = moving and valve_lift(cycle, opens, LIFT) > 0.012
        for i, dot in enumerate(flow):
            u = (drift + i/len(flow)) % 1.0
            key(dot, "location", frame, along(path, u))
            key(dot, "scale", frame, (1 + grows*u,)*3 if on else (0, 0, 0))

    # four-cylinder view
    b = max(0.0, t - marks["four"])*FOUR_SPEED
    key(fly, "rotation_euler", frame, math.radians(b), 0)
    for c in cams4:
        key(c, "rotation_euler", frame, math.radians(b)/2, 0)
    for n, c in enumerate(four):
        ang = b - OFFSET[n]
        rad = math.radians(ang)
        cyc = ang % 720
        py, pz = -R*math.sin(rad), R*math.cos(rad)
        h = pz + math.sqrt(L*L - py*py)
        key(c["crank"], "rotation_euler", frame, rad, 0)
        key(c["piston"], "location", frame, (XS[n], 0, h))
        key(c["rod"], "location", frame, (XS[n], py, pz))
        key(c["rod"], "rotation_euler", frame, math.atan2(py, h - pz), 0)
        room4 = HEAD - (h + 0.16)
        key(c["gas"], "scale", frame, (1, 1, room4))
        colour_key(c["gas_m"], gas_colour(cyc), 0.6, frame)
        key(c["spark"], "scale", frame, (1, 1, 1) if SPARK - 2 <= cyc < SPARK + 16 else (0, 0, 0))
        burn = flame(cyc)
        if burn:
            rx = 0.03 + 0.34*burn[0]
            key(c["flame"], "location", frame, (XS[n], 0.15, HEAD - room4/2))
            key(c["flame"], "scale", frame, (rx, 0.02, min(0.03 + 0.7*rx, room4/2)))
            colour_key(c["flame_m"], burn[1], 1.0, frame)
        else:
            key(c["flame"], "scale", frame, (0, 0, 0))
        for v, sp, y, opens in c["valves"]:
            lift = valve_lift(cyc, opens, LIFT4)
            key(v, "location", frame, (XS[n], y, HEAD - lift))
            key(sp, "scale", frame, (1, 1, (SPRING4 - lift)/SPRING4))

write_keys()

show(single_labels, marks["parts"], marks["four"])
floor = bpy.data.objects.get("studio floor")
if floor:
    show([floor], 0, marks["parts"])
for o in [o for o in bpy.data.objects if o.name.startswith("part title")]:
    o.data.body = "3. Engine"
for i, (name, title, rgb) in enumerate(STROKES):
    end = marks[STROKES[i+1][0]] if i < 3 else marks["repeat"]
    big = text(title, (0.37, 0.18, -1.0), 0.026, mat("stroke " + name, tuple(min(1, c*1.4 + 0.15) for c in rgb), glow=1.0), cam, 'RIGHT')
    show([big], marks[name], end)

# ---------- camera: intro on the engine in the car, then cut to the two cutaways ----------
old_moves = cam.animation_data.action if cam.animation_data else None
cam.animation_data_clear()
if old_moves and old_moves.users == 0:
    bpy.data.actions.remove(old_moves)
def shot(seconds, pos, look):
    f = int(seconds*FPS) + 1
    cam.location = pos
    cam.rotation_euler = (Vector(look) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
    cam.keyframe_insert("location", frame=f); cam.keyframe_insert("rotation_euler", frame=f)

cut1, cut2 = marks["parts"], marks["four"]
shot(0, (4.6, -3.2, 2.9), (1.5, 0, 1.25))
shot(cut1 - 1/FPS, (3.4, -3.5, 2.6), (1.5, 0, 1.45))
shot(cut1, (15, -10.0, 2.15), (15, 0, 2.15))
shot(cut2 - 1/FPS, (15, -9.6, 2.15), (15, 0, 2.15))
shot(cut2, (27.0, -10.2, 4.2), (24, 0, 1.85))
shot(END, (25.6, -10.4, 3.9), (24, 0, 1.85))

scene.frame_start, scene.frame_end = 1, LAST
scene.frame_set(1)
print("Engine cutaway ready:", round(END, 1), "seconds")
