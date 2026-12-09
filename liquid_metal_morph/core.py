# SPDX-License-Identifier: GPL-3.0-or-later
"""Liquid Metal Morph: turns any curve, text or mesh into chrome droplets that gather into a blob, then pour into the shape.

No simulation. Everything is one Geometry Nodes group fed by a cloud of points:
  type 0  the trace: points on the target shape, each with a radius (their final place)
  type 1  the droplets: they fly in from outside the frame along an arc and merge into the blob
  type 2  the core of the blob: it grows as droplets arrive, then empties into the trace
  type 3  the mist: tiny droplets in the wake of the big ones, and some that converge on their own
  type 4  the sparks: tiny droplets that leave the blob and reach the trace when the front passes
The group moves and sizes these points, then Points -> SDF grid -> mesh, smooths the surface while it is liquid and
displaces it along its normals (the waves). ONE empty drives the morph: far from it the matter stays in the blob, close
to it every point takes its place in the shape. When the empty sits at the centre the shape is exact and still.

The system lives in a normalised space (the shape always has a radius of SHAPE_RADIUS, facing -Y); the object that
carries it is placed, turned and scaled onto the target, so every constant below works at any size."""
import math

import bpy
import numpy as np
from mathutils import Matrix, Vector

GROUP_NAME, GROUP_VERSION = "LMM Liquid", 1
MATERIAL_NAME = "LMM Metal"
CLOCK = 240                    # internal clock, in ticks: the whole animation is written for 240 ticks
DROPS_IN = (16, 66)            # the droplets reach the centre between these two ticks
FRONT = (58, 204)              # the control empty starts moving, then reaches the centre: the shape is sharp
SHAPE_RADIUS = 1.09            # radius of the target in the normalised space
NEAR, FAR = 1.35, 2.75         # distance to the control: under NEAR in the shape, beyond FAR in the blob
WAVES_NEAR, WAVES_FAR = 1.26, 3.4
SQUEEZE = 0.24                 # inside the blob the trace is folded towards the centre at this scale
CONTROL_REACH = 4.31           # where the control starts, in the normalised space
MAX_TRACE_POINTS = 9000
FLOATS = ("radius", "arrival", "start", "type", "lag")
VECTORS = ("p0", "p1", "p2")   # the Bezier arc of a droplet: start, control point, end


# ------------------------------------------------------------------ small compatibility helpers
def set_input(mod, identifier, value):
    """Set a Geometry Nodes modifier input (Blender 5.3 exposes them in mod.properties.inputs, older ones as custom properties)."""
    inputs = getattr(getattr(mod, "properties", None), "inputs", None)
    if inputs is not None and hasattr(inputs, identifier):
        getattr(inputs, identifier).value = value
    else:
        mod[identifier] = value


def input_path(mod, identifier):
    inputs = getattr(getattr(mod, "properties", None), "inputs", None)
    if inputs is not None and hasattr(inputs, identifier):
        return f'modifiers["{mod.name}"].properties.inputs.{identifier}.value'
    return f'modifiers["{mod.name}"]["{identifier}"]'


def fcurves_of(obj):
    ad = obj.animation_data
    if not ad or not ad.action:
        return []
    try:
        from bpy_extras import anim_utils
        bag = anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot)
        return list(bag.fcurves) if bag else []
    except Exception:
        return list(getattr(ad.action, "fcurves", []))


def key(obj, path, values, interpolation='BEZIER', index=-1):
    custom = path.endswith('"]')                                             # a custom property: owner["name"], not owner.name
    if custom:
        base, prop = path[:-2].rsplit('["', 1)
    else:
        base, prop = path.rsplit(".", 1) if "." in path else ("", path)
    owner = obj.path_resolve(base) if base else obj
    for frame, value in values:
        if custom:
            owner[prop] = value
        elif index >= 0:
            getattr(owner, prop)[index] = value
        else:
            setattr(owner, prop, value)
        obj.keyframe_insert(data_path=path, frame=frame, index=index)
    for fc in fcurves_of(obj):
        if fc.data_path == path and (index < 0 or fc.array_index == index):
            for k in fc.keyframe_points:
                k.interpolation = interpolation


def input_id(group, name):
    return next(s.identifier for s in group.interface.items_tree if s.item_type == 'SOCKET' and s.in_out == 'INPUT' and s.name == name)


# ------------------------------------------------------------------ the target: geometry, frame, sampling
def target_geometry(obj, depsgraph):
    """World-space vertices, edges, triangles and per-edge face count of the target (curves lose their bevel first)."""
    if obj.type in {'CURVE', 'FONT'}:
        data = obj.data.copy()
        data.bevel_depth, data.extrude, data.bevel_object = 0.0, 0.0, None
        tmp = bpy.data.objects.new("LMM_tmp", data)
        me = bpy.data.meshes.new_from_object(tmp)
        bpy.data.objects.remove(tmp)
        bpy.data.curves.remove(data)
    elif obj.type in {'MESH', 'SURFACE', 'META'}:
        me = bpy.data.meshes.new_from_object(obj.evaluated_get(depsgraph), depsgraph=depsgraph)
    else:
        raise ValueError("The target must be a curve, a text or a mesh")
    try:
        n = len(me.vertices)
        if n < 2:
            raise ValueError("The target has no geometry")
        v = np.empty(n * 3, np.float64)
        me.vertices.foreach_get("co", v)
        mw = np.array(obj.matrix_world)
        v = v.reshape(-1, 3) @ mw[:3, :3].T + mw[:3, 3]
        e = np.empty(len(me.edges) * 2, np.int64)
        me.edges.foreach_get("vertices", e)
        e = e.reshape(-1, 2)
        le = np.empty(len(me.loops), np.int64)
        me.loops.foreach_get("edge_index", le)
        faces_per_edge = np.bincount(le, minlength=len(e)) if len(e) else np.zeros(0, np.int64)
        me.calc_loop_triangles()
        t = np.empty(len(me.loop_triangles) * 3, np.int64)
        me.loop_triangles.foreach_get("vertices", t)
        return v, e, t.reshape(-1, 3), faces_per_edge
    finally:
        bpy.data.meshes.remove(me)


def frame_of(verts, scene):
    """Centre, rotation (columns = right, depth, up) and scale that bring the target into the normalised space, and
    whether the target is flat. The front of the shape (-Y) is turned towards the scene camera when there is one."""
    centre = (verts.min(axis=0) + verts.max(axis=0)) / 2
    rel = verts - centre
    size = float(np.linalg.norm(rel, axis=1).max())
    if size < 1e-9:
        raise ValueError("The target is a single point")
    w, vec = np.linalg.eigh(np.cov(rel.T))
    flat = bool(w[0] < 0.0625 * w[2])
    normal = Vector(vec[:, 0]) if flat else None                            # flat enough: it has a front
    cam = scene.camera
    to_viewer = (cam.matrix_world.translation - Vector(centre)).normalized() if cam else None
    if normal is None:
        normal = to_viewer if to_viewer is not None else Vector((0, -1, 0))
    elif normal.dot(to_viewer if to_viewer is not None else Vector((-0.3, -1.0, 0.6))) < 0:
        normal = -normal
    up = cam.matrix_world.to_3x3() @ Vector((0, 1, 0)) if cam else Vector((0, 0, 1))
    up = up - normal * up.dot(normal)
    if up.length < 1e-4:
        up = Vector((0, 1, 0)) - normal * normal.y
    depth = -normal.normalized()
    right = depth.cross(up.normalized()).normalized()
    up = right.cross(depth).normalized()
    rot = Matrix((right, depth, up)).transposed()
    return Vector(centre), rot, size / SHAPE_RADIUS, flat


def sample_trace(verts, edges, tris, faces_per_edge, mode, radius, rng, flat=True):
    """Points of the trace in the normalised space, the volume they stand for, and the mode actually used."""
    boundary = edges[faces_per_edge <= 1] if len(edges) else edges
    if mode == 'AUTO':                                                       # open edges of a 3D mesh (eye sockets...) are not an outline
        mode = 'OUTLINE' if not len(tris) or (flat and len(boundary)) else 'SURFACE'
    if mode == 'OUTLINE' and not len(boundary):
        mode = 'SURFACE'
    if mode == 'SURFACE' and not len(tris):
        mode = 'OUTLINE'
    if mode == 'OUTLINE':
        a, b = verts[boundary[:, 0]], verts[boundary[:, 1]]
        length = np.linalg.norm(b - a, axis=1)
        total = float(length.sum())
        step = max(radius / 12, total / 7000)
        n = np.maximum(1, np.ceil(length / step)).astype(np.int64)
        if n.sum() > MAX_TRACE_POINTS:                                       # very dense target: one point per edge at most
            keep = rng.choice(len(n), MAX_TRACE_POINTS, replace=False, p=length / total if total else None)
            a, b, n = a[keep], b[keep], np.ones(MAX_TRACE_POINTS, np.int64)
        which = np.repeat(np.arange(len(n)), n)
        rank = np.arange(len(which)) - np.repeat(np.cumsum(n) - n, n)
        u = ((rank + 0.5) / n[which])[:, None]
        return a[which] * (1 - u) + b[which] * u, math.pi * radius ** 2 * total, mode
    p0, p1, p2 = verts[tris[:, 0]], verts[tris[:, 1]], verts[tris[:, 2]]
    area = np.linalg.norm(np.cross(p1 - p0, p2 - p0), axis=1) / 2
    total = float(area.sum())
    if total < 1e-9:
        raise ValueError("The target has no surface")
    cell = max(0.42 * radius, math.sqrt(total / (MAX_TRACE_POINTS * 1.5)))     # one point per cell: an even skin, no lumps
    count = int(max(600, 5 * total / cell ** 2))
    f = rng.choice(len(tris), count, p=area / total)
    r1, r2 = np.sqrt(rng.uniform(0, 1, count))[:, None], rng.uniform(0, 1, count)[:, None]
    pts = p0[f] * (1 - r1) + p1[f] * r1 * (1 - r2) + p2[f] * r1 * r2
    _, first = np.unique(np.floor(pts / cell).astype(np.int64), axis=0, return_index=True)
    return pts[np.sort(first)], 2 * radius * total, mode


# ------------------------------------------------------------------ the point cloud
def control_start(angle):
    return np.array([math.cos(angle), 0.0, math.sin(angle)]) * CONTROL_REACH


def build_points(trace, radius, blob, s, aspect):
    """All the points and their attributes. `s` holds the settings (counts, seed, front angle)."""
    verts, att = [], {k: [] for k in FLOATS + VECTORS}

    def add(points, **kw):
        n = len(points)
        verts.append(np.asarray(points, float).reshape(-1, 3))
        for k in FLOATS:
            att[k].append(np.broadcast_to(np.asarray(kw.get(k, 0.0), float), (n,)))
        for k in VECTORS:
            att[k].append(np.broadcast_to(np.asarray(kw.get(k, (0.0, 0.0, 0.0)), float), (n, 3)))

    add(trace, type=0, radius=radius)
    add([(0, 0, 0)], type=2, radius=blob)
    rng = np.random.default_rng(s.seed)
    half_w, half_h = 2.7 * max(1.0, aspect), min(4.8, 2.7 * max(1.0, 1 / aspect))
    size = blob / 0.40                                                       # droplets keep their proportion to the blob

    def arc(g):
        """Start outside the frame, and control point of the arc (they all turn the same way)."""
        ang = g.uniform(0, 2 * math.pi)
        d = np.array([math.cos(ang), math.sin(ang)])
        t = min(half_w / max(abs(d[0]), 1e-6), half_h / max(abs(d[1]), 1e-6)) * g.uniform(1.0, 1.3)
        p0 = np.array([d[0] * t, g.uniform(-2.8, 2.4), d[1] * t])
        c, sn = math.cos(-0.7), math.sin(-0.7)
        p1 = g.uniform(0.38, 0.52) * np.array([p0[0] * c - p0[2] * sn, p0[1] * 0.3, p0[0] * sn + p0[2] * c])
        return p0, p1

    drops = []
    for _ in range(s.droplets):
        arrival = rng.uniform(DROPS_IN[0] + 2, DROPS_IN[1])
        start = arrival - rng.uniform(52, 82)
        p0, p1 = arc(rng)
        r = (0.022 + 0.07 * rng.uniform(0, 1) ** 2.2) * size                 # many small ones, a few big ones
        drops.append((arrival, start, p0, p1))
        for lag, k in ((0.0, 1.0), (0.14, 0.94), (0.28, 0.80), (0.40, 0.60)):   # three trailing points stretch it
            add([(0, 0, 0)], type=1, radius=r * k, arrival=arrival, start=start, lag=lag, p0=p0, p1=p1)

    rg = np.random.default_rng(s.seed + 12)                                  # its own draw: the droplets above do not change
    tiny = lambda: (0.0045 + 0.013 * rg.uniform(0, 1) ** 2) * size
    for arrival, start, p0, p1 in drops:                                     # two tiny droplets in the wake of each droplet
        for _ in range(2):
            dt = rg.uniform(1.5, 7.0)
            add([(0, 0, 0)], type=3, radius=tiny(), arrival=arrival + dt, start=start + 0.6 * dt,
                p0=p0 + rg.normal(0, 0.10, 3), p1=p1 + rg.normal(0, 0.07, 3))
    for _ in range(s.mist):                                                  # the mist converges on its own
        arrival = rg.uniform(DROPS_IN[0], 104)
        p0, p1 = arc(rg)
        add([(0, 0, 0)], type=3, radius=tiny(), arrival=arrival, start=arrival - rg.uniform(40, 80), p0=p0, p1=p1)

    origin = control_start(s.front_angle)
    ticks = np.arange(FRONT[0], FRONT[1] + 1)
    u = (ticks - FRONT[0]) / (FRONT[1] - FRONT[0])
    path = origin[None, :] * (1 - (3 * u * u - 2 * u ** 3))[:, None]         # the control eases from its start to the centre
    for _ in range(s.sparks if len(trace) else 0):                           # sparks: from the blob to their place, with the front
        p = trace[rg.integers(len(trace))]
        near = np.nonzero(np.linalg.norm(path - p, axis=1) < 1.6)[0]
        arrival = (ticks[near[0]] if len(near) else FRONT[1]) + rg.uniform(-5, 6)
        c, sn = math.cos(0.6), math.sin(0.6)
        p1 = 0.62 * np.array([p[0] * c - p[2] * sn, 0.0, p[0] * sn + p[2] * c]) + np.array([0.0, rg.uniform(-0.7, -0.15), 0.0])
        add([(0, 0, 0)], type=4, radius=tiny(), arrival=arrival, start=arrival - rg.uniform(16, 30),
            p0=rg.normal(0, 0.03, 3), p1=p1, p2=p)
    return np.concatenate(verts), {k: np.concatenate(v) for k, v in att.items()}


# ------------------------------------------------------------------ material: liquid mirror, then polished metal
def metal_material():
    mat = bpy.data.materials.get(MATERIAL_NAME)
    if mat:
        return mat
    mat = bpy.data.materials.new(MATERIAL_NAME)
    mat.use_nodes = True
    nodes, link = mat.node_tree.nodes, mat.node_tree.links.new
    bsdf = next(n for n in nodes if n.type == 'BSDF_PRINCIPLED')
    bsdf.inputs["Metallic"].default_value = 1.0
    liquid, set_low, set_high, scratches = 0.03, 0.06, 0.15, 0.035

    def math_(op, a, b=None, clamp=False):
        n = nodes.new("ShaderNodeMath")
        n.operation, n.use_clamp = op, clamp
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                link(v, n.inputs[i])
        return n.outputs[0]

    coord = nodes.new("ShaderNodeTexCoord").outputs["Object"]                # the set shape does not move: neither does the texture

    def noise(scale, detail, roughness=0.5, vector=None):
        n = nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value, n.inputs["Roughness"].default_value = scale, detail, roughness
        link(vector if vector is not None else coord, n.inputs["Vector"])
        return n.outputs["Fac" if "Fac" in n.outputs else "Factor"]

    def stretched(angle):
        """Coordinates turned in the plane of the shape then stretched a lot: noise becomes a sheaf of fine scratches."""
        a, b = nodes.new("ShaderNodeMapping"), nodes.new("ShaderNodeMapping")
        a.inputs["Rotation"].default_value = (0.0, math.radians(angle), 0.0)
        b.inputs["Scale"].default_value = (2.5, 2.5, 420.0)
        link(coord, a.inputs["Vector"])
        link(a.outputs["Vector"], b.inputs["Vector"])
        return b.outputs["Vector"]

    att = nodes.new("ShaderNodeAttribute")                                   # written by the node group: 0 liquid, 1 set
    att.attribute_name = "set"
    is_set = att.outputs["Fac"]
    mr = nodes.new("ShaderNodeMapRange")                                     # wide patches of uneven polish
    mr.interpolation_type = 'SMOOTHSTEP'
    mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value = 0.36, 0.70
    link(noise(2.4, 6.0, 0.62), mr.inputs["Value"])
    patches = mr.outputs["Result"]
    grain = math_('SUBTRACT', noise(170.0, 2.0), 0.5)
    rough_set = math_('ADD', math_('ADD', set_low, math_('MULTIPLY', patches, set_high - set_low)), math_('MULTIPLY', grain, 0.035))
    link(math_('ADD', liquid, math_('MULTIPLY', is_set, math_('SUBTRACT', rough_set, liquid)), clamp=True), bsdf.inputs["Roughness"])
    tint = nodes.new("ShaderNodeMix")                                        # matte metal is barely darker
    tint.data_type = 'RGBA'
    tint.inputs["A"].default_value = (0.955, 0.958, 0.972, 1)
    tint.inputs["B"].default_value = (0.86, 0.87, 0.905, 1)
    link(math_('MULTIPLY', math_('MULTIPLY', patches, is_set), 0.6), tint.inputs["Factor"])
    link(tint.outputs["Result"], bsdf.inputs["Base Color"])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value = 0.002
    link(math_('ADD', noise(1.0, 3.0, 0.5, stretched(24)), noise(1.0, 3.0, 0.5, stretched(-52))), bump.inputs["Height"])
    link(math_('MULTIPLY', is_set, scratches), bump.inputs["Strength"])
    link(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


# ------------------------------------------------------------------ the Geometry Nodes group
def factor(node):
    """The grey output of a noise texture: named Fac up to Blender 4.x, Factor since 5.0."""
    return node.outputs["Factor" if "Factor" in node.outputs else "Fac"]


def liquid_group():
    g = bpy.data.node_groups.get(GROUP_NAME)
    if g and g.get("lmm_version") == GROUP_VERSION:
        return g
    g = bpy.data.node_groups.new(GROUP_NAME, "GeometryNodeTree")
    g["lmm_version"] = GROUP_VERSION
    itf = g.interface
    itf.new_socket("Geometry", in_out='INPUT', socket_type='NodeSocketGeometry')
    itf.new_socket("Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')

    def socket(name, kind, value=None, low=None, high=None, subtype=None, tip=""):
        s = itf.new_socket(name, in_out='INPUT', socket_type=kind)
        if value is not None:
            s.default_value = value
        if low is not None:
            s.min_value, s.max_value = low, high
        if subtype:
            s.subtype = subtype
        s.description = tip
        return s.identifier

    ID = {
        "progress": socket("Progress", 'NodeSocketFloat', 1.0, 0.0, 1.0, 'FACTOR', "0: nothing yet, 1: the shape is set. Keyed by the add-on"),
        "clock": socket("Clock", 'NodeSocketFloat', float(CLOCK), 1.0, 10000.0, tip="Length of the internal timeline, in ticks"),
        "control": socket("Control", 'NodeSocketObject', tip="The empty that drives the morph: the shape forms around it"),
        "near": socket("Shape Near", 'NodeSocketFloat', NEAR, 0.0, 100.0, 'DISTANCE', "Closer to the control than this, the matter is in the shape"),
        "far": socket("Shape Far", 'NodeSocketFloat', FAR, 0.0, 100.0, 'DISTANCE', "Farther from the control than this, the matter is in the blob"),
        "waves_near": socket("Waves Near", 'NodeSocketFloat', WAVES_NEAR, 0.0, 100.0, 'DISTANCE', "Closer than this, no waves and no smoothing"),
        "waves_far": socket("Waves Far", 'NodeSocketFloat', WAVES_FAR, 0.0, 100.0, 'DISTANCE', "Farther than this, full waves"),
        "waves": socket("Wave Height", 'NodeSocketFloat', 0.015, 0.0, 1.0, 'DISTANCE'),
        "frequency": socket("Wave Frequency", 'NodeSocketFloat', 4.6, 0.0, 100.0),
        "voxel": socket("Voxel Size", 'NodeSocketFloat', 0.007, 0.002, 0.05, 'DISTANCE', "Resolution of the surface. Larger is faster"),
        "smoothing": socket("Smoothing", 'NodeSocketInt', 14, 0, 200, tip="Rounds the joints while the metal is liquid"),
        "blob": socket("Blob Radius", 'NodeSocketFloat', 0.40, 0.01, 10.0, 'DISTANCE', "Radius of the full blob"),
        "material": socket("Material", 'NodeSocketMaterial'),
    }
    N, LK = g.nodes, g.links.new
    gin, gout = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
    IN = lambda k: next(s for s in gin.outputs if s.identifier == ID[k])

    def M(op, a, b=None, c=None, clamp=False):
        n = N.new("ShaderNodeMath")
        n.operation, n.use_clamp = op, clamp
        for i, v in enumerate((a, b, c)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                LK(v, n.inputs[i])
        return n.outputs[0]

    def attr(name, kind='FLOAT'):
        n = N.new("GeometryNodeInputNamedAttribute")
        n.data_type = kind
        n.inputs["Name"].default_value = name
        n.label = name
        return n.outputs["Attribute"]

    def ramp(v, a, b, y0=0.0, y1=1.0, mode='SMOOTHSTEP'):
        n = N.new("ShaderNodeMapRange")
        n.interpolation_type, n.clamp = mode, True
        LK(v, n.inputs["Value"])
        for k, x in (("From Min", a), ("From Max", b), ("To Min", y0), ("To Max", y1)):
            if isinstance(x, (int, float)):
                n.inputs[k].default_value = x
            else:
                LK(x, n.inputs[k])
        return n.outputs["Result"]

    def noise(vector, scale, w=None, detail=1.0):
        n = N.new("ShaderNodeTexNoise")
        n.noise_dimensions = '4D'
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        if vector is not None:
            LK(vector, n.inputs["Vector"])
        if w is not None:
            LK(w, n.inputs["W"])
        return n

    def V(op, a, b=None, scale=None):
        n = N.new("ShaderNodeVectorMath")
        n.operation = op
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, tuple):
                n.inputs[i].default_value = v
            else:
                LK(v, n.inputs[i])
        if scale is not None:
            if isinstance(scale, (int, float)):
                n.inputs["Scale"].default_value = scale
            else:
                LK(scale, n.inputs["Scale"])
        return n.outputs["Value"] if op in ('LENGTH', 'DISTANCE', 'DOT_PRODUCT') else n.outputs[0]

    tick = M('MULTIPLY', IN("progress"), IN("clock"))                        # where we are on the internal timeline
    time = M('SUBTRACT', tick, attr("lag"))                                  # the same, seen by each point (trails are late)
    kind = attr("type")
    is_trace, is_drop, is_core = M('LESS_THAN', kind, 0.5), M('COMPARE', kind, 1.0, 0.25), M('COMPARE', kind, 2.0, 0.25)
    is_tiny = M('GREATER_THAN', kind, 2.5)                                   # types 3 and 4
    oi = N.new("GeometryNodeObjectInfo")                                     # the control: location, rotation, scale
    oi.transform_space = 'RELATIVE'
    LK(IN("control"), oi.inputs["Object"])
    pos0 = N.new("GeometryNodeInputPosition").outputs[0]

    # --- the trace: in the shape near the control, in the blob far from it
    weight = ramp(V('DISTANCE', pos0, oi.outputs["Location"]), IN("near"), IN("far"))      # 0: in place; 1: in the blob
    stat = N.new("GeometryNodeAttributeStatistic")                           # share of the trace still in the blob: it sizes the core
    stat.data_type, stat.domain = 'FLOAT', 'POINT'
    LK(gin.outputs["Geometry"], stat.inputs["Geometry"])
    LK(is_trace, stat.inputs["Selection"])
    LK(weight, stat.inputs["Attribute"])
    filled = ramp(tick, float(DROPS_IN[0]), float(DROPS_IN[1]), mode='LINEAR')            # the blob grows with the arrivals
    size = M('POWER', M('MULTIPLY', stat.outputs["Mean"], filled), 1 / 3)                  # scale of the core, 0..1 (volume)
    r_core = M('MULTIPLY', size, IN("blob"))
    on_the_way = M('MULTIPLY', M('MULTIPLY', weight, M('SUBTRACT', 1.0, weight)), 4.0)    # 1 half-way, 0 at both ends
    wander = noise(pos0, 1.6, M('MULTIPLY', tick, 0.035))                                  # liquid on its way meanders
    drift = V('SCALE', V('SUBTRACT', wander.outputs["Color"], (0.5, 0.5, 0.5)), scale=M('MULTIPLY', on_the_way, 0.22))
    folded = V('SCALE', pos0, scale=M('MULTIPLY', size, SQUEEZE))                          # its place inside the blob
    mix = N.new("ShaderNodeMix")
    mix.data_type = 'VECTOR'
    LK(weight, mix.inputs["Factor"])
    LK(pos0, mix.inputs["A"])
    LK(folded, mix.inputs["B"])
    p_trace = V('ADD', mix.outputs["Result"], drift)
    r_inside = M('MINIMUM', M('MULTIPLY', attr("radius"), 0.5), M('MULTIPLY', r_core, 0.45))          # hidden in the core
    r_trace = M('MULTIPLY', M('ADD', attr("radius"), M('MULTIPLY', weight, M('SUBTRACT', r_inside, attr("radius")))),
                M('ADD', 1.0, M('MULTIPLY', on_the_way, 0.22)))                                       # a bit thicker on its way

    # --- the droplets: a Bezier arc to the centre, then they melt into the core
    age = M('SUBTRACT', time, attr("arrival"))
    tau = M('DIVIDE', M('SUBTRACT', time, attr("start")), M('MAXIMUM', M('SUBTRACT', attr("arrival"), attr("start")), 1.0), clamp=True)
    e = M('POWER', tau, 2.1)                                                 # slow drift, then the droplet rushes in
    one_e = M('SUBTRACT', 1.0, e)
    p_drop = V('ADD', V('ADD', V('SCALE', attr("p0", 'FLOAT_VECTOR'), scale=M('MULTIPLY', one_e, one_e)),
                           V('SCALE', attr("p1", 'FLOAT_VECTOR'), scale=M('MULTIPLY', M('MULTIPLY', e, one_e), 2.0))),
               V('SCALE', attr("p2", 'FLOAT_VECTOR'), scale=M('MULTIPLY', e, e)))                      # p2 is zero, except for sparks
    wobble = noise(None, 2.0, M('MULTIPLY', time, 0.09))
    r_drop = M('MULTIPLY', M('MULTIPLY', attr("radius"), M('ADD', 0.93, M('MULTIPLY', 0.14, factor(wobble)))),
               ramp(age, 0.0, 6.0, 1.0, 0.0))
    drop_visible = M('MULTIPLY', M('GREATER_THAN', tau, 0.0), M('LESS_THAN', age, 6.0))
    r_tiny = M('MULTIPLY', M('MULTIPLY', attr("radius"), ramp(tau, 0.0, 0.12)), ramp(age, 0.0, 2.5, 1.0, 0.0))   # born growing, gone on arrival
    tiny_visible = M('MULTIPLY', is_tiny, M('MULTIPLY', M('GREATER_THAN', tau, 0.0), M('LESS_THAN', age, 2.5)))

    # --- put the types together, then points -> SDF grid -> mesh
    place = N.new("GeometryNodeSetPosition")
    LK(gin.outputs["Geometry"], place.inputs["Geometry"])
    LK(V('ADD', V('SCALE', p_trace, scale=is_trace), V('SCALE', p_drop, scale=M('ADD', is_drop, is_tiny))), place.inputs["Position"])
    radius = M('ADD', M('ADD', M('MULTIPLY', is_trace, r_trace), M('MULTIPLY', is_drop, r_drop)), M('MULTIPLY', is_core, r_core))
    visible = M('ADD', M('ADD', is_trace, is_core), M('MULTIPLY', is_drop, drop_visible))
    keep = M('MINIMUM', visible, M('GREATER_THAN', radius, M('MULTIPLY', IN("voxel"), 1.6)))
    m2p = N.new("GeometryNodeMeshToPoints")
    LK(place.outputs[0], m2p.inputs["Mesh"])
    LK(keep, m2p.inputs["Selection"])
    LK(radius, m2p.inputs["Radius"])
    sdf = N.new("GeometryNodePointsToSDFGrid")
    LK(m2p.outputs[0], sdf.inputs["Points"])
    LK(radius, sdf.inputs["Radius"])
    LK(IN("voxel"), sdf.inputs["Voxel Size"])
    g2m = N.new("GeometryNodeGridToMesh")                                    # no grid filter: they leave rings in the reflections
    LK(sdf.outputs[0], g2m.inputs["Grid"])
    # liquid rounds its joints: the surface is smoothed far from the control, not at all once it is at the centre
    pos_m = N.new("GeometryNodeInputPosition").outputs[0]
    fluid = ramp(V('DISTANCE', pos_m, oi.outputs["Location"]), IN("waves_near"), M('ADD', IN("waves_near"), 0.9))
    blur = N.new("GeometryNodeBlurAttribute")
    blur.data_type = 'FLOAT_VECTOR'
    LK(pos_m, blur.inputs["Value"])
    LK(IN("smoothing"), blur.inputs["Iterations"])
    LK(fluid, blur.inputs["Weight"])
    soft = N.new("GeometryNodeSetPosition")
    LK(g2m.outputs[0], soft.inputs["Geometry"])
    LK(blur.outputs["Value"], soft.inputs["Position"])

    # --- the waves: bands in the space of the control, dosed by the distance to it
    pos1 = N.new("GeometryNodeInputPosition").outputs[0]
    rel = V('SUBTRACT', pos1, oi.outputs["Location"])
    inv = N.new("FunctionNodeInvertRotation")
    LK(oi.outputs["Rotation"], inv.inputs[0])
    rv = N.new("FunctionNodeRotateVector")
    LK(rel, rv.inputs["Vector"])
    LK(inv.outputs[0], rv.inputs["Rotation"])
    local = V('DIVIDE', rv.outputs[0], oi.outputs["Scale"])                  # the surface, seen from the control
    sx = N.new("ShaderNodeSeparateXYZ")
    LK(local, sx.inputs[0])
    turbulence = noise(local, 0.6, M('MULTIPLY', tick, 0.012), detail=2.0)
    phase = M('ADD', M('ADD', M('MULTIPLY', sx.outputs["X"], M('MULTIPLY', IN("frequency"), 2 * math.pi)),
                       M('MULTIPLY', factor(turbulence), 2.6)),
              M('MULTIPLY', tick, 0.085))                                    # they travel even when nothing else moves
    height = M('MULTIPLY', M('MULTIPLY', M('SINE', phase), IN("waves")), ramp(V('LENGTH', rel), IN("waves_near"), IN("waves_far")))
    waves = N.new("GeometryNodeSetPosition")
    LK(soft.outputs[0], waves.inputs["Geometry"])
    LK(V('SCALE', N.new("GeometryNodeInputNormal").outputs[0], scale=height), waves.inputs["Offset"])
    store = N.new("GeometryNodeStoreNamedAttribute")                         # `set` for the material: 1 everywhere once the control is at the centre
    store.data_type, store.domain = 'FLOAT', 'POINT'
    store.inputs["Name"].default_value = "set"
    LK(waves.outputs[0], store.inputs["Geometry"])
    LK(ramp(V('DISTANCE', N.new("GeometryNodeInputPosition").outputs[0], oi.outputs["Location"]),
            M('SUBTRACT', IN("waves_near"), 0.1), M('ADD', IN("waves_near"), 0.8), 1.0, 0.0), store.inputs["Value"])
    smooth = N.new("GeometryNodeSetShadeSmooth")
    LK(store.outputs[0], smooth.inputs[0])
    mat = N.new("GeometryNodeSetMaterial")
    LK(smooth.outputs[0], mat.inputs["Geometry"])
    LK(IN("material"), mat.inputs["Material"])
    # --- the tiny droplets are too fine for the grid: small spheres instanced on their points
    tiny_points = N.new("GeometryNodeMeshToPoints")
    LK(place.outputs[0], tiny_points.inputs["Mesh"])
    LK(tiny_visible, tiny_points.inputs["Selection"])
    ico = N.new("GeometryNodeMeshIcoSphere")
    ico.inputs["Radius"].default_value, ico.inputs["Subdivisions"].default_value = 1.0, 3
    ico_smooth = N.new("GeometryNodeSetShadeSmooth")
    LK(ico.outputs["Mesh"], ico_smooth.inputs[0])
    ico_mat = N.new("GeometryNodeSetMaterial")
    LK(ico_smooth.outputs[0], ico_mat.inputs["Geometry"])
    LK(IN("material"), ico_mat.inputs["Material"])
    inst = N.new("GeometryNodeInstanceOnPoints")
    LK(tiny_points.outputs[0], inst.inputs["Points"])
    LK(ico_mat.outputs[0], inst.inputs["Instance"])
    LK(r_tiny, inst.inputs["Scale"])
    join = N.new("GeometryNodeJoinGeometry")
    LK(mat.outputs[0], join.inputs[0])
    LK(inst.outputs[0], join.inputs[0])
    LK(join.outputs[0], gout.inputs["Geometry"])
    for i, n in enumerate(N):                                                # rough layout, so the tree can be read on screen
        n.location = (220 * (i % 18), -260 * (i // 18))
    return g


# ------------------------------------------------------------------ putting it all in the scene
def create(context, target, s):
    """Builds the liquid object and its control empty from `target`. Returns (liquid, control, report)."""
    scene = context.scene
    verts, edges, tris, faces_per_edge = target_geometry(target, context.evaluated_depsgraph_get())
    centre, rot, scale, flat = frame_of(verts, scene)
    local = ((verts - np.array(centre)) @ np.array(rot)) / scale             # the target in the normalised space
    radius = s.thickness * SHAPE_RADIUS
    trace, volume, mode = sample_trace(local, edges, tris, faces_per_edge, s.trace, radius, np.random.default_rng(s.seed + 5), flat)
    blob = float(np.clip((3 * volume / (4 * math.pi)) ** (1 / 3), 0.22, 0.62))
    aspect = scene.render.resolution_x / max(1, scene.render.resolution_y)
    points, att = build_points(trace, radius, blob, s, aspect)

    me = bpy.data.meshes.new(target.name + " Liquid")
    me.from_pydata(points.tolist(), [], [])
    for k in FLOATS:
        me.attributes.new(k, 'FLOAT', 'POINT').data.foreach_set("value", att[k].astype(np.float32))
    for k in VECTORS:
        me.attributes.new(k, 'FLOAT_VECTOR', 'POINT').data.foreach_set("vector", att[k].astype(np.float32).reshape(-1))
    liquid = bpy.data.objects.new(target.name + " Liquid", me)
    liquid.matrix_world = Matrix.Translation(centre) @ rot.to_4x4() @ Matrix.Scale(scale, 4)
    liquid["lmm_scale"] = scale
    coll = target.users_collection[0] if target.users_collection else scene.collection
    coll.objects.link(liquid)
    control = bpy.data.objects.new(target.name + " Control", None)           # the empty that drives everything
    control.empty_display_type, control.empty_display_size = 'PLAIN_AXES', 0.5
    control.parent = liquid
    control.rotation_euler = (0.0, math.radians(38), math.radians(-18))      # turns the bands of the waves
    coll.objects.link(control)

    group = liquid_group()
    mod = liquid.modifiers.new("Liquid Metal", 'NODES')
    mod.node_group = group
    set_input(mod, input_id(group, "Control"), control)
    set_input(mod, input_id(group, "Material"), metal_material())
    set_input(mod, input_id(group, "Blob Radius"), blob)
    set_input(mod, input_id(group, "Voxel Size"), float(np.clip(radius / 12, 0.004, 0.012)))

    f0, d = s.frame_start, s.duration
    at = lambda tick: f0 + d * tick / CLOCK
    key(liquid, input_path(mod, input_id(group, "Progress")), [(at(0), 0.0), (at(CLOCK), 1.0)], 'LINEAR')
    origin = control_start(s.front_angle)
    for i in range(3):                                                       # the whole morph: the control goes from outside to the centre
        key(control, "location", [(at(FRONT[0]), float(origin[i])), (at(FRONT[1]), 0.0)], index=i)
    if s.hide_target:
        target.hide_render = True
        target.hide_set(True)
    scene.frame_end = max(scene.frame_end, int(math.ceil(at(CLOCK))))
    for o in context.selected_objects:
        o.select_set(False)
    liquid.select_set(True)
    context.view_layer.objects.active = liquid
    return liquid, control, f"{len(trace)} trace points ({mode.lower()}), {len(points)} points in all"
