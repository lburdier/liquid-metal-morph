"""Checks the add-on end to end in a background Blender, on a text, a curve and a mesh.
Usage: blender -b --factory-startup --python tests/test_addon.py -- [--out folder] [--render] [--samples 24] [--pct 50]
                                                                    [--only text,curve,mesh] [--frames 40,110,150,241]
For each target it builds the liquid, checks that the surface exists along the animation and that it ends on the
target, and with --render writes a few stills (Cycles) to the output folder."""
import math
import os
import sys
import time

import bpy
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import liquid_metal_morph as lmm                                             # noqa: E402

A = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
opt = lambda k, d: type(d)(A[A.index(k) + 1]) if k in A else d
OUT = opt("--out", os.path.join(ROOT, "tests", "out"))
RENDER = "--render" in A
ONLY = opt("--only", "text,curve,mesh").split(",")
FRAMES = [int(x) for x in opt("--frames", "40,110,150,241").split(",")]
os.makedirs(OUT, exist_ok=True)
lmm.register()


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    lmm.register() if not hasattr(bpy.types.Scene, "lmm") else None
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = 1080, 1350
    return sc


def text(sc):
    cu = bpy.data.curves.new("Word", 'FONT')
    cu.body, cu.align_x, cu.align_y = "LIQUID", 'CENTER', 'CENTER'
    ob = bpy.data.objects.new("Word", cu)
    ob.rotation_euler = (math.pi / 2, 0, 0)                                  # standing up, read from the front
    sc.collection.objects.link(ob)
    return ob


def curve(sc):
    cu = bpy.data.curves.new("Knot", 'CURVE')
    cu.dimensions = '3D'
    sp = cu.splines.new('NURBS')
    t = np.linspace(0, 2 * math.pi, 41)[:-1]                                 # a trefoil knot, flattened: a closed loop that crosses itself
    pts = np.c_[np.sin(t) + 2 * np.sin(2 * t), 0.35 * -np.sin(3 * t), np.cos(t) - 2 * np.cos(2 * t)] * 0.5
    sp.points.add(len(pts) - 1)
    for p, co in zip(sp.points, pts):
        p.co = (*co, 1.0)
    sp.use_cyclic_u, sp.order_u = True, 4
    cu.resolution_u = 8
    ob = bpy.data.objects.new("Knot", cu)
    ob.location = (3.0, 1.0, 2.0)                                            # away from the origin and scaled: the frame must follow
    ob.scale = (2.0, 2.0, 2.0)
    sc.collection.objects.link(ob)
    return ob


def monkey(sc):
    bpy.ops.mesh.primitive_monkey_add()
    ob = bpy.context.active_object
    ob.rotation_euler = (0, 0, math.radians(25))
    return ob


def surface_stats(liquid):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = liquid.evaluated_get(dg)
    me = ev.to_mesh()
    n = len(me.vertices)
    co = np.empty(n * 3)
    me.vertices.foreach_get("co", co)
    ev.to_mesh_clear()
    co = co.reshape(-1, 3)
    return n, (float(np.linalg.norm(co, axis=1).max()) if n else 0.0)


failures = []
for name, make, settings in (("text", text, dict(thickness=0.05)), ("curve", curve, dict(front_angle=math.radians(120))),
                             ("mesh", monkey, dict(thickness=0.06, droplets=80))):
    if name not in ONLY:
        continue
    sc = reset()
    target = make(sc)
    bpy.context.view_layer.update()
    s = sc.lmm
    s.target = target
    for k, v in settings.items():
        setattr(s, k, v)
    t0 = time.time()
    assert bpy.ops.lmm.create() == {'FINISHED'}
    liquid = bpy.context.active_object
    print(f"TEST {name}: created in {time.time() - t0:.1f} s, object scale {liquid.scale[0]:.3f}, location {tuple(round(x, 2) for x in liquid.location)}")
    for f in (1, 30, 70, 120, 170, 241):
        sc.frame_set(f)
        t0 = time.time()
        n, reach = surface_stats(liquid)
        print(f"  frame {f:3d}: {n:7d} vertices, reach {reach:.2f} (local), {time.time() - t0:.2f} s")
        if f >= 30 and n == 0:
            failures.append(f"{name}: no surface at frame {f}")
    if not 0.95 < reach < 1.35:                                              # at the end the surface is the target: radius 1.09 + thickness
        failures.append(f"{name}: final reach {reach:.2f}")
    assert bpy.ops.lmm.studio() == {'FINISHED'}
    if RENDER:
        sc.render.engine = 'CYCLES'
        prefs = bpy.context.preferences.addons['cycles'].preferences
        for kind in ('OPTIX', 'CUDA'):
            try:
                prefs.compute_device_type = kind
                prefs.get_devices()
                if any(d.type == kind for d in prefs.devices):
                    for d in prefs.devices:
                        d.use = d.type == kind
                    sc.cycles.device = 'GPU'
                    break
            except Exception:
                pass
        sc.cycles.samples = opt("--samples", 24)
        sc.render.resolution_percentage = opt("--pct", 50)
        for f in FRAMES:
            sc.frame_set(f)
            sc.render.filepath = os.path.join(OUT, f"{name}_{f:03d}.png")
            bpy.ops.render.render(write_still=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f"{name}.blend"))
print("FAILURES", failures if failures else "none")
sys.exit(1 if failures else 0)
