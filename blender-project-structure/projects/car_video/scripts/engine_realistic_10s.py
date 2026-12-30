"""
REALISTIC 10-SECOND ENGINE CUTAWAY DEMO (Blender 5.3 / EEVEE)
Standalone showcase script — does NOT modify any existing project files.

Generates:
  - renders/engine_realistic_10s.blend
  - renders/engine_realistic_10s.mp4 (when run with render enabled)

Features:
  - EEVEE + AgX color management + procedural studio HDRI world + Compositor Bloom + Motion Blur
  - Procedural PBR materials (cast aluminum, honed steel, brushed piston alloy, carbon crown,
    forged I-beam rod, chrome valves/cams, bronze bushings, ceramic insulator, coolant, oil)
  - Cutaway single-cylinder DOHC engine with cooling water jackets, oil pan sump, carved curved
    intake/exhaust ports, direct fuel injector, ignition coil pack, hex bolts & washers
  - Real 2:1 animated timing chain & sprockets linking crankshaft to dual overhead camshafts
  - Exact slider-crank kinematics + mathematically computed roller-follower cam lobes
  - Procedural noise-driven combustion chamber gas, expanding turbulent flame kernel,
    branching electric spark arc, dynamic combustion flash light, and flowing port particles
  - Smooth BEZIER 3/4 cinematic camera orbit + sleek HUD phase indicator

Run from PowerShell:
  blender.exe --background --python engine_realistic_10s.py -- --preview
  blender.exe --background --python engine_realistic_10s.py -- --render
"""

import bpy
import bmesh
import math
import os
import random
import sys
from mathutils import Vector, Matrix

# ---------- CLI flags ----------
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
DO_PREVIEW = "--preview" in argv
DO_RENDER = "--render" in argv

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
PROJECT_DIR = os.path.dirname(SCRIPT_DIR)
OUT_DIR = os.path.join(PROJECT_DIR, "renders")
os.makedirs(OUT_DIR, exist_ok=True)
BLEND_OUT = os.path.join(OUT_DIR, "engine_realistic_10s.blend")
MP4_OUT = os.path.join(OUT_DIR, "engine_realistic_10s.mp4")

# ---------- Reset scene cleanly ----------
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

FPS = 24
DURATION = 10.0
LAST = int(round(FPS * DURATION))  # 240 frames
RES_X, RES_Y = 1280, 720

scene.render.engine = 'BLENDER_EEVEE'
scene.render.fps = FPS
scene.frame_start, scene.frame_end = 1, LAST
scene.render.resolution_x, scene.render.resolution_y = RES_X, RES_Y
scene.render.resolution_percentage = 100

# Color management: AgX for realistic highlights and flame roll-off
scene.view_settings.view_transform = 'AgX'
try:
    scene.view_settings.look = 'AgX - Medium High Contrast'
except Exception:
    try:
        scene.view_settings.look = 'AgX - High Contrast'
    except Exception:
        scene.view_settings.look = 'None'
scene.view_settings.exposure = -0.10
scene.view_settings.gamma = 1.0

# EEVEE quality settings (tuned for crisp edges + fast laptop rendering)
ee = scene.eevee
ee.taa_render_samples = 16
ee.taa_samples = 8
ee.use_shadows = True
ee.shadow_ray_count = 1
ee.shadow_step_count = 4
ee.use_raytracing = True
if hasattr(ee, "ray_tracing_options"):
    rto = ee.ray_tracing_options
    if hasattr(rto, "resolution_scale"):
        rto.resolution_scale = '2'
    if hasattr(rto, "use_denoise"):
        rto.use_denoise = True
ee.use_fast_gi = True
scene.render.use_motion_blur = True
scene.render.motion_blur_shutter = 0.22

# ---------- Compositor (Bloom / Fog Glow for spark & combustion) ----------
def setup_compositor():
    ng = bpy.data.node_groups.new("EngineComp", "CompositorNodeTree")
    if hasattr(scene, "compositing_node_group"):
        scene.compositing_node_group = ng
    ng.interface.new_socket(name="Image", in_out='OUTPUT', socket_type='NodeSocketColor')
    rl = ng.nodes.new("CompositorNodeRLayers")
    rl.location = (-350, 0)
    glare = ng.nodes.new("CompositorNodeGlare")
    glare.location = (-50, 0)
    if "Type" in glare.inputs:
        for tname in ('Bloom', 'Fog Glow'):
            try:
                glare.inputs["Type"].default_value = tname
                break
            except Exception:
                pass
    if "Quality" in glare.inputs:
        try:
            glare.inputs["Quality"].default_value = 'High'
        except Exception:
            pass
    if "Threshold" in glare.inputs:
        glare.inputs["Threshold"].default_value = 2.0
    if "Strength" in glare.inputs:
        glare.inputs["Strength"].default_value = 0.26
    if "Size" in glare.inputs:
        glare.inputs["Size"].default_value = 0.50
    out = ng.nodes.new("NodeGroupOutput")
    out.location = (250, 0)
    ng.links.new(rl.outputs["Image"], glare.inputs["Image"])
    ng.links.new(glare.outputs["Image"], out.inputs["Image"])

try:
    setup_compositor()
except Exception as e:
    print("Compositor setup warning:", e)

# ---------- Procedural Studio / Garage Ambient World ----------
def setup_world():
    w = bpy.data.worlds.new("GarageWorld")
    scene.world = w
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    out.location = (650, 0)
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.location = (420, 0)
    bg.inputs["Strength"].default_value = 0.55

    # Soft studio reflection strips for metallic sheen inside the garage
    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-600, 0)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep.location = (-400, 60)
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    env_ramp = nt.nodes.new("ShaderNodeValToRGB")
    env_ramp.location = (-160, 60)
    el = env_ramp.color_ramp.elements
    el[0].position = 0.1
    el[0].color = (0.06, 0.07, 0.09, 1.0)
    el[1].position = 0.65
    el[1].color = (0.28, 0.32, 0.38, 1.0)
    e_hi = env_ramp.color_ramp.elements.new(0.85)
    e_hi.color = (0.95, 0.98, 1.05, 1.0)
    nt.links.new(sep.outputs["Z"], env_ramp.inputs["Fac"])

    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.location = (-400, -180)
    wave.wave_type = 'BANDS'
    wave.bands_direction = 'X'
    wave.inputs["Scale"].default_value = 2.4
    nt.links.new(tc.outputs["Generated"], wave.inputs["Vector"])
    s_ramp = nt.nodes.new("ShaderNodeValToRGB")
    s_ramp.location = (-160, -180)
    s_ramp.color_ramp.elements[0].position = 0.72
    s_ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    s_ramp.color_ramp.elements[1].position = 0.90
    s_ramp.color_ramp.elements[1].color = (1.3, 1.35, 1.5, 1.0)
    nt.links.new(wave.outputs["Fac"], s_ramp.inputs["Fac"])

    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = 'RGBA'
    mix.blend_type = 'ADD'
    mix.location = (160, 0)
    mix.inputs["Factor"].default_value = 0.55
    nt.links.new(env_ramp.outputs["Color"], mix.inputs["A"])
    nt.links.new(s_ramp.outputs["Color"], mix.inputs["B"])
    nt.links.new(mix.outputs["Result"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

setup_world()

# ---------- Collections ----------
def make_col(name):
    c = bpy.data.collections.new(name)
    scene.collection.children.link(c)
    return c

col_eng = make_col("Engine")
col_vfx = make_col("Combustion_VFX")
col_gar = make_col("Garage_Environment")
col_lbl = make_col("Callout_Labels")
col_rig = make_col("Lighting_Camera")
col_hud = make_col("HUD")

# ---------- Procedural PBR Material Library ----------
MATS = {}

def pbr_metal(name, color, rough=0.25, metal=0.95, bump_scale=60.0, bump_str=0.06,
              rough_var=0.08, coat=0.0, scale_vec=(1.0, 1.0, 1.0), emission=None, em_str=0.0, alpha=1.0):
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*color, 1.0)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    if "Coat Weight" in b.inputs and coat > 0:
        b.inputs["Coat Weight"].default_value = coat
    if alpha < 1.0:
        b.inputs["Alpha"].default_value = alpha
        if hasattr(m, "surface_render_method"):
            m.surface_render_method = 'BLENDED'
    if emission is not None and em_str > 0:
        b.inputs["Emission Color"].default_value = (*emission, 1.0)
        b.inputs["Emission Strength"].default_value = em_str

    if bump_str > 0 or rough_var > 0:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        tc.location = (-820, -120)
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.location = (-640, -120)
        mp.inputs["Scale"].default_value = scale_vec
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.location = (-430, -120)
        noise.inputs["Scale"].default_value = bump_scale
        noise.inputs["Detail"].default_value = 8.0
        noise.inputs["Roughness"].default_value = 0.62
        nt.links.new(mp.outputs["Vector"], noise.inputs["Vector"])

        if rough_var > 0:
            rmap = nt.nodes.new("ShaderNodeMapRange")
            rmap.location = (-200, 40)
            rmap.inputs["To Min"].default_value = max(0.03, rough - rough_var)
            rmap.inputs["To Max"].default_value = min(0.95, rough + rough_var)
            nt.links.new(noise.outputs["Fac"], rmap.inputs["Value"])
            nt.links.new(rmap.outputs["Result"], b.inputs["Roughness"])

        if bump_str > 0:
            bump = nt.nodes.new("ShaderNodeBump")
            bump.location = (-180, -180)
            bump.inputs["Strength"].default_value = bump_str
            bump.inputs["Distance"].default_value = 0.004
            nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
            nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])

    m.diffuse_color = (*color, alpha)
    MATS[name] = m
    return m

cast_alu = pbr_metal("CastAluminum", (0.20, 0.22, 0.25), rough=0.46, metal=0.88, bump_scale=130, bump_str=0.14, rough_var=0.10)
cast_head = pbr_metal("CastHead", (0.27, 0.29, 0.32), rough=0.42, metal=0.90, bump_scale=110, bump_str=0.12, rough_var=0.09)
cut_face = pbr_metal("CutFaceAccent", (0.64, 0.34, 0.14), rough=0.30, metal=0.78, bump_scale=95, bump_str=0.05, rough_var=0.05)
honed_liner = pbr_metal("HonedLiner", (0.34, 0.36, 0.40), rough=0.22, metal=0.96, bump_scale=180, bump_str=0.04, rough_var=0.05, scale_vec=(1.0, 1.0, 8.0))
piston_alloy = pbr_metal("PistonAlloy", (0.68, 0.70, 0.72), rough=0.24, metal=0.97, bump_scale=140, bump_str=0.035, rough_var=0.05, scale_vec=(1.0, 1.0, 14.0))
piston_crown = pbr_metal("PistonCrownSoot", (0.14, 0.12, 0.10), rough=0.62, metal=0.45, bump_scale=90, bump_str=0.16, rough_var=0.12)
piston_ring_m = pbr_metal("PistonRing", (0.12, 0.13, 0.15), rough=0.22, metal=0.96, bump_scale=60, bump_str=0.02, rough_var=0.04)
forged_steel = pbr_metal("ForgedSteel", (0.26, 0.28, 0.31), rough=0.40, metal=0.94, bump_scale=95, bump_str=0.14, rough_var=0.09)
chrome_steel = pbr_metal("ChromeSteel", (0.82, 0.85, 0.88), rough=0.11, metal=0.99, bump_scale=45, bump_str=0.015, rough_var=0.03)
dark_iron = pbr_metal("DarkIron", (0.08, 0.09, 0.11), rough=0.50, metal=0.80, bump_scale=90, bump_str=0.12, rough_var=0.08)
bronze = pbr_metal("Bronze", (0.76, 0.48, 0.20), rough=0.26, metal=0.96, bump_scale=70, bump_str=0.04, rough_var=0.05)
copper_gasket = pbr_metal("CopperGasket", (0.82, 0.40, 0.18), rough=0.28, metal=0.95, bump_scale=80, bump_str=0.03, rough_var=0.04)
spring_gold = pbr_metal("SpringSteel", (0.85, 0.56, 0.12), rough=0.25, metal=0.95, bump_scale=50, bump_str=0.03, rough_var=0.05)
intake_blue = pbr_metal("IntakeValve", (0.16, 0.48, 0.90), rough=0.22, metal=0.90, bump_scale=60, bump_str=0.03, rough_var=0.04)
exhaust_red = pbr_metal("ExhaustValve", (0.80, 0.22, 0.09), rough=0.28, metal=0.88, bump_scale=60, bump_str=0.05, rough_var=0.06)
ceramic = pbr_metal("Ceramic", (0.90, 0.90, 0.87), rough=0.18, metal=0.0, bump_scale=50, bump_str=0.02, rough_var=0.04, coat=0.6)
rubber_belt = pbr_metal("TimingBelt", (0.035, 0.038, 0.042), rough=0.78, metal=0.0, bump_scale=150, bump_str=0.16, rough_var=0.06)
bolt_steel = pbr_metal("BoltSteel", (0.62, 0.65, 0.70), rough=0.24, metal=0.98, bump_scale=60, bump_str=0.03, rough_var=0.04)
coil_red = pbr_metal("CoilPack", (0.65, 0.08, 0.06), rough=0.38, metal=0.1, bump_scale=80, bump_str=0.04, rough_var=0.05, coat=0.35)
coolant_m = pbr_metal("Coolant", (0.04, 0.48, 0.92), rough=0.12, metal=0.0, bump_scale=20, bump_str=0.03, rough_var=0.02, emission=(0.04, 0.42, 0.95), em_str=0.45, alpha=0.52)
oil_m = pbr_metal("MotorOil", (0.34, 0.16, 0.02), rough=0.06, metal=0.0, bump_scale=12, bump_str=0.02, rough_var=0.01, coat=0.9, alpha=0.88)
back_wall_m = pbr_metal("BackWallDark", (0.045, 0.050, 0.060), rough=0.58, metal=0.65, bump_scale=120, bump_str=0.10, rough_var=0.08)

spark_m = pbr_metal("SparkArc", (0.70, 0.92, 1.0), rough=0.0, metal=0.0, bump_str=0.0, rough_var=0.0, emission=(0.55, 0.88, 1.0), em_str=7.5)
text_white = pbr_metal("TextWhite", (0.94, 0.96, 0.98), rough=0.2, metal=0.0, bump_str=0.0, rough_var=0.0, emission=(0.94, 0.96, 0.98), em_str=0.92)
text_accent = pbr_metal("TextAccent", (1.0, 0.56, 0.16), rough=0.2, metal=0.0, bump_str=0.0, rough_var=0.0, emission=(1.0, 0.56, 0.16), em_str=1.05)
text_dim = pbr_metal("TextDim", (0.60, 0.66, 0.74), rough=0.2, metal=0.0, bump_str=0.0, rough_var=0.0, emission=(0.55, 0.62, 0.72), em_str=0.70)

# Soft gradient feathered fuel injector mist shader (no hard paper-cone edge!)
def make_spray_shader():
    m = bpy.data.materials.new("FuelSpraySoft")
    if hasattr(m, "surface_render_method"):
        m.surface_render_method = 'BLENDED'
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (650, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (350, 0)
    bsdf.inputs["Base Color"].default_value = (0.18, 0.74, 1.0, 1.0)
    bsdf.inputs["Emission Color"].default_value = (0.18, 0.74, 1.0, 1.0)
    bsdf.inputs["Emission Strength"].default_value = 2.0
    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-600, -80)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep.location = (-400, 60)
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.location = (-160, 100)
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    e1 = ramp.color_ramp.elements.new(0.75)
    e1.color = (0.55, 0.55, 0.55, 1.0)
    ramp.color_ramp.elements[1].position = 1.0
    ramp.color_ramp.elements[1].color = (0.95, 0.95, 0.95, 1.0)
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    fres = nt.nodes.new("ShaderNodeLayerWeight")
    fres.location = (-400, -180)
    fres.inputs["Blend"].default_value = 0.45
    inv_f = nt.nodes.new("ShaderNodeMath")
    inv_f.operation = 'SUBTRACT'
    inv_f.inputs[0].default_value = 1.0
    inv_f.location = (-160, -180)
    nt.links.new(fres.outputs["Facing"], inv_f.inputs[1])
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = 'MULTIPLY'
    mul.location = (90, -40)
    nt.links.new(ramp.outputs["Color"], mul.inputs[0])
    nt.links.new(inv_f.outputs["Value"], mul.inputs[1])
    nt.links.new(mul.outputs["Value"], bsdf.inputs["Alpha"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return m

fuel_spray_m = make_spray_shader()

# Dynamic animated combustion chamber gas shader (noise + fresnel + emission + alpha)
def make_gas_shader():
    m = bpy.data.materials.new("ChamberGasDynamic")
    if hasattr(m, "surface_render_method"):
        m.surface_render_method = 'BLENDED'
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (650, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (320, 0)
    bsdf.inputs["Roughness"].default_value = 0.8

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-750, -80)
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.name = "GAS_MAP"
    mp.location = (-560, -80)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.location = (-340, -80)
    noise.inputs["Scale"].default_value = 6.5
    noise.inputs["Detail"].default_value = 5.0
    noise.inputs["Roughness"].default_value = 0.65
    nt.links.new(mp.outputs["Vector"], noise.inputs["Vector"])

    fres = nt.nodes.new("ShaderNodeLayerWeight")
    fres.location = (-340, 180)
    fres.inputs["Blend"].default_value = 0.35

    mul_a = nt.nodes.new("ShaderNodeMath")
    mul_a.operation = 'MULTIPLY'
    mul_a.location = (-80, 60)
    nt.links.new(noise.outputs["Fac"], mul_a.inputs[0])
    nt.links.new(fres.outputs["Facing"], mul_a.inputs[1])

    col_val = nt.nodes.new("ShaderNodeRGB")
    col_val.name = "GAS_COLOR"
    col_val.location = (-340, 340)
    col_val.outputs[0].default_value = (0.10, 0.55, 1.0, 1.0)

    em_val = nt.nodes.new("ShaderNodeValue")
    em_val.name = "GAS_EMIT"
    em_val.location = (-340, -280)
    em_val.outputs[0].default_value = 1.6

    alpha_val = nt.nodes.new("ShaderNodeValue")
    alpha_val.name = "GAS_ALPHA"
    alpha_val.location = (-340, -390)
    alpha_val.outputs[0].default_value = 0.45

    mul_op = nt.nodes.new("ShaderNodeMath")
    mul_op.operation = 'MULTIPLY'
    mul_op.location = (110, -180)
    nt.links.new(mul_a.outputs["Value"], mul_op.inputs[0])
    nt.links.new(alpha_val.outputs[0], mul_op.inputs[1])

    nt.links.new(col_val.outputs[0], bsdf.inputs["Base Color"])
    nt.links.new(col_val.outputs[0], bsdf.inputs["Emission Color"])
    nt.links.new(em_val.outputs[0], bsdf.inputs["Emission Strength"])
    nt.links.new(mul_op.outputs["Value"], bsdf.inputs["Alpha"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return m, col_val, em_val, alpha_val, mp

gas_mat, gas_col_node, gas_em_node, gas_alpha_node, gas_map_node = make_gas_shader()

# Dynamic turbulent expanding flame kernel shader
def make_flame_shader():
    m = bpy.data.materials.new("FlameKernelDynamic")
    if hasattr(m, "surface_render_method"):
        m.surface_render_method = 'BLENDED'
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (760, 0)
    em = nt.nodes.new("ShaderNodeEmission")
    em.location = (220, 120)
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    tr.location = (220, -100)
    mix_s = nt.nodes.new("ShaderNodeMixShader")
    mix_s.location = (500, 40)

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-860, 0)
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.name = "FLAME_MAP"
    mp.location = (-670, 0)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.location = (-460, 0)
    noise.inputs["Scale"].default_value = 5.2
    noise.inputs["Detail"].default_value = 7.0
    noise.inputs["Roughness"].default_value = 0.68
    nt.links.new(mp.outputs["Vector"], noise.inputs["Vector"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.location = (-160, 180)
    els = ramp.color_ramp.elements
    els[0].position = 0.20
    els[0].color = (0.52, 0.04, 0.002, 1.0)
    e_mid = ramp.color_ramp.elements.new(0.50)
    e_mid.color = (1.0, 0.18, 0.008, 1.0)
    els[1].position = 0.76
    els[1].color = (1.0, 0.52, 0.04, 1.0)
    e_core = ramp.color_ramp.elements.new(0.92)
    e_core.color = (1.0, 0.88, 0.36, 1.0)
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])

    fres = nt.nodes.new("ShaderNodeLayerWeight")
    fres.location = (-460, -240)
    fres.inputs["Blend"].default_value = 0.45

    inv_f = nt.nodes.new("ShaderNodeMath")
    inv_f.operation = 'SUBTRACT'
    inv_f.inputs[0].default_value = 1.0
    inv_f.location = (-230, -240)
    nt.links.new(fres.outputs["Fresnel"], inv_f.inputs[1])

    mul_m = nt.nodes.new("ShaderNodeMath")
    mul_m.operation = 'MULTIPLY'
    mul_m.location = (-10, -140)
    nt.links.new(inv_f.outputs["Value"], mul_m.inputs[0])
    nt.links.new(noise.outputs["Fac"], mul_m.inputs[1])

    str_val = nt.nodes.new("ShaderNodeValue")
    str_val.name = "FLAME_STR"
    str_val.location = (-160, -10)
    str_val.outputs[0].default_value = 3.8

    op_val = nt.nodes.new("ShaderNodeValue")
    op_val.name = "FLAME_OP"
    op_val.location = (-10, -300)
    op_val.outputs[0].default_value = 0.9

    mul_op = nt.nodes.new("ShaderNodeMath")
    mul_op.operation = 'MULTIPLY'
    mul_op.location = (220, -260)
    nt.links.new(mul_m.outputs["Value"], mul_op.inputs[0])
    nt.links.new(op_val.outputs[0], mul_op.inputs[1])

    nt.links.new(ramp.outputs["Color"], em.inputs["Color"])
    nt.links.new(str_val.outputs[0], em.inputs["Strength"])
    nt.links.new(mul_op.outputs["Value"], mix_s.inputs["Fac"])
    nt.links.new(tr.outputs["BSDF"], mix_s.inputs[1])
    nt.links.new(em.outputs["Emission"], mix_s.inputs[2])
    nt.links.new(mix_s.outputs["Shader"], out.inputs["Surface"])
    return m, str_val, op_val, mp

flame_mat, flame_str_node, flame_op_node, flame_map_node = make_flame_shader()

# Soft feathered wispy intake/exhaust particle materials (invisible edges via Layer Weight!)
def make_particle_mat(name, rgb, em_str=1.5, alpha=0.52):
    m = bpy.data.materials.new(name)
    if hasattr(m, "surface_render_method"):
        m.surface_render_method = 'BLENDED'
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (520, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (220, 0)
    bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
    bsdf.inputs["Emission Color"].default_value = (*rgb, 1.0)
    bsdf.inputs["Emission Strength"].default_value = em_str
    bsdf.inputs["Roughness"].default_value = 0.9
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.location = (-360, -100)
    lw.inputs["Blend"].default_value = 0.55
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.location = (-120, -100)
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (alpha, alpha, alpha, 1.0)
    ramp.color_ramp.elements[1].position = 0.65
    ramp.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
    nt.links.new(lw.outputs["Facing"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Alpha"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return m

p_in_m = make_particle_mat("IntakeMist", (0.08, 0.56, 1.0), em_str=1.45, alpha=0.52)
p_out_m = make_particle_mat("ExhaustSmoke", (0.85, 0.36, 0.12), em_str=1.10, alpha=0.45)

# ---------- Geometry Helpers ----------
def link_obj(obj, collection=col_eng, parent=None):
    collection.objects.link(obj)
    if parent is not None:
        obj.parent = parent
    return obj

def empty(name, pos=(0, 0, 0), parent=None, collection=col_eng):
    o = bpy.data.objects.new(name, None)
    o.location = pos
    o.empty_display_size = 0.08
    return link_obj(o, collection, parent)

def fix_normals(me):
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()

def add_bevel(obj, width=0.012, segments=2):
    mod = obj.modifiers.new("Bevel", 'BEVEL')
    mod.width = width
    mod.segments = segments
    mod.limit_method = 'ANGLE'
    return obj

def box(name, size, pos, material, parent=None, bevel=0.012, origin_z=0.0, collection=col_eng):
    x, y, z = (s / 2 for s in size)
    lo, hi = -z + origin_z, z + origin_z
    v = [(-x, -y, lo), (x, -y, lo), (x, y, lo), (-x, y, lo),
         (-x, -y, hi), (x, -y, hi), (x, y, hi), (-x, y, hi)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(v, [], f)
    me.materials.append(material)
    o = bpy.data.objects.new(name, me)
    o.location = pos
    if bevel > 0:
        add_bevel(o, bevel, 2)
    return link_obj(o, collection, parent)

def cyl(name, r, length, pos, material, axis="Z", parent=None, sides=40, bevel=0.0, collection=col_eng):
    v = [(r * math.cos(2 * math.pi * i / sides), r * math.sin(2 * math.pi * i / sides), h)
         for h in (-length / 2, length / 2) for i in range(sides)]
    f = [tuple(range(sides - 1, -1, -1)), tuple(range(sides, 2 * sides))]
    f += [(i, (i + 1) % sides, (i + 1) % sides + sides, i + sides) for i in range(sides)]
    if axis == "X":
        v = [(c, a, b) for a, b, c in v]
    elif axis == "Y":
        v = [(b, c, a) for a, b, c in v]
    me = bpy.data.meshes.new(name)
    me.from_pydata(v, [], f)
    me.materials.append(material)
    if sides > 8:
        me.polygons.foreach_set("use_smooth", [False, False] + [True] * sides)
    o = bpy.data.objects.new(name, me)
    o.location = pos
    if bevel > 0:
        add_bevel(o, bevel, 2)
    return link_obj(o, collection, parent)

def half_cyl_shell(name, r_in, r_out, length, pos, material, cut_mat=None, sides=44, a_start=-math.pi*0.02, a_end=math.pi*1.02, parent=None):
    """Creates a rear-half cutaway hollow cylinder shell opening toward -Y."""
    bm = bmesh.new()
    rings = []
    for z in (-length / 2, length / 2):
        r_i, r_o = [], []
        for i in range(sides + 1):
            a = a_start + (a_end - a_start) * i / sides
            cx, sy = math.cos(a), math.sin(a)
            r_i.append(bm.verts.new((r_in * cx, r_in * sy, z)))
            r_o.append(bm.verts.new((r_out * cx, r_out * sy, z)))
        rings.append((r_i, r_o))
    (bi, bo), (ti, to) = rings
    for i in range(sides):
        bm.faces.new((bi[i], bi[i + 1], ti[i + 1], ti[i])).material_index = 0   # inner wall
        bm.faces.new((bo[i], to[i], to[i + 1], bo[i + 1])).material_index = 0   # outer wall
        bm.faces.new((ti[i], ti[i + 1], to[i + 1], to[i])).material_index = 0   # top cap
        bm.faces.new((bo[i], bo[i + 1], bi[i + 1], bi[i])).material_index = 0   # bottom cap
    # Cutaway flat end faces (use bright machined accent material!)
    f1 = bm.faces.new((bi[0], bo[0], to[0], ti[0]))
    f2 = bm.faces.new((bo[-1], bi[-1], ti[-1], to[-1]))
    mat_idx = 1 if cut_mat is not None else 0
    f1.material_index = mat_idx
    f2.material_index = mat_idx
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(material)
    if cut_mat is not None:
        me.materials.append(cut_mat)
    for p in me.polygons:
        p.use_smooth = (p.material_index == 0 and abs(p.normal.z) < 0.85)
    o = bpy.data.objects.new(name, me)
    o.location = pos
    add_bevel(o, 0.006, 2)
    return link_obj(o, col_eng, parent)

def slab(name, outline, thickness, pos, material, plane="XZ", parent=None, bevel=0.0):
    n, t = len(outline), thickness / 2
    P = (lambda u, v, w: (u, w, v)) if plane == "XZ" else (lambda u, v, w: (w, u, v))
    verts = [P(u, v, -t) for u, v in outline] + [P(u, v, t) for u, v in outline]
    faces = [tuple(range(n)), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.materials.append(material)
    fix_normals(me)
    o = bpy.data.objects.new(name, me)
    o.location = pos
    if bevel > 0:
        add_bevel(o, bevel, 2)
    return link_obj(o, col_eng, parent)

def hull(points):
    pts = sorted(set((round(x, 5), round(y, 5)) for x, y in points))
    def cross(o, a, b): return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]

def arc(cx, cz, r, a0=0, a1=360, n=32):
    return [(cx + r * math.sin(math.radians(a0 + (a1 - a0) * i / n)),
             cz + r * math.cos(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]

def tube_curve(name, points, radius, material, parent=None, collection=col_eng, bevel_res=6, smooth=True):
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions = '3D'
    cu.bevel_depth = radius
    cu.bevel_resolution = bevel_res
    cu.use_fill_caps = True
    sp = cu.splines.new('NURBS' if smooth and len(points) >= 4 else 'POLY')
    sp.points.add(len(points) - 1)
    for p, co in zip(sp.points, points):
        p.co = (*co, 1.0)
    if sp.type == 'NURBS':
        sp.use_endpoint_u = True
        sp.order_u = min(4, len(points))
    cu.materials.append(material)
    o = bpy.data.objects.new(name, cu)
    return link_obj(o, collection, parent)

def hex_bolt(name, pos, radius=0.042, height=0.045, axis="Z", parent=None, washer=True):
    g = empty(name, pos, parent)
    if washer:
        cyl(name + "_w", radius * 1.38, height * 0.22, (0, 0, height * 0.11), chrome_steel, axis, g, 20)
    cyl(name + "_h", radius, height, (0, 0, height * 0.55 if washer else 0), bolt_steel, axis, g, 6, bevel=0.005)
    return g

def make_sprocket(name, r_pitch, teeth, thickness, pos, mat_body, parent=None, holes=6):
    pts = []
    tooth_h = r_pitch * 0.10
    for k in range(teeth):
        a0 = 360.0 * k / teeth
        step = 360.0 / teeth
        for frac, rad in ((0.0, r_pitch - tooth_h * 0.5),
                          (0.22, r_pitch + tooth_h * 0.55),
                          (0.50, r_pitch + tooth_h * 0.55),
                          (0.72, r_pitch - tooth_h * 0.5)):
            a = math.radians(a0 + step * frac)
            pts.append((rad * math.sin(a), rad * math.cos(a)))
    sp_root = empty(name, pos, parent)
    slab(name + "_teeth", pts, thickness, (0, 0, 0), mat_body, "XZ", sp_root, bevel=0.004)
    cyl(name + "_hub", r_pitch * 0.34, thickness * 1.35, (0, 0, 0), forged_steel, "Y", sp_root, 24, bevel=0.006)
    hex_bolt(name + "_bolt", (0, -thickness * 0.72, 0), radius=r_pitch * 0.16, height=0.032, axis="Y", parent=sp_root, washer=False)
    for k in range(holes):
        a = 2 * math.pi * k / holes
        rh = r_pitch * 0.62
        cyl(f"{name}_hole_{k}", r_pitch * 0.11, thickness * 1.04,
            (rh * math.sin(a), 0, rh * math.cos(a)), dark_iron, "Y", sp_root, 18)
    return sp_root

def make_sphere(name, r, material, pos=(0, 0, 0), parent=None, collection=col_vfx, sub=3):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(material)
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    o = bpy.data.objects.new(name, me)
    o.location = pos
    return link_obj(o, collection, parent)

# ---------- Engine Dimensions & Valve Timing ----------
R = 0.35          # Crank radius (stroke = 0.70)
L = 1.02          # Connecting rod length
BORE_R = 0.43     # Cylinder bore radius
HEAD_Z = 1.72     # Underside of cylinder head / deck
VALVE_Y = -0.04
LIFT = 0.088
ROLLER = 0.032
BASE = 0.088
SPRING_H = 0.27
CAM_Z = HEAD_Z + 0.56 + BASE + ROLLER
INLET_OPENS, OUTLET_OPENS, OPEN_FOR = 710, 490, 240
SPARK_AT = 348

def valve_lift(cycle, opens, height):
    u = ((cycle - opens) % 720.0) / OPEN_FOR
    return height * 0.5 * (1.0 - math.cos(2.0 * math.pi * u)) if u < 1.0 else 0.0

def lobe_profile(lift_at, base, roller):
    pitch = []
    for i in range(180):
        a = 2.0 * math.pi * i / 180.0
        r = base + roller + lift_at((2.0 * (180.0 - math.degrees(a))) % 720.0)
        pitch.append((r * math.sin(a), r * math.cos(a)))
    out = []
    for i, (x, z) in enumerate(pitch):
        tx, tz = pitch[(i + 1) % 180][0] - pitch[i - 1][0], pitch[(i + 1) % 180][1] - pitch[i - 1][1]
        nx, nz = tz, -tx
        if nx * x + nz * z < 0:
            nx, nz = -nx, -nz
        d = math.hypot(nx, nz)
        out.append((x - roller * nx / d, z - roller * nz / d))
    return out

def smooth01(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)

def mix_rgb(c0, c1, k):
    return tuple(a + (b - a) * k for a, b in zip(c0, c1))

# ---------- Build Cutaway Single-Cylinder DOHC Engine ----------
E = empty("EngineRoot", (0, 0, 0))

# 1. Rear honed cylinder liner + outer cast aluminum block cutaway + cooling water jackets
half_cyl_shell("CylinderLiner", BORE_R, BORE_R + 0.055, 1.08, (0, 0, 1.18), honed_liner, cut_face, sides=48)
half_cyl_shell("WaterJacket", BORE_R + 0.060, BORE_R + 0.145, 0.88, (0, 0, 1.24), coolant_m, None, sides=36, a_start=0.05, a_end=math.pi-0.05)
half_cyl_shell("OuterBlockCast", BORE_R + 0.148, BORE_R + 0.245, 1.10, (0, 0, 1.18), cast_alu, cut_face, sides=48)

# Side casting ribs on block
for s in (-1, 1):
    for rz in (0.82, 1.12, 1.42):
        box(f"BlockRib_{s}_{rz}", (0.14, 0.28, 0.045), (s * (BORE_R + 0.29), 0.18, rz), cast_alu, E, bevel=0.008)

# Crankcase rear cradle + lower cutaway sump (oil pan) with glossy motor oil
box("CrankcaseBack", (1.42, 0.10, 1.12), (0, 0.48, 0.22), cast_alu, E, bevel=0.025)
for s in (-1, 1):
    box(f"CrankcaseWall_{s}", (0.14, 0.62, 0.82), (s * 0.64, 0.22, 0.30), cast_alu, E, bevel=0.02)
box("OilPanFloor", (1.36, 0.68, 0.08), (0, 0.20, -0.58), dark_iron, E, bevel=0.02)
for s in (-1, 1):
    box(f"OilPanSide_{s}", (0.08, 0.66, 0.30), (s * 0.64, 0.20, -0.44), dark_iron, E, bevel=0.015)
box("OilPanBack", (1.28, 0.06, 0.30), (0, 0.50, -0.44), dark_iron, E, bevel=0.01)
box("OilPool", (1.20, 0.54, 0.14), (0, 0.22, -0.47), oil_m, E, bevel=0.015)

# Copper head gasket + cutaway cylinder head deck + camshaft carrier
half_cyl_shell("HeadGasket", BORE_R - 0.005, BORE_R + 0.25, 0.022, (0, 0, HEAD_Z + 0.010), copper_gasket, None, sides=40)
for x, w in ((-0.54, 0.34), (0.0, 0.15), (0.54, 0.34)):
    box(f"HeadDeck_{x}", (w, 0.58, 0.16), (x, 0.16, HEAD_Z + 0.10), cast_head, E, bevel=0.014)
box("HeadBackWall", (1.42, 0.12, 0.62), (0, 0.44, HEAD_Z + 0.33), cast_head, E, bevel=0.02)
for s in (-1, 1):
    hex_bolt(f"HeadBolt_{s}", (s * 0.56, -0.04, HEAD_Z + 0.19), radius=0.052, height=0.055, axis="Z", parent=E)
    hex_bolt(f"HeadBoltR_{s}", (s * 0.56, 0.26, HEAD_Z + 0.19), radius=0.052, height=0.055, axis="Z", parent=E)
# Highlight strip on head cut edge
for x, w in ((-0.54, 0.33), (0.54, 0.33)):
    box(f"HeadCutTrim_{x}", (w, 0.018, 0.15), (x, -0.132, HEAD_Z + 0.10), cut_face, E, bevel=0.003)

# Curved carved intake (left, cool blue-trimmed) & exhaust (right, heat-tinted) port runners
IN_PORT_PTS = [(-1.35, 0.05, HEAD_Z + 0.46), (-0.72, 0.05, HEAD_Z + 0.44), (-0.36, 0.02, HEAD_Z + 0.28), (-0.24, VALVE_Y, HEAD_Z + 0.08)]
EX_PORT_PTS = [(0.24, VALVE_Y, HEAD_Z + 0.08), (0.36, 0.02, HEAD_Z + 0.28), (0.72, 0.05, HEAD_Z + 0.44), (1.35, 0.05, HEAD_Z + 0.46)]
tube_curve("IntakePortBack", [(-1.35, 0.18, HEAD_Z + 0.46), (-0.70, 0.18, HEAD_Z + 0.44), (-0.35, 0.14, HEAD_Z + 0.27), (-0.23, 0.08, HEAD_Z + 0.07)], 0.135, cast_head, E)
tube_curve("ExhaustPortBack", [(0.23, 0.08, HEAD_Z + 0.07), (0.35, 0.14, HEAD_Z + 0.27), (0.70, 0.18, HEAD_Z + 0.44), (1.35, 0.18, HEAD_Z + 0.46)], 0.135, bronze, E)
# Lower & upper cutaway port rim rails so flow reads cleanly inside
for dz, off_r in ((-0.13, 0.024), (0.13, 0.024)):
    tube_curve(f"InRim_{dz}", [(p[0], -0.02, p[2] + dz) for p in IN_PORT_PTS], off_r, intake_blue, E)
    tube_curve(f"ExRim_{dz}", [(p[0], -0.02, p[2] + dz) for p in EX_PORT_PTS], off_r, exhaust_red, E)

# Direct Fuel Injector (angled inward on intake side, spraying right into the cylinder!)
inj = empty("FuelInjector", (-0.47, -0.10, HEAD_Z + 0.17), E)
inj.rotation_euler.y = math.radians(-44)
cyl("InjBody", 0.036, 0.26, (0, 0, 0.14), dark_iron, "Z", inj, 20, bevel=0.004)
cyl("InjConnector", 0.044, 0.09, (0, 0, 0.28), coil_red, "Z", inj, 16, bevel=0.005)
cyl("InjTip", 0.018, 0.12, (0, 0, -0.04), chrome_steel, "Z", inj, 16)
# Fuel spray mist cone (animated during intake stroke!)
spray_bm = bmesh.new()
bmesh.ops.create_cone(spray_bm, cap_ends=False, cap_tris=False, segments=24, radius1=0.14, radius2=0.012, depth=0.38)
spray_me = bpy.data.meshes.new("FuelSprayCone")
spray_bm.to_mesh(spray_me)
spray_bm.free()
spray_me.materials.append(fuel_spray_m)
spray_me.polygons.foreach_set("use_smooth", [True] * len(spray_me.polygons))
fuel_spray = bpy.data.objects.new("FuelSprayCone", spray_me)
fuel_spray.location = (0, 0, -0.27)
link_obj(fuel_spray, col_vfx, inj)

# 2. DOHC Valves, guides, seats, double springs & roller followers
def build_valve(x, mat_head, opens, name):
    # Valve guide & seat
    cyl(name + "_seat", 0.145, 0.032, (x, VALVE_Y, HEAD_Z + 0.015), bronze, "Z", E, 28)
    cyl(name + "_guide", 0.048, 0.13, (x, VALVE_Y, HEAD_Z + 0.19), bronze, "Z", E, 20)
    # Moving valve assembly
    g = empty(name, (x, VALVE_Y, HEAD_Z), E)
    cyl(name + "_head", 0.138, 0.042, (0, 0, 0.012), mat_head, "Z", g, 32, bevel=0.005)
    cyl(name + "_stem", 0.025, 0.54, (0, 0, 0.27), chrome_steel, "Z", g, 20)
    cyl(name + "_retainer", 0.082, 0.032, (0, 0, 0.495), forged_steel, "Z", g, 24, bevel=0.004)
    box(name + "_holder", (0.056, 0.082, 0.068), (0, 0, 0.53), chrome_steel, g, bevel=0.008)
    cyl(name + "_roller", ROLLER, 0.056, (0, 0, 0.56), chrome_steel, "Y", g, 24)
    # Helical valve spring (compresses cleanly)
    coil_pts = [(0.068 * math.cos(i * 0.85), 0.068 * math.sin(i * 0.85), SPRING_H * i / 47.0) for i in range(48)]
    sp = tube_curve(name + "_spring", coil_pts, 0.014, spring_gold, E, bevel_res=5, smooth=True)
    sp.location = (x, VALVE_Y, HEAD_Z + 0.22)
    return g, sp

inlet_v, inlet_sp = build_valve(-0.23, intake_blue, INLET_OPENS, "InletValve")
outlet_v, outlet_sp = build_valve(0.23, exhaust_red, OUTLET_OPENS, "ExhaustValve")

# Camshafts (exact roller-follower lobes + cam bearing towers + rear shafts)
def build_camshaft(x, opens, name):
    c = empty(name, (x, VALVE_Y, CAM_Z), E)
    slab(name + "_lobe", lobe_profile(lambda cy: valve_lift(cy, opens, LIFT), BASE, ROLLER),
         0.095, (0, 0, 0), chrome_steel, "XZ", c, bevel=0.005)
    cyl(name + "_shaft", 0.048, 0.52, (0, 0.23, 0), chrome_steel, "Y", c, 28)
    cyl(name + "_pin", 0.015, 0.12, (0, -0.02, 0.058), dark_iron, "Y", c, 12)
    # Cam bearing tower
    box(name + "_tower", (0.17, 0.13, CAM_Z - HEAD_Z - 0.16), (x, 0.26, (CAM_Z + HEAD_Z + 0.16) / 2), cast_head, E, bevel=0.012)
    # Rear sprocket (2x radius of crank sprocket -> spins at half crank speed!)
    return c

inlet_cam = build_camshaft(-0.23, INLET_OPENS, "InletCamshaft")
outlet_cam = build_camshaft(0.23, OUTLET_OPENS, "OutletCamshaft")

# Timing drive on rear/side plane (y = +0.52 so it frames cleanly behind the cutaway in 3/4 view!)
TIMING_Y = 0.55
CRANK_SP_R = 0.18
CAM_SP_R = 0.36  # EXACT 2:1 diameter ratio!
crank_sprocket = make_sprocket("CrankSprocket", CRANK_SP_R, 18, 0.075, (0, TIMING_Y, 0), forged_steel, E, holes=5)
in_sprocket = make_sprocket("InCamSprocket", CAM_SP_R, 36, 0.075, (-0.39, TIMING_Y, CAM_Z), cast_head, E, holes=6)
out_sprocket = make_sprocket("OutCamSprocket", CAM_SP_R, 36, 0.075, (0.39, TIMING_Y, CAM_Z), cast_head, E, holes=6)
# Drive shafts connecting front cam lobes to offset timing gears (subtle rear housing silhouette)
for sx, cx_pos in ((-0.39, -0.23), (0.39, 0.23)):
    box(f"CamCarrier_{sx}", (0.18, 0.10, 0.10), ((sx + cx_pos) / 2, 0.44, CAM_Z), cast_head, E, bevel=0.01)

# Timing belt/chain path loop with animated chain links
CHAIN_PATH = []
def add_arc_pts(cx, cz, r, a0_deg, a1_deg, n):
    for i in range(n):
        a = math.radians(a0_deg + (a1_deg - a0_deg) * i / n)
        CHAIN_PATH.append((cx + r * math.sin(a), cz + r * math.cos(a)))

add_arc_pts(-0.39, CAM_Z, CAM_SP_R + 0.032, 260, 360, 14)
add_arc_pts(0.39, CAM_Z, CAM_SP_R + 0.032, 0, 100, 14)
add_arc_pts(0.0, 0.0, CRANK_SP_R + 0.032, 95, 265, 14)
# Build dense smooth perimeter distance lookup for constant-speed chain links
def sample_closed_loop(pts, u):
    segs = []
    total = 0.0
    for i in range(len(pts)):
        p0, p1 = pts[i], pts[(i + 1) % len(pts)]
        d = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        segs.append((p0, p1, d))
        total += d
    dist = (u % 1.0) * total
    acc = 0.0
    for p0, p1, d in segs:
        if acc + d >= dist:
            k = (dist - acc) / max(d, 1e-6)
            x = p0[0] + (p1[0] - p0[0]) * k
            z = p0[1] + (p1[1] - p0[1]) * k
            ang = math.atan2(p1[0] - p0[0], p1[1] - p0[1])
            return x, z, ang
        acc += d
    return pts[0][0], pts[0][1], 0.0

CHAIN_LEN = sum(math.hypot(CHAIN_PATH[(i+1)%len(CHAIN_PATH)][0]-CHAIN_PATH[i][0],
                           CHAIN_PATH[(i+1)%len(CHAIN_PATH)][1]-CHAIN_PATH[i][1]) for i in range(len(CHAIN_PATH)))
# Smooth belt core + animated metal chain links so motion reads unmistakably!
belt_pts = [(p[0], TIMING_Y, p[1]) for p in CHAIN_PATH]
cu_belt = bpy.data.curves.new("TimingBeltLoop", 'CURVE')
cu_belt.dimensions = '3D'
cu_belt.bevel_depth = 0.024
sp_belt = cu_belt.splines.new('POLY')
sp_belt.use_cyclic_u = True
sp_belt.points.add(len(belt_pts) - 1)
for p, co in zip(sp_belt.points, belt_pts):
    p.co = (*co, 1.0)
cu_belt.materials.append(rubber_belt)
link_obj(bpy.data.objects.new("TimingBeltLoop", cu_belt), col_eng, E)

NUM_LINKS = 44
chain_links = [box(f"ChainLink_{i}", (0.042, 0.088, 0.036), (0, TIMING_Y, 0), chrome_steel, E, bevel=0.005)
               for i in range(NUM_LINKS)]

# 3. Spark Plug & Ignition Coil Pack
plug = empty("SparkPlug", (0, -0.05, HEAD_Z), E)
cyl("PlugGround", 0.012, 0.08, (0.018, 0, -0.028), chrome_steel, "Z", plug, 10)
cyl("PlugCenter", 0.011, 0.09, (0, 0, -0.02), copper_gasket, "Z", plug, 12)
cyl("PlugThread", 0.056, 0.17, (0, 0, 0.10), forged_steel, "Z", plug, 24)
cyl("PlugHex", 0.082, 0.085, (0, 0, 0.22), chrome_steel, "Z", plug, 6, bevel=0.005)
cyl("PlugInsulator", 0.048, 0.26, (0, 0, 0.39), ceramic, "Z", plug, 24)
for rz in (0.31, 0.36, 0.41, 0.46):
    cyl(f"PlugRib_{rz}", 0.056, 0.022, (0, 0, rz), ceramic, "Z", plug, 24, bevel=0.005)
cyl("CoilBoot", 0.068, 0.22, (0, 0, 0.62), dark_iron, "Z", plug, 24, bevel=0.008)
box("CoilTop", (0.19, 0.16, 0.10), (0, 0.02, 0.76), coil_red, plug, bevel=0.015)

# Branching Electric Spark Arc
spark = empty("SparkArc", (0, -0.14, HEAD_Z - 0.075), E, col_vfx)
rng = random.Random(42)
for i in range(9):
    ang = i * 2.0 * math.pi / 9.0
    pts = [(0, 0, 0)]
    steps = 4
    rad_max = rng.uniform(0.11, 0.20)
    for k in range(1, steps + 1):
        u = k / steps
        jitter_x = rng.uniform(-0.022, 0.022) if k < steps else 0.0
        jitter_z = rng.uniform(-0.022, 0.022) if k < steps else 0.0
        pts.append((rad_max * u * math.cos(ang) + jitter_x, -0.02 * u, rad_max * 0.62 * u * math.sin(ang) + jitter_z))
    tube_curve(f"Arc_{i}", pts, 0.0055, spark_m, spark, collection=col_vfx, smooth=False)

# 4. Detailed Piston (crown with carbon soot, 3 rings, wrist pin bosses)
piston = empty("Piston", (0, 0, 0), E)
cyl("PistonBody", 0.422, 0.34, (0, 0, 0.01), piston_alloy, "Z", piston, 56, bevel=0.006)
cyl("PistonCrown", 0.405, 0.016, (0, 0, 0.184), piston_crown, "Z", piston, 56, bevel=0.005)
# 2 compression rings + 1 oil scraper ring
for idx, (zr, hr) in enumerate(((0.142, 0.015), (0.095, 0.015), (0.048, 0.022))):
    cyl(f"PistonRing_{idx}", 0.432, hr, (0, 0, zr), piston_ring_m if idx < 2 else chrome_steel, "Z", piston, 56, bevel=0.002)
# Recessed front face pocket showing wrist pin cleanly inside the skirt silhouette
box("PinBossL", (0.13, 0.14, 0.18), (-0.21, -0.10, -0.04), piston_alloy, piston, bevel=0.012)
box("PinBossR", (0.13, 0.14, 0.18), (0.21, -0.10, -0.04), piston_alloy, piston, bevel=0.012)
cyl("WristPin", 0.072, 0.50, (0, -0.04, -0.03), chrome_steel, "Y", piston, 28, bevel=0.005)
cyl("WristPinHole", 0.040, 0.51, (0, -0.04, -0.03), dark_iron, "Y", piston, 24)

# 5. Forged I-Beam Connecting Rod
rod = empty("ConnectingRod", (0, -0.34, 0), E)
slab("RodFlanges", [(-0.088, 0.05), (0.088, 0.05), (0.052, L - 0.05), (-0.052, L - 0.05)], 0.105, (0, 0, 0), forged_steel, "XZ", rod, bevel=0.014)
slab("RodWebRecess", [(-0.046, 0.18), (0.046, 0.18), (0.026, L - 0.17), (-0.026, L - 0.17)], 0.112, (0, 0, 0), dark_iron, "XZ", rod, bevel=0.005)
cyl("RodBigEnd", 0.155, 0.125, (0, 0, 0), forged_steel, "Y", rod, 36, bevel=0.008)
cyl("RodBigShell", 0.105, 0.132, (0, 0, 0), bronze, "Y", rod, 32)
box("BigEndSplit", (0.32, 0.132, 0.009), (0, 0, -0.02), dark_iron, rod, bevel=0.0)
for s in (-1, 1):
    cyl(f"RodBolt_{s}", 0.018, 0.24, (s * 0.118, -0.02, -0.06), chrome_steel, "Z", rod, 12)
    hex_bolt(f"RodNut_{s}", (s * 0.118, -0.02, -0.19), radius=0.032, height=0.04, axis="Z", parent=rod, washer=True)
cyl("RodSmallEnd", 0.112, 0.122, (0, 0, L), forged_steel, "Y", rod, 32, bevel=0.006)
cyl("SmallEndBush", 0.086, 0.130, (0, 0, L), bronze, "Y", rod, 28)

# 6. Counterweighted Forged Crankshaft
crank = empty("Crankshaft", (0, -0.22, 0), E)
cyl("MainJournal", 0.145, 0.65, (0, 0.16, 0), chrome_steel, "Y", crank, 40, bevel=0.008)
web_pts = hull(arc(0, 0, 0.18) + arc(0, R, 0.135) + arc(0, 0, 0.42, 124, 236, 28))
slab("CrankWebFront", web_pts, 0.095, (0, 0, 0), forged_steel, "XZ", crank, bevel=0.018)
slab("CrankWebRear", web_pts, 0.095, (0, 0.22, 0), forged_steel, "XZ", crank, bevel=0.018)
cyl("CrankPin", 0.092, 0.36, (0, -0.10, R), chrome_steel, "Y", crank, 32, bevel=0.006)
cyl("CrankNoseBolt", 0.048, 0.06, (0, -0.18, 0), bolt_steel, "Y", crank, 6, bevel=0.005)

# 7. Combustion Chamber Gas Cylinder + Turbulent Expanding Flame Kernel
gas_cyl = cyl("ChamberGas", BORE_R - 0.022, 1.0, (0, 0.0, HEAD_Z), gas_mat, "Z", E, sides=40, collection=col_vfx)
# Shift mesh vertices so origin is at the top face (HEAD_Z) -> scaling Z stretches straight downward!
for v in gas_cyl.data.vertices:
    v.co.z -= 0.5
gas_cyl.data.update()

flame_kernel = make_sphere("FlameKernel", 1.0, flame_mat, (0, -0.02, HEAD_Z - 0.08), E, collection=col_vfx, sub=4)
# Add organic displacement modifier driven by Clouds texture for real turbulent flame silhouette
f_tex = bpy.data.textures.new("FlameNoiseTex", 'CLOUDS')
f_tex.noise_scale = 0.42
f_tex.noise_depth = 3
disp = flame_kernel.modifiers.new("FlameTurb", 'DISPLACE')
disp.texture = f_tex
disp.strength = 0.22
disp.mid_level = 0.5

# 8. Flowing Port Gas Particles (swirling spheres along curved intake & exhaust paths)
def sample_poly(pts, u):
    n = len(pts) - 1
    u = max(0.0, min(0.9999, u))
    i = int(u * n)
    k = u * n - i
    p0, p1 = pts[i], pts[i + 1]
    return (p0[0] + (p1[0] - p0[0]) * k, p0[1] + (p1[1] - p0[1]) * k, p0[2] + (p1[2] - p0[2]) * k)

FLOW_IN = [make_sphere(f"InFlow_{i}", 0.040 + (i % 3) * 0.010, p_in_m, (0, 0, 0), E, col_vfx, sub=2) for i in range(18)]
FLOW_OUT = [make_sphere(f"OutFlow_{i}", 0.046 + (i % 3) * 0.012, p_out_m, (0, 0, 0), E, col_vfx, sub=2) for i in range(18)]
FLOW_IN_PATH = [(-1.35, -0.03, HEAD_Z + 0.45), (-0.75, -0.04, HEAD_Z + 0.43), (-0.36, -0.05, HEAD_Z + 0.27),
                (-0.24, -0.06, HEAD_Z + 0.05), (-0.20, -0.05, HEAD_Z - 0.16), (-0.06, -0.02, HEAD_Z - 0.34)]
FLOW_OUT_PATH = [(0.08, -0.02, HEAD_Z - 0.32), (0.22, -0.05, HEAD_Z - 0.12), (0.24, -0.06, HEAD_Z + 0.06),
                 (0.36, -0.05, HEAD_Z + 0.27), (0.75, -0.04, HEAD_Z + 0.43), (1.35, -0.03, HEAD_Z + 0.45)]

# ---------- Garage / Engineering Workshop Environment & Engine Test Stand ----------
FLOOR_Z = -1.65

garage_concrete = pbr_metal("GarageFloorConcrete", (0.11, 0.115, 0.125), rough=0.58, metal=0.05, bump_scale=22, bump_str=0.14, rough_var=0.18, coat=0.12)
garage_wall_m = pbr_metal("GarageWallUpper", (0.09, 0.10, 0.118), rough=0.78, metal=0.02, bump_scale=35, bump_str=0.08, rough_var=0.08)
garage_wainscot = pbr_metal("GarageWallLower", (0.06, 0.065, 0.075), rough=0.68, metal=0.05, bump_scale=42, bump_str=0.12, rough_var=0.08)
stripe_orange = pbr_metal("GarageStripe", (0.85, 0.34, 0.04), rough=0.45, metal=0.10, bump_scale=40, bump_str=0.02, rough_var=0.04)
stand_steel = pbr_metal("TestStandSteel", (0.07, 0.075, 0.085), rough=0.42, metal=0.86, bump_scale=75, bump_str=0.07, rough_var=0.06)
chest_red = pbr_metal("ToolChestRed", (0.58, 0.05, 0.04), rough=0.30, metal=0.35, bump_scale=60, bump_str=0.02, rough_var=0.04, coat=0.55)
tire_rubber = pbr_metal("SpareTireRubber", (0.03, 0.032, 0.036), rough=0.86, metal=0.0, bump_scale=120, bump_str=0.18, rough_var=0.05)
jug_amber = pbr_metal("OilJugAmber", (0.78, 0.44, 0.06), rough=0.34, metal=0.0, bump_scale=40, bump_str=0.03, rough_var=0.05, coat=0.4)
jug_blue = pbr_metal("CoolantJugBlue", (0.06, 0.36, 0.78), rough=0.34, metal=0.0, bump_scale=40, bump_str=0.03, rough_var=0.05, coat=0.4)
led_bar_m = pbr_metal("ShopLightLED", (0.92, 0.96, 1.0), rough=0.1, metal=0.0, bump_str=0.0, rough_var=0.0, emission=(0.90, 0.95, 1.0), em_str=6.5)
bp_board_m = pbr_metal("BlueprintBoard", (0.035, 0.09, 0.19), rough=0.55, metal=0.05, bump_scale=50, bump_str=0.02, rough_var=0.04)
bp_line_m = pbr_metal("BlueprintLines", (0.52, 0.78, 1.0), rough=0.2, metal=0.0, bump_str=0.0, rough_var=0.0, emission=(0.45, 0.74, 1.0), em_str=0.85)
peg_m = pbr_metal("Pegboard", (0.08, 0.085, 0.095), rough=0.72, metal=0.35, bump_scale=140, bump_str=0.14, rough_var=0.05)

# 1. Room shell: concrete floor + back wall + side walls + ceiling + steel I-beams
box("GarageFloor", (28.0, 24.0, 0.16), (0.0, -1.0, FLOOR_Z - 0.08), garage_concrete, bevel=0.0, collection=col_gar)
# Subtle concrete expansion joint strips on the floor
for jx in (-6.0, -2.0, 2.0, 6.0):
    box(f"FloorJointX_{jx}", (0.035, 22.0, 0.006), (jx, -1.0, FLOOR_Z + 0.002), dark_iron, bevel=0.0, collection=col_gar)
for jy in (-3.0, 1.0, 4.5):
    box(f"FloorJointY_{jy}", (24.0, 0.035, 0.006), (0.0, jy, FLOOR_Z + 0.002), dark_iron, bevel=0.0, collection=col_gar)

BACK_Y = 5.6
WALL_H = 8.4
box("BackWall", (28.0, 0.25, WALL_H), (0.0, BACK_Y, FLOOR_Z + WALL_H / 2), garage_wall_m, bevel=0.0, collection=col_gar)
box("BackWainscot", (28.0, 0.29, 1.55), (0.0, BACK_Y - 0.02, FLOOR_Z + 0.775), garage_wainscot, bevel=0.0, collection=col_gar)
box("BackStripe", (28.0, 0.31, 0.10), (0.0, BACK_Y - 0.03, FLOOR_Z + 1.58), stripe_orange, bevel=0.0, collection=col_gar)

for sx in (-10.5, 10.5):
    box(f"SideWall_{sx}", (0.25, 24.0, WALL_H), (sx, -1.0, FLOOR_Z + WALL_H / 2), garage_wall_m, bevel=0.0, collection=col_gar)
    box(f"SideWainscot_{sx}", (0.29, 24.0, 1.55), (sx, -1.0, FLOOR_Z + 0.775), garage_wainscot, bevel=0.0, collection=col_gar)
    box(f"SideStripe_{sx}", (0.31, 24.0, 0.10), (sx, -1.0, FLOOR_Z + 1.58), stripe_orange, bevel=0.0, collection=col_gar)

# Vertical structural wall columns along back wall
for px in (-7.2, -3.6, 3.6, 7.2):
    box(f"WallPillar_{px}", (0.30, 0.34, WALL_H), (px, BACK_Y - 0.16, FLOOR_Z + WALL_H / 2), dark_iron, bevel=0.01, collection=col_gar)

# Ceiling + steel beams + overhead LED linear shop lights
box("Ceiling", (28.0, 24.0, 0.25), (0.0, -1.0, FLOOR_Z + WALL_H), dark_iron, bevel=0.0, collection=col_gar)
for by in (-2.5, 1.5, 4.8):
    box(f"RoofBeam_{by}", (22.0, 0.26, 0.32), (0.0, by, FLOOR_Z + WALL_H - 0.24), stand_steel, bevel=0.01, collection=col_gar)
for lx, ly in ((-2.8, 2.2), (2.8, 2.2), (0.0, 4.2)):
    box(f"ShopFixture_{lx}_{ly}", (2.6, 0.26, 0.08), (lx, ly, 5.25), dark_iron, bevel=0.008, collection=col_gar)
    box(f"ShopLED_{lx}_{ly}", (2.42, 0.16, 0.03), (lx, ly, 5.20), led_bar_m, bevel=0.0, collection=col_gar)
    for rx in (-1.05, 1.05):
        cyl(f"FixtureRod_{lx}_{ly}_{rx}", 0.014, 1.35, (lx + rx, ly, 5.95), chrome_steel, "Z", None, 10, collection=col_gar)

# 2. Heavy Steel Engine Test Stand (grounds the cutaway engine physically to the garage floor!)
STAND_TOP_Z = -0.62
box("StandPlate", (1.92, 1.18, 0.09), (0.0, 0.18, STAND_TOP_Z - 0.045), stand_steel, bevel=0.012, collection=col_gar)
box("StandTrim", (1.94, 0.025, 0.05), (0.0, -0.41, STAND_TOP_Z - 0.045), stripe_orange, bevel=0.004, collection=col_gar)
for sx in (-0.82, 0.82):
    for sy in (-0.28, 0.64):
        leg_h = (STAND_TOP_Z - 0.09) - (FLOOR_Z + 0.06)
        box(f"StandLeg_{sx}_{sy}", (0.10, 0.10, leg_h), (sx, sy, FLOOR_Z + 0.06 + leg_h / 2), stand_steel, bevel=0.008, collection=col_gar)
        cyl(f"StandFoot_{sx}_{sy}", 0.095, 0.06, (sx, sy, FLOOR_Z + 0.03), tire_rubber, "Z", None, 20, collection=col_gar)
    box(f"StandRailY_{sx}", (0.07, 0.96, 0.07), (sx, 0.18, FLOOR_Z + 0.28), stand_steel, bevel=0.006, collection=col_gar)
box("StandRailX", (1.70, 0.07, 0.07), (0.0, 0.64, FLOOR_Z + 0.28), stand_steel, bevel=0.006, collection=col_gar)
box("StandShelf", (1.60, 0.84, 0.04), (0.0, 0.18, FLOOR_Z + 0.30), dark_iron, bevel=0.006, collection=col_gar)
for bx in (-0.72, 0.72):
    sb = cyl(f"StandBolt_{bx}", 0.034, 0.035, (bx, -0.22, STAND_TOP_Z + 0.016), bolt_steel, "Z", None, 6, bevel=0.004, collection=col_gar)
    cyl(f"StandWasher_{bx}", 0.050, 0.012, (bx, -0.22, STAND_TOP_Z + 0.006), chrome_steel, "Z", None, 18, collection=col_gar)

# 3. Workshop Props (background right, left & back wall for authentic garage depth!)
# Right: iconic red rolling mechanic tool chest
tc_root = empty("ToolChest", (4.55, 4.72, FLOOR_Z), None, col_gar)
box("ChestBody", (2.05, 0.78, 1.55), (0, 0, 0.88), chest_red, tc_root, bevel=0.02, collection=col_gar)
box("ChestTop", (2.12, 0.84, 0.07), (0, 0, 1.69), stand_steel, tc_root, bevel=0.01, collection=col_gar)
for dz in (0.34, 0.58, 0.82, 1.06, 1.28, 1.48):
    box(f"ChestDrawer_{dz}", (1.88, 0.035, 0.17), (0, -0.39, dz), dark_iron, tc_root, bevel=0.006, collection=col_gar)
    box(f"ChestHandle_{dz}", (1.25, 0.045, 0.03), (0, -0.425, dz + 0.04), chrome_steel, tc_root, bevel=0.004, collection=col_gar)
for cx in (-0.86, 0.86):
    for cy in (-0.28, 0.28):
        cyl(f"ChestWheel_{cx}_{cy}", 0.08, 0.06, (cx, cy, 0.08), tire_rubber, "X", tc_root, 18, collection=col_gar)

# Left: steel storage rack with spare tires & oil/coolant jugs
rack = empty("StorageRack", (-4.85, 4.68, FLOOR_Z), None, col_gar)
for rx in (-0.98, 0.98):
    for ry in (-0.36, 0.36):
        box(f"RackPost_{rx}_{ry}", (0.06, 0.06, 2.85), (rx, ry, 1.425), stand_steel, rack, bevel=0.005, collection=col_gar)
for rz in (0.18, 1.08, 1.98, 2.82):
    box(f"RackShelf_{rz}", (2.02, 0.78, 0.05), (0, 0, rz), dark_iron, rack, bevel=0.005, collection=col_gar)
# Spare tire resting on floor beside rack
bpy.ops.mesh.primitive_torus_add(major_radius=0.38, minor_radius=0.145, major_segments=36, minor_segments=16,
                                 location=(-3.10, 4.65, FLOOR_Z + 0.52), rotation=(math.pi / 2, 0, math.radians(-18)))
tire_o = bpy.context.active_object
tire_o.name = "SpareTire"
tire_o.data.materials.append(tire_rubber)
tire_o.data.polygons.foreach_set("use_smooth", [True] * len(tire_o.data.polygons))
for c in list(tire_o.users_collection):
    c.objects.unlink(tire_o)
col_gar.objects.link(tire_o)
# Oil & coolant jugs on the rack shelves
for jx, jm, jz in ((-0.52, jug_amber, 1.32), (-0.18, jug_amber, 1.32), (0.38, jug_blue, 1.32),
                   (-0.42, jug_blue, 2.22), (0.28, jug_amber, 2.22)):
    box(f"Jug_{jx}_{jz}", (0.22, 0.16, 0.36), (jx, 0.0, jz), jm, rack, bevel=0.03, collection=col_gar)
    cyl(f"JugCap_{jx}_{jz}", 0.04, 0.06, (jx, 0.0, jz + 0.21), dark_iron, "Z", rack, 12, collection=col_gar)
# Spare rim/tire lying on lower shelf
bpy.ops.mesh.primitive_torus_add(major_radius=0.28, minor_radius=0.10, major_segments=28, minor_segments=12,
                                 location=(-4.85, 4.68, FLOOR_Z + 0.30), rotation=(0, 0, 0))
st2 = bpy.context.active_object
st2.name = "RackTire"
st2.data.materials.append(tire_rubber)
st2.data.polygons.foreach_set("use_smooth", [True] * len(st2.data.polygons))
for c in list(st2.users_collection):
    c.objects.unlink(st2)
col_gar.objects.link(st2)

# Back wall: subtle framed blueprint board behind the engine + pegboard tool rack
box("BlueprintFrame", (3.65, 0.08, 2.15), (0.0, BACK_Y - 0.16, 1.95), dark_iron, bevel=0.015, collection=col_gar)
box("BlueprintPanel", (3.45, 0.04, 1.95), (0.0, BACK_Y - 0.18, 1.95), bp_board_m, bevel=0.005, collection=col_gar)
# Thin blueprint grid lines
for gx in (-1.3, -0.65, 0.0, 0.65, 1.3):
    box(f"BPGridV_{gx}", (0.014, 0.01, 1.78), (gx, BACK_Y - 0.205, 1.95), bp_line_m, bevel=0.0, collection=col_gar)
for gz in (1.28, 1.62, 1.95, 2.28, 2.62):
    box(f"BPGridH_{gz}", (3.25, 0.01, 0.014), (0.0, BACK_Y - 0.205, gz), bp_line_m, bevel=0.0, collection=col_gar)

# Pegboard with simple wrench silhouettes on right-back wall
box("PegboardPanel", (1.95, 0.06, 1.35), (4.55, BACK_Y - 0.15, 2.25), peg_m, bevel=0.01, collection=col_gar)
for wi in range(7):
    wh = 0.28 + wi * 0.08
    box(f"Wrench_{wi}", (0.055, 0.03, wh), (3.85 + wi * 0.22, BACK_Y - 0.20, 2.45 - wh / 2), chrome_steel, bevel=0.005, collection=col_gar)

# ---------- Studio + Garage Lighting + Dynamic Combustion Flash Light ----------
def add_area_light(name, pos, look_at, energy, size, color):
    ld = bpy.data.lights.new(name, 'AREA')
    ld.energy = energy
    ld.size = size
    ld.color = color
    lo = bpy.data.objects.new(name, ld)
    lo.location = pos
    lo.rotation_euler = (Vector(look_at) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
    return link_obj(lo, col_rig)

add_area_light("KeyLight", (4.0, -4.8, 4.0), (0.0, 0.0, 1.05), 390.0, 3.2, (1.0, 0.96, 0.90))
add_area_light("RimLight", (-4.2, 2.8, 3.8), (0.0, 0.0, 1.15), 440.0, 2.8, (0.58, 0.80, 1.0))
add_area_light("FillLight", (-4.8, -3.8, 1.4), (0.0, 0.0, 0.95), 115.0, 4.2, (0.78, 0.86, 1.0))
add_area_light("GarageOverhead", (0.0, 2.4, 5.05), (0.0, 3.8, 0.2), 260.0, 4.6, (0.90, 0.95, 1.0))
add_area_light("ChestWarmAccent", (4.6, 2.5, 2.8), (4.5, 4.8, 0.2), 140.0, 2.4, (1.0, 0.78, 0.54))
add_area_light("RackCoolAccent", (-4.8, 2.4, 2.9), (-4.6, 4.8, 0.2), 120.0, 2.4, (0.68, 0.84, 1.0))

# Dynamic point light right inside the combustion dome!
comb_ld = bpy.data.lights.new("CombustionLight", 'POINT')
comb_ld.energy = 0.0
comb_ld.shadow_soft_size = 0.08
comb_ld.color = (1.0, 0.55, 0.12)
comb_light = link_obj(bpy.data.objects.new("CombustionLight", comb_ld), col_rig)
comb_light.location = (0.0, -0.10, HEAD_Z - 0.12)

# ---------- Camera + Target + Sleek HUD Overlay ----------
target = empty("CamTarget", (0.0, 0.10, 1.02), None, col_rig)
cam_data = bpy.data.cameras.new("MainCamera")
cam_data.lens = 34
cam_data.dof.use_dof = False  # Keep engine, 3D orbiting labels & HUD razor-sharp!
cam = link_obj(bpy.data.objects.new("MainCamera", cam_data), col_rig)
scene.camera = cam
track = cam.constraints.new('TRACK_TO')
track.target = target
track.track_axis = 'TRACK_NEGATIVE_Z'
track.up_axis = 'UP_Y'

def hud_text(body, loc, size=0.032, mat=text_white, align='LEFT', name=None):
    cu = bpy.data.curves.new(name or body, 'FONT')
    cu.body = body
    cu.size = size
    cu.align_x = align
    cu.materials.append(mat)
    o = bpy.data.objects.new(name or ("HUD_" + body[:12]), cu)
    o.location = loc
    return link_obj(o, col_hud, cam)

hud_text("INTERNAL COMBUSTION  |  4-STROKE CYCLE", (-0.49, 0.258, -1.0), size=0.0155, mat=text_dim, align='LEFT', name="HUD_Header")
hud_text("DOHC Single-Cylinder Cutaway", (-0.49, 0.232, -1.0), size=0.024, mat=text_white, align='LEFT', name="HUD_Title")

PHASE_INFO = [
    (0.0, 2.0, "1. INTAKE", "Air-fuel mixture drawn in", (0.28, 0.72, 1.0)),
    (2.0, 4.0, "2. COMPRESSION", "Both valves closed — pressure rises", (0.62, 0.45, 1.0)),
    (4.0, 6.5, "3. POWER", "Spark ignites — hot gas drives piston", (1.0, 0.56, 0.14)),
    (6.5, 8.5, "4. EXHAUST", "Burnt gas expelled through outlet", (0.85, 0.52, 0.38)),
    (8.5, 10.1, "CYCLE REPEATS", "Crankshaft & cams locked 2 : 1", (0.94, 0.96, 0.98)),
]
phase_objs = []
for t0, t1, label, desc, rgb in PHASE_INFO:
    pm = pbr_metal("HUD_" + label, rgb, rough=0.2, metal=0.0, bump_str=0.0, rough_var=0.0, emission=rgb, em_str=1.05)
    o1 = hud_text(label, (0.49, 0.248, -1.0), size=0.026, mat=pm, align='RIGHT', name="HUD_P_" + label)
    o2 = hud_text(desc, (0.49, 0.222, -1.0), size=0.0135, mat=text_dim, align='RIGHT', name="HUD_D_" + label)
    phase_objs.append((t0, t1, o1, o2))

hud_text("Blender 5.3  •  EEVEE + AgX  •  Workshop Demo", (-0.49, -0.258, -1.0), size=0.012, mat=text_dim, align='LEFT', name="HUD_Footer")

# ---------- 3D Callout Labels Orbiting Smoothly Around the Engine ----------
# Each label billboards toward the camera so it ALWAYS stays crisp, flat, and upright
# while smoothly floating in 3D space with a glowing leader rod pinned to its exact part!
lbl_line_m = pbr_metal("CalloutLine", (0.95, 0.56, 0.18), rough=0.2, metal=0.0, bump_str=0.0, rough_var=0.0, emission=(1.0, 0.54, 0.14), em_str=1.45)
lbl_line_blue = pbr_metal("CalloutLineBlue", (0.25, 0.72, 1.0), rough=0.2, metal=0.0, bump_str=0.0, rough_var=0.0, emission=(0.22, 0.72, 1.0), em_str=1.45)
lbl_text_m = pbr_metal("CalloutText", (0.96, 0.97, 0.99), rough=0.2, metal=0.0, bump_str=0.0, rough_var=0.0, emission=(0.95, 0.97, 1.0), em_str=1.05)

# (label_text, align_side, base_label_pos, part_anchor_pos, follow_mode, line_mat)
CALLOUT_SPECS = [
    ("TIMING CHAIN",      'RIGHT', (-2.18, 0.28, 2.52),  (-0.56, 0.55, 2.38),  None,     lbl_line_m),
    ("FUEL INJECTOR",     'RIGHT', (-2.30, -0.18, 1.96), (-0.52, -0.10, 1.88), None,     lbl_line_blue),
    ("INLET VALVE",       'RIGHT', (-2.15, -0.22, 1.40), (-0.25, -0.04, 1.66), None,     lbl_line_blue),
    ("WATER JACKET",      'RIGHT', (-2.10, -0.15, 0.84), (-0.53, -0.02, 1.15), None,     lbl_line_blue),
    ("CONNECTING ROD",    'RIGHT', (-2.12, -0.24, 0.18), (0.00, -0.34, 0.50),  "rod",    lbl_line_m),
    ("SPARK PLUG & COIL", 'LEFT',  (2.15, -0.12, 2.58),  (0.06, -0.05, 2.32),  None,     lbl_line_m),
    ("CAMSHAFT",          'LEFT',  (2.20, -0.05, 2.02),  (0.32, -0.04, 2.32),  None,     lbl_line_m),
    ("EXHAUST VALVE",     'LEFT',  (2.22, -0.22, 1.44),  (0.25, -0.04, 1.66),  None,     lbl_line_m),
    ("PISTON & RINGS",    'LEFT',  (2.12, -0.18, 0.86),  (0.42, -0.04, 0.96),  "piston", lbl_line_m),
    ("CRANKSHAFT",        'LEFT',  (2.08, -0.16, 0.14),  (0.28, -0.22, 0.00),  None,     lbl_line_m),
]

callouts = []
for idx, (body, align_x, lpos, apos, follow, lm) in enumerate(CALLOUT_SPECS):
    # Billboarded 3D font curve
    cu = bpy.data.curves.new("LBL_" + body, 'FONT')
    cu.body = body
    cu.size = 0.155
    cu.align_x = align_x
    cu.align_y = 'CENTER'
    cu.materials.append(lbl_text_m)
    to = bpy.data.objects.new("LBL_" + body, cu)
    to.location = lpos
    link_obj(to, col_lbl)
    cr = to.constraints.new('COPY_ROTATION')
    cr.target = cam
    cr.mix_mode = 'REPLACE'
    cr.target_space = 'WORLD'
    cr.owner_space = 'WORLD'

    # Glowing leader rod (unit cylinder along +Z, scaled & oriented every frame!)
    lr = cyl("LDR_" + body, 0.008, 1.0, (0, 0, 0), lm, "Z", None, sides=10, collection=col_lbl)
    # Glowing anchor pin sphere right on the part!
    dot = make_sphere("DOT_" + body, 0.030, lm, apos, None, col_lbl, sub=2)
    callouts.append((idx, align_x, Vector(lpos), Vector(apos), follow, to, lr, dot))

# ---------- Crank Angle Timeline (0° -> 1080° over 10.0 seconds) ----------
def crank_angle_at(t):
    """Smooth piecewise timing with a slight slow-motion hero window around ignition (t ~ 4.0s)."""
    keys = [
        (0.0, 0.0),       # Start TDC Intake
        (2.0, 180.0),     # BDC Intake -> Compression
        (3.85, 340.0),    # Approaching TDC
        (4.25, 368.0),    # Slow-mo hero spark & initial flame kernel!
        (6.5, 540.0),     # BDC Power -> Exhaust
        (8.5, 720.0),     # TDC Exhaust end
        (10.0, 1080.0),   # Accelerated spin into next cycle!
    ]
    if t <= keys[0][0]:
        return keys[0][1]
    if t >= keys[-1][0]:
        return keys[-1][1]
    for (t0, a0), (t1, a1) in zip(keys, keys[1:]):
        if t0 <= t <= t1:
            u = (t - t0) / (t1 - t0)
            # Gentle easing on the slow-mo transition, smooth linear feel in strokes
            return a0 + (a1 - a0) * u
    return 0.0

# Gas color & emission profile over 720° cycle (kept translucent so honed bore reflections shine through!)
def gas_state(cycle):
    if cycle < 180:
        return (0.06, 0.48, 1.0), 0.72, 0.40
    elif cycle < 348:
        k = (cycle - 180.0) / 168.0
        return mix_rgb((0.06, 0.48, 1.0), (0.48, 0.16, 0.95), k), 0.72 + 0.70 * k, 0.40 + 0.24 * k
    elif cycle < 395:
        k = (cycle - 348.0) / 47.0
        return mix_rgb((1.0, 0.55, 0.12), (0.95, 0.24, 0.02), k), 1.95 - 0.50 * k, 0.62
    elif cycle < 530:
        k = (cycle - 395.0) / 135.0
        return mix_rgb((0.95, 0.24, 0.02), (0.28, 0.20, 0.18), k), 1.45 * (1.0 - 0.80 * k), 0.58 * (1.0 - 0.35 * k)
    else:
        return (0.28, 0.24, 0.22), 0.26, 0.38

# ---------- Animate Every Frame ----------
for f in range(1, LAST + 1):
    t = (f - 1) / FPS
    a = crank_angle_at(t)
    rad = math.radians(a)
    cyc = a % 720.0

    # Crankshaft + sprockets (cam sprockets turn at EXACT 1/2 speed!)
    crank.rotation_euler.y = rad
    crank.keyframe_insert("rotation_euler", index=1, frame=f)
    crank_sprocket.rotation_euler.y = rad
    crank_sprocket.keyframe_insert("rotation_euler", index=1, frame=f)
    for c_obj in (inlet_cam, outlet_cam, in_sprocket, out_sprocket):
        c_obj.rotation_euler.y = rad * 0.5
        c_obj.keyframe_insert("rotation_euler", index=1, frame=f)

    # Animated timing chain links moving along the closed loop
    chain_u_offset = (rad * CRANK_SP_R) / CHAIN_LEN
    for i, lk in enumerate(chain_links):
        x, z, tang = sample_closed_loop(CHAIN_PATH, i / NUM_LINKS + chain_u_offset)
        lk.location = (x, TIMING_Y, z)
        lk.rotation_euler.y = tang
        lk.keyframe_insert("location", frame=f)
        lk.keyframe_insert("rotation_euler", index=1, frame=f)

    # Slider-crank piston & I-beam connecting rod
    px = R * math.sin(rad)
    pz = R * math.cos(rad)
    top_z = pz + math.sqrt(L * L - px * px)
    piston.location = (0, 0, top_z)
    piston.keyframe_insert("location", frame=f)
    rod.location = (px, -0.34, pz)
    rod.rotation_euler.y = math.atan2(-px, top_z - pz)
    rod.keyframe_insert("location", frame=f)
    rod.keyframe_insert("rotation_euler", index=1, frame=f)

    # Valves & compressing helical springs
    for v_obj, sp_obj, opens in ((inlet_v, inlet_sp, INLET_OPENS), (outlet_v, outlet_sp, OUTLET_OPENS)):
        lf = valve_lift(cyc, opens, LIFT)
        v_obj.location.z = HEAD_Z - lf
        v_obj.keyframe_insert("location", index=2, frame=f)
        sp_obj.scale.z = (SPRING_H - lf) / SPRING_H
        sp_obj.keyframe_insert("scale", index=2, frame=f)

    # Chamber gas volume + turbulent shader animation
    room = max(0.08, HEAD_Z - (top_z + 0.19))
    gas_cyl.location = (0, 0.0, HEAD_Z)
    gas_cyl.scale = (1.0, 1.0, room)
    gas_cyl.keyframe_insert("scale", index=2, frame=f)
    g_rgb, g_em, g_alpha = gas_state(cyc)
    gas_col_node.outputs[0].default_value = (*g_rgb, 1.0)
    gas_col_node.outputs[0].keyframe_insert("default_value", frame=f)
    gas_em_node.outputs[0].default_value = g_em
    gas_em_node.outputs[0].keyframe_insert("default_value", frame=f)
    gas_alpha_node.outputs[0].default_value = g_alpha
    gas_alpha_node.outputs[0].keyframe_insert("default_value", frame=f)
    gas_map_node.inputs["Location"].default_value = (0.0, t * 0.45, -t * 1.15)
    gas_map_node.inputs["Location"].keyframe_insert("default_value", frame=f)

    # Fuel injector spray cone (pulses during early-mid intake stroke)
    in_lift = valve_lift(cyc, INLET_OPENS, LIFT)
    spray_on = 15.0 <= cyc <= 145.0
    spray_s = math.sin(math.pi * (cyc - 15.0) / 130.0) if spray_on else 0.0
    fuel_spray.scale = (0.4 + 0.75 * spray_s, 0.4 + 0.75 * spray_s, spray_s) if spray_on else (0, 0, 0)
    fuel_spray.keyframe_insert("scale", frame=f)

    # Branching electric spark arc + electric flash light!
    spark_on = (SPARK_AT - 2.0) <= cyc <= (SPARK_AT + 16.0)
    spark.scale = (1.05, 1.05, 1.05) if spark_on else (0, 0, 0)
    spark.rotation_euler.y = math.radians((f * 37) % 360)  # subtle crackling jump
    spark.keyframe_insert("scale", frame=f)
    spark.keyframe_insert("rotation_euler", index=1, frame=f)

    # Turbulent expanding combustion flame kernel
    flame_on = SPARK_AT <= cyc <= 460.0
    if flame_on:
        grow = smooth01((cyc - SPARK_AT) / 36.0)
        fade = 1.0 - smooth01((cyc - 415.0) / 45.0)
        rx = 0.04 + 0.37 * grow
        rz = min(0.04 + 0.32 * grow, room * 0.56)
        flame_kernel.location = (0.0, -0.02, HEAD_Z - min(room * 0.48, rz * 0.85 + 0.02))
        flame_kernel.scale = (rx, 0.24 * grow + 0.04, rz)
        flame_str_node.outputs[0].default_value = (6.0 - 2.8 * smooth01((cyc - SPARK_AT) / 70.0)) * fade
        flame_op_node.outputs[0].default_value = 0.92 * fade
        flame_map_node.inputs["Location"].default_value = (t * 0.9, t * 1.4, -t * 2.2)
        flame_map_node.inputs["Location"].keyframe_insert("default_value", frame=f)
    else:
        flame_kernel.scale = (0, 0, 0)
        flame_str_node.outputs[0].default_value = 0.0
        flame_op_node.outputs[0].default_value = 0.0
    flame_kernel.keyframe_insert("location", frame=f)
    flame_kernel.keyframe_insert("scale", frame=f)
    flame_str_node.outputs[0].keyframe_insert("default_value", frame=f)
    flame_op_node.outputs[0].keyframe_insert("default_value", frame=f)

    # Dynamic Combustion Point Light (crisp cyan spark -> rich warm orange glow!)
    if spark_on:
        comb_ld.color = (0.48, 0.85, 1.0)
        comb_ld.energy = 62.0
    elif flame_on:
        k = (cyc - SPARK_AT) / 112.0
        comb_ld.color = mix_rgb((1.0, 0.56, 0.14), (1.0, 0.22, 0.02), k)
        comb_ld.energy = 72.0 * (1.0 - 0.82 * k)
    else:
        comb_ld.energy = 0.0
        comb_ld.color = (1.0, 0.50, 0.10)
    comb_ld.keyframe_insert("color", frame=f)
    comb_ld.keyframe_insert("energy", frame=f)

    # Intake & Exhaust swirling particle streams
    out_lift = valve_lift(cyc, OUTLET_OPENS, LIFT)
    drift = a / 220.0
    for objs, path, on, base_s in ((FLOW_IN, FLOW_IN_PATH, in_lift > 0.015, 1.0),
                                   (FLOW_OUT, FLOW_OUT_PATH, out_lift > 0.015, 1.05)):
        for idx, p_obj in enumerate(objs):
            u = (drift + idx / len(objs)) % 1.0
            px_p, py_p, pz_p = sample_poly(path, u)
            # Subtle swirling jitter
            swirl = math.sin(t * 7.0 + idx * 1.3) * 0.024
            p_obj.location = (px_p, py_p + swirl, pz_p + swirl * 0.7)
            s_val = (0.55 + 0.65 * math.sin(math.pi * u)) * base_s if on else 0.0
            p_obj.scale = (s_val, s_val, s_val)
            p_obj.keyframe_insert("location", frame=f)
            p_obj.keyframe_insert("scale", frame=f)

    # HUD phase switching
    for t0, t1, o1, o2 in phase_objs:
        vis = (t0 <= t < t1)
        for o in (o1, o2):
            o.hide_viewport = o.hide_render = not vis
            o.keyframe_insert("hide_viewport", frame=f)
            o.keyframe_insert("hide_render", frame=f)

    # 3D Callout labels gently orbiting/floating around the engine + pinned leader rods!
    for idx, align_x, base_l, base_a, follow, to, lr, dot in callouts:
        if follow == "piston":
            anch = Vector((base_a.x, base_a.y, top_z))
            lbl_p = Vector((base_l.x, base_l.y + 0.18 * math.sin(t * 0.9 + idx), top_z + 0.06 * math.cos(t * 1.1 + idx)))
        elif follow == "rod":
            anch = Vector((px * 0.5, base_a.y, (pz + top_z) * 0.5))
            lbl_p = Vector((base_l.x, base_l.y + 0.20 * math.cos(t * 0.8 + idx), (pz + top_z) * 0.42 + 0.04 * math.sin(t * 1.2 + idx)))
        else:
            anch = base_a.copy()
            # Smooth elliptical 3D hover around the model
            phase = t * 0.75 + idx * 0.85
            lbl_p = Vector((
                base_l.x + 0.10 * math.cos(phase),
                base_l.y + 0.26 * math.sin(phase),
                base_l.z + 0.07 * math.sin(phase * 1.3),
            ))
        # Leader terminates neatly just before the text edge so it never crosses letters
        gap_x = 0.12 if align_x == 'RIGHT' else -0.12
        tip = Vector((lbl_p.x + gap_x, lbl_p.y, lbl_p.z))
        vec = tip - anch
        dist = max(0.05, vec.length)

        to.location = lbl_p
        to.keyframe_insert("location", frame=f)
        dot.location = anch
        dot.keyframe_insert("location", frame=f)
        lr.location = (anch + tip) * 0.5
        lr.rotation_euler = vec.to_track_quat('Z', 'Y').to_euler()
        lr.scale = (1.0, 1.0, dist)
        lr.keyframe_insert("location", frame=f)
        lr.keyframe_insert("rotation_euler", frame=f)
        lr.keyframe_insert("scale", index=2, frame=f)

# ---------- Smooth Cinematic 3/4 Garage Orbit (Wide Enough for Stand + Orbiting Labels!) ----------
cam_shots = [
    (1,   (4.10, -7.80, 2.15), (0.00, 0.25, 0.98)),    # Hero 3/4 garage opening
    (60,  (1.50, -7.55, 2.02), (-0.05, 0.20, 1.06)),   # Sweep across front-right toward center
    (120, (-1.85, -7.40, 1.95), (0.00, 0.20, 1.12)),   # Orbit to left 3/4 during power stroke!
    (180, (1.65, -7.60, 2.05), (0.05, 0.25, 1.05)),    # Sweep back right revealing exhaust & tool chest
    (240, (4.35, -8.10, 2.30), (0.00, 0.30, 0.98)),    # Pull back revealing full garage & test stand
]
for fr, cpos, tpos in cam_shots:
    cam.location = cpos
    cam.keyframe_insert("location", frame=fr)
    target.location = tpos
    target.keyframe_insert("location", frame=fr)

# Force BEZIER easing on camera + target curves
def set_bezier(obj):
    if not obj.animation_data or not obj.animation_data.action:
        return
    act = obj.animation_data.action
    if hasattr(act, "layers"):
        for lyr in act.layers:
            for st in lyr.strips:
                for bag in st.channelbags:
                    for fc in bag.fcurves:
                        for kp in fc.keyframe_points:
                            kp.interpolation = 'BEZIER'
                            kp.handle_left_type = 'AUTO_CLAMPED'
                            kp.handle_right_type = 'AUTO_CLAMPED'

set_bezier(cam)
set_bezier(target)

# ---------- Video output defaults ----------
img = scene.render.image_settings
if hasattr(img, "media_type"):
    img.media_type = 'VIDEO'
img.file_format = 'FFMPEG'
scene.render.ffmpeg.format = 'MPEG4'
scene.render.ffmpeg.codec = 'H264'
scene.render.ffmpeg.constant_rate_factor = 'HIGH'
scene.render.ffmpeg.ffmpeg_preset = 'GOOD'
scene.render.filepath = MP4_OUT

scene.frame_set(1)
# Ready-to-play viewport: camera view with EEVEE material/rendered look
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type == 'VIEW_3D':
            space = area.spaces.active
            space.shading.type = 'MATERIAL'
            space.overlay.show_overlays = False
            if space.region_3d:
                space.region_3d.view_perspective = 'CAMERA'
bpy.ops.wm.save_as_mainfile(filepath=BLEND_OUT)
print("SAVED BLEND:", BLEND_OUT)

# ---------- Optional preview PNG renders ----------
if DO_PREVIEW:
    if hasattr(img, "media_type"):
        img.media_type = 'IMAGE'
    img.file_format = 'PNG'
    prev_dir = os.path.join(OUT_DIR, "preview_realistic")
    os.makedirs(prev_dir, exist_ok=True)
    for label, fr in (("01_intake", 24), ("02_compression", 78), ("03_spark", 98), ("04_power", 114), ("05_exhaust", 180)):
        scene.frame_set(fr)
        scene.render.filepath = os.path.join(prev_dir, f"{label}.png")
        bpy.ops.render.render(write_still=True)
    # Restore video output setting
    if hasattr(img, "media_type"):
        img.media_type = 'VIDEO'
    img.file_format = 'FFMPEG'
    scene.render.filepath = MP4_OUT
    print("PREVIEWS DONE:", prev_dir)

# ---------- Optional full 10-second MP4 render ----------
if DO_RENDER:
    if hasattr(img, "media_type"):
        img.media_type = 'VIDEO'
    img.file_format = 'FFMPEG'
    scene.render.filepath = MP4_OUT
    bpy.ops.render.render(animation=True)
    print("RENDERED MP4:", MP4_OUT)
