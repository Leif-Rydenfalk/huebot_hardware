# cad.inspect render script, run by the cad-inspect binary: blender -b -P render.py -- <job.json>
import json, math, sys
import bpy
from mathutils import Vector, Matrix
job = json.load(open(sys.argv[sys.argv.index("--") + 1]))
PALETTE = [(0.80, 0.80, 0.82), (0.95, 0.80, 0.45), (0.45, 0.65, 0.90), (0.55, 0.80, 0.55), (0.85, 0.55, 0.80),
           (0.90, 0.60, 0.45), (0.60, 0.85, 0.85), (0.75, 0.75, 0.55)]

def scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sh = sc.display.shading
    sh.light, sh.color_type = "STUDIO", "MATERIAL"
    sh.show_cavity, sh.cavity_type = True, "BOTH"
    sh.show_object_outline = True
    sc.display.render_aa = "8"
    sc.render.resolution_x = sc.render.resolution_y = job["px"]
    sc.view_settings.view_transform = "Standard"
    return sc

def mat(name, rgb, alpha=1.0):
    m = bpy.data.materials.new(name); m.diffuse_color = (*rgb, alpha); return m

def load(sc):
    objs = []
    for i, part in enumerate(job["parts"]):
        bpy.ops.wm.stl_import(filepath=part["path"])
        o = bpy.context.selected_objects[0]
        rgb = part.get("rgb") or PALETTE[i % len(PALETTE)]
        o.data.materials.append(mat(f"m{i}", rgb, part.get("alpha", 1.0)))
        objs.append(o)
    return objs

def bounds(objs):
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi

def camera(sc, direction, c, size, ortho):
    cam = bpy.data.cameras.new("c"); o = bpy.data.objects.new("c", cam); sc.collection.objects.link(o)
    d = Vector(direction).normalized()
    if abs(d.z) > 0.99:  # straight down or up: +y is up on the picture
        o.rotation_euler = (0, 0, 0) if d.z > 0 else (math.pi, 0, 0)
    else:
        o.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    cam.clip_end = size * 40
    if ortho:
        cam.type = "ORTHO"; cam.ortho_scale = size * 1.25; o.location = c + d * size * 4
    else:
        cam.lens = 50; o.location = c + d * size * 2.4
    sc.camera = o

def cut(objs, axis, at, keep_positive):
    red = mat("cut", (0.90, 0.15, 0.15))
    big = 1e4
    for o in objs:
        bpy.ops.mesh.primitive_cube_add(size=1)
        k = bpy.context.active_object
        k.data.materials.append(red)
        i = "xyz".index(axis)
        k.scale = (big, big, big)
        loc = [0, 0, 0]; loc[i] = at + (-big / 2 if keep_positive else big / 2)
        k.location = loc
        m = o.modifiers.new("cut", "BOOLEAN"); m.operation = "DIFFERENCE"; m.object = k
        m.solver = "EXACT"; m.material_mode = "TRANSFER"
        if hasattr(m, "use_self"): m.use_self = False
        k.hide_render = True
        k.display_type = "WIRE"

out = job["out"]
if job.get("turntable"):                     # one load, the camera circles the design once: frames for the video
    sc = scene(); objs = load(sc)
    lo, hi = bounds(objs); c = (lo + hi) / 2; size = max(hi - lo)
    n = job["turntable"]
    for i in range(n):
        t = 2 * math.pi * i / n
        d = (math.cos(t - math.pi / 2), math.sin(t - math.pi / 2), 0.45)
        camera(sc, d, c, size, False)
        sc.camera.location = c + Vector(d).normalized() * size * 1.85   # fill the frame (the sheet's 2.4 leaves half empty)
        sc.render.filepath = f"{out}/turn/f{i:04d}.png"
        bpy.ops.render.render(write_still=True)
    print("wrote", n, "frames", flush=True)
out = job["out"]
for v in job["views"]:
    sc = scene(); objs = load(sc)
    f = job.get("focus")
    lo, hi = bounds([objs[f]] if f is not None and f < len(objs) else objs)
    c = (lo + hi) / 2; size = max(hi - lo)
    if v.get("cut"):
        axis, at = v["cut"]["axis"], v["cut"]["at"]
        cut(objs, axis, at, keep_positive=v["cut"].get("keep_positive", True))
    camera(sc, v["dir"], c, size, v.get("ortho", False))
    sc.render.filepath = f"{out}/{v['name']}.png"
    bpy.ops.render.render(write_still=True)
    print("wrote", sc.render.filepath, flush=True)
