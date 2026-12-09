# SPDX-License-Identifier: GPL-3.0-or-later
"""Studio for the liquid metal: chrome only shows what it reflects, so the light is most of the look.

  - a world that is black for the camera and, for reflections only, a blurred interior HDRI (the one shipped with
    Blender, CC0, Poly Haven), a little cooled down;
  - a large gradient panel behind the camera: the white line in the middle of the tubes;
  - blue and violet panels on the sides and behind: the coloured edges;
  - a thin strip that sweeps across: the reflection that slides on the metal.
Lights are placed in the space of the liquid object and sized to it; none is visible to the camera."""
import math
import os

import bpy
import numpy as np
from mathutils import Matrix, Vector

from . import core

COLLECTION = "LMM Studio"
WORLD = "LMM Studio World"
VIOLET, BLUE, WHITE = (0.40, 0.34, 1.0), (0.55, 0.66, 1.0), (1.0, 1.0, 1.0)
# name: (position, (width, height), power in W for a shape of scale 1, colour)
LIGHTS = {
    "Rim Left": ((-4.4, 3.2, 1.0), (0.8, 6.0), 800, BLUE),
    "Rim Right": ((4.4, 3.2, 0.2), (0.8, 6.0), 1000, VIOLET),
    "Side Left": ((-5.2, -1.4, 0.6), (1.6, 7.0), 520, BLUE),
    "Side Right": ((5.2, -1.4, -0.4), (1.6, 7.0), 620, VIOLET),
    "Top": ((0.0, -1.6, 5.6), (7.0, 2.2), 520, WHITE),
    "Sweep": ((-6.0, -4.5, 0.3), (0.30, 8.0), 600, WHITE),
}
PANEL_HALF = 13.0
CAMERA_DISTANCE = 8.5          # 85 mm, the shape fills about 60 % of the width


def aim(obj, target=(0, 0, 0)):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat('-Z', 'Y').to_euler()


def reflection_world():
    """Black for camera rays; a clamped, blurred and cooled interior HDRI for everything else."""
    world = bpy.data.worlds.get(WORLD)
    if world:
        return world
    world = bpy.data.worlds.new(WORLD)
    world.use_nodes = True
    nodes, link = world.node_tree.nodes, world.node_tree.links.new
    nodes.clear()
    seen, black, mix, path, out = (nodes.new("ShaderNodeBackground"), nodes.new("ShaderNodeBackground"), nodes.new("ShaderNodeMixShader"),
                                   nodes.new("ShaderNodeLightPath"), nodes.new("ShaderNodeOutputWorld"))
    black.inputs["Color"].default_value = (0, 0, 0, 1)
    seen.inputs["Strength"].default_value = 0.6
    hdri = os.path.join(bpy.utils.system_resource('DATAFILES'), "studiolights", "world", "interior.exr")
    if os.path.isfile(hdri):
        src = bpy.data.images.load(hdri)
        w, h = src.size
        px = np.empty(w * h * 4, np.float32)
        src.pixels.foreach_get(px)
        px = np.minimum(px.reshape(h, w, 4), 5.0)                            # windows are clamped first: no sharp panes in the reflections
        sigma = 7.0 * w / 1024                                               # the room must not be recognisable
        k = np.exp(-0.5 * (np.arange(-int(3 * sigma), int(3 * sigma) + 1) / sigma) ** 2)
        k /= k.sum()
        r = len(k) // 2
        px = np.concatenate([px[:, -r:], px, px[:, :r]], axis=1)             # the image wraps around in width
        px = np.apply_along_axis(lambda v: np.convolve(v, k, mode="valid"), 1, px)
        px = np.concatenate([px[:1].repeat(r, 0), px, px[-1:].repeat(r, 0)], axis=0)
        px = np.apply_along_axis(lambda v: np.convolve(v, k, mode="valid"), 0, px)
        soft = bpy.data.images.new("LMM Interior Blurred", w, h, alpha=False, float_buffer=True)
        soft.pixels.foreach_set(px.astype(np.float32).reshape(-1))
        soft.pack()                                                          # the .blend stays self-contained
        bpy.data.images.remove(src)
        coord, mapping, env = nodes.new("ShaderNodeTexCoord"), nodes.new("ShaderNodeMapping"), nodes.new("ShaderNodeTexEnvironment")
        env.image = soft
        mapping.inputs["Rotation"].default_value = (0.0, 0.0, math.radians(200))
        link(coord.outputs["Generated"], mapping.inputs["Vector"])
        link(mapping.outputs["Vector"], env.inputs["Vector"])
        hsv = nodes.new("ShaderNodeHueSaturation")
        hsv.inputs["Saturation"].default_value = 0.25
        link(env.outputs["Color"], hsv.inputs["Color"])
        tint = nodes.new("ShaderNodeMix")
        tint.data_type, tint.blend_type = 'RGBA', 'MULTIPLY'
        tint.inputs["Factor"].default_value = 1.0
        link(hsv.outputs["Color"], tint.inputs["A"])
        tint.inputs["B"].default_value = (0.70, 0.74, 1.0, 1)                # blue-violet mood
        link(tint.outputs["Result"], seen.inputs["Color"])
    else:                                                                    # no bundled HDRI: a plain cool grey
        seen.inputs["Color"].default_value = (0.20, 0.22, 0.30, 1)
    link(path.outputs["Is Camera Ray"], mix.inputs["Fac"])
    link(seen.outputs[0], mix.inputs[1])
    link(black.outputs[0], mix.inputs[2])
    link(mix.outputs[0], out.inputs["Surface"])
    return world


def panel_material():
    mat = bpy.data.materials.get("LMM Panel")
    if mat:
        return mat
    mat = bpy.data.materials.new("LMM Panel")
    mat.use_nodes = True
    nodes, link = mat.node_tree.nodes, mat.node_tree.links.new
    nodes.clear()
    coord, length, ramp, emit, out = (nodes.new("ShaderNodeTexCoord"), nodes.new("ShaderNodeVectorMath"), nodes.new("ShaderNodeMapRange"),
                                      nodes.new("ShaderNodeEmission"), nodes.new("ShaderNodeOutputMaterial"))
    length.operation = 'LENGTH'
    ramp.interpolation_type = 'SMOOTHERSTEP'
    ramp.inputs["From Min"].default_value, ramp.inputs["From Max"].default_value = 0.0, PANEL_HALF      # centre -> edge
    ramp.inputs["To Min"].default_value, ramp.inputs["To Max"].default_value = 2.2, 0.0                # bright centre -> nothing
    link(coord.outputs["Object"], length.inputs[0])
    link(length.outputs["Value"], ramp.inputs["Value"])
    link(ramp.outputs["Result"], emit.inputs["Strength"])
    link(emit.outputs[0], out.inputs["Surface"])
    return mat


def setup(context, liquid, use_world=True, use_camera=True, use_standard=True):
    """Adds the studio around `liquid`. Running it again replaces the previous studio of that object."""
    scene = context.scene
    scale = float(liquid.get("lmm_scale", max(liquid.scale)))
    loc, rot, _ = liquid.matrix_world.decompose()
    frame = Matrix.Translation(loc) @ rot.to_matrix().to_4x4()               # the space of the shape, without its scale
    coll = bpy.data.collections.get(COLLECTION)
    if not coll:
        coll = bpy.data.collections.new(COLLECTION)
        scene.collection.children.link(coll)
    tag = liquid.name
    for o in [o for o in coll.objects if o.get("lmm_for") == tag]:
        bpy.data.objects.remove(o)
    root = bpy.data.objects.new(tag + " Studio", None)
    root.empty_display_size = 0.3 * scale
    root.matrix_world = frame
    root["lmm_for"] = tag
    coll.objects.link(root)

    def child(obj):
        obj.parent = root
        obj["lmm_for"] = tag
        obj.visible_camera = False                                           # never seen directly: the background stays black
        coll.objects.link(obj)
        return obj

    made = {}
    for name, (pos, size, power, colour) in LIGHTS.items():
        d = bpy.data.lights.new(f"{tag} {name}", 'AREA')
        d.shape = 'RECTANGLE'
        d.size, d.size_y = size[0] * scale, size[1] * scale
        d.energy, d.color = power * scale * scale, colour                    # same brightness in the reflections at any size
        o = child(bpy.data.objects.new(d.name, d))
        o.location = Vector(pos) * scale
        aim(o)
        made[name] = o
    mod = next((m for m in liquid.modifiers if m.type == 'NODES' and m.node_group and m.node_group.name.startswith(core.GROUP_NAME)), None)
    first, last = scene.frame_start, scene.frame_end
    for fc in core.fcurves_of(liquid):                                       # the sweep follows the animation of the liquid
        if mod and "Liquid Metal" in fc.data_path and len(fc.keyframe_points) >= 2:
            first, last = fc.keyframe_points[0].co[0], fc.keyframe_points[-1].co[0]
    at = lambda tick: first + (last - first) * tick / core.CLOCK
    core.key(made["Sweep"], "location", [(at(1), -6.5 * scale), (at(core.FRONT[1] - 30), -2.8 * scale), (at(core.CLOCK), 5.5 * scale)], index=0)

    me = bpy.data.meshes.new(tag + " Front Panel")
    h = PANEL_HALF
    me.from_pydata([(-h, 0, -h), (h, 0, -h), (h, 0, h), (-h, 0, h)], [], [(0, 1, 2, 3)])
    me.materials.append(panel_material())
    panel = child(bpy.data.objects.new(me.name, me))
    panel.location = Vector((0.0, -11.5, 0.4)) * scale
    panel.scale = (scale, scale, scale)
    panel.visible_diffuse = panel.visible_shadow = False
    panel.display_type = 'WIRE'

    if use_camera:
        cd = bpy.data.cameras.new(tag + " Camera")
        cd.lens, cd.sensor_width, cd.sensor_fit = 85, 36, 'HORIZONTAL'
        cd.clip_start, cd.clip_end = 0.05 * scale, 100 * scale
        cam = bpy.data.objects.new(cd.name, cd)
        cam.parent = root
        cam["lmm_for"] = tag
        coll.objects.link(cam)
        aspect = scene.render.resolution_x / max(1, scene.render.resolution_y)
        cam.location = Vector((0.0, -CAMERA_DISTANCE * max(1.0, 0.87 * aspect), 0.0)) * scale      # landscape: step back, the height decides
        aim(cam)
        scene.camera = cam
    if use_world:
        scene.world = reflection_world()
    if use_standard:
        scene.view_settings.view_transform = 'Standard'                      # AgX and Filmic grey out the white of the chrome
        scene.view_settings.look = 'None'
    return root
