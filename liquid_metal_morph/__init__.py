# SPDX-License-Identifier: GPL-3.0-or-later
"""Liquid Metal Morph: chrome droplets gather into a blob and pour into any curve, text or mesh. Geometry Nodes, no simulation."""
import math

import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty, PointerProperty

from . import core, studio

bl_info = {
    "name": "Liquid Metal Morph",
    "author": "Lucas Burdier",
    "version": (1, 0, 0),
    "blender": (5, 0, 0),
    "location": "View3D > Sidebar > Liquid",
    "description": "Chrome droplets gather into a blob and pour into any curve, text or mesh. Geometry Nodes, no simulation",
    "category": "Object",
}


def is_target(_self, obj):
    return obj.type in {'CURVE', 'FONT', 'MESH', 'SURFACE', 'META'} and "lmm_scale" not in obj


class LMM_Settings(bpy.types.PropertyGroup):
    target: PointerProperty(name="Target", type=bpy.types.Object, poll=is_target,
                            description="The curve, text or mesh the metal pours into")
    trace: EnumProperty(name="Trace", default='AUTO', items=(
        ('AUTO', "Auto", "Tubes along curves and outlines, a skin on closed meshes"),
        ('OUTLINE', "Outline", "Tubes along the edges of curves and the outlines of flat shapes"),
        ('SURFACE', "Surface", "A skin of metal over the faces")))
    thickness: FloatProperty(name="Thickness", default=0.078, min=0.02, max=0.25, subtype='FACTOR',
                             description="Radius of the tubes, as a share of the size of the target")
    frame_start: IntProperty(name="Start", default=1, description="Frame where the first droplets set off")
    duration: IntProperty(name="Duration", default=240, min=24, soft_max=1000, description="Length of the whole animation, in frames")
    front_angle: FloatProperty(name="Front Angle", default=math.radians(-46), subtype='ANGLE',
                               description="Side the metal pours in from, seen from the front (0 is the right, -90 the bottom)")
    droplets: IntProperty(name="Droplets", default=150, min=0, soft_max=600, description="Droplets that fly in and build the blob")
    mist: IntProperty(name="Mist", default=650, min=0, soft_max=4000, description="Tiny droplets that converge on their own")
    sparks: IntProperty(name="Sparks", default=380, min=0, soft_max=4000, description="Tiny droplets that leave the blob for the shape")
    seed: IntProperty(name="Seed", default=11, min=0)
    hide_target: BoolProperty(name="Hide Target", default=True, description="Hide the target once the liquid is built")
    studio_world: BoolProperty(name="Reflection World", default=True,
                               description="Replace the world of the scene: black for the camera, a blurred interior for reflections")
    studio_camera: BoolProperty(name="Front Camera", default=True, description="Add a camera facing the shape and make it the scene camera")
    studio_standard: BoolProperty(name="Standard View Transform", default=True,
                                  description="Switch colour management to Standard: AgX and Filmic grey out the white of the chrome")


def liquid_of(context):
    obj = context.active_object
    if obj and "lmm_scale" in obj:
        return obj
    if obj and obj.parent and "lmm_scale" in obj.parent:
        return obj.parent
    return None


class LMM_OT_create(bpy.types.Operator):
    bl_idname = "lmm.create"
    bl_label = "Create Liquid Metal"
    bl_description = "Build the liquid metal animation on the target"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        s = context.scene.lmm
        return context.mode == 'OBJECT' and (s.target or (context.active_object and is_target(None, context.active_object)))

    def execute(self, context):
        s = context.scene.lmm
        target = s.target or context.active_object
        try:
            _liquid, _control, report = core.create(context, target, s)
        except ValueError as err:
            self.report({'ERROR'}, str(err))
            return {'CANCELLED'}
        self.report({'INFO'}, "Liquid metal: " + report)
        return {'FINISHED'}


class LMM_OT_studio(bpy.types.Operator):
    bl_idname = "lmm.studio"
    bl_label = "Add Studio"
    bl_description = "Add the lights that make chrome read around the active liquid object: panels, a sweep and a reflection world"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT' and liquid_of(context) is not None

    def execute(self, context):
        s = context.scene.lmm
        studio.setup(context, liquid_of(context), s.studio_world, s.studio_camera, s.studio_standard)
        return {'FINISHED'}


class LMM_OT_select_control(bpy.types.Operator):
    bl_idname = "lmm.select_control"
    bl_label = "Select Control"
    bl_description = "Select the empty that drives the morph. Move, turn or scale it and the front follows"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT' and liquid_of(context) is not None

    def execute(self, context):
        liquid = liquid_of(context)
        control = next((c for c in liquid.children if c.type == 'EMPTY' and "Studio" not in c.name), None)
        if not control:
            self.report({'ERROR'}, "This liquid has no control empty")
            return {'CANCELLED'}
        for o in context.selected_objects:
            o.select_set(False)
        control.select_set(True)
        context.view_layer.objects.active = control
        return {'FINISHED'}


class LMM_PT_panel(bpy.types.Panel):
    bl_idname = "LMM_PT_panel"
    bl_label = "Liquid Metal Morph"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Liquid"

    def draw(self, context):
        s = context.scene.lmm
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False
        col = layout.column()
        col.prop(s, "target")
        col.prop(s, "trace")
        col.prop(s, "thickness")
        col = layout.column(align=True)
        col.prop(s, "frame_start")
        col.prop(s, "duration")
        layout.prop(s, "front_angle")
        col = layout.column(align=True)
        col.prop(s, "droplets")
        col.prop(s, "mist")
        col.prop(s, "sparks")
        col.prop(s, "seed")
        layout.prop(s, "hide_target")
        row = layout.row()
        row.scale_y = 1.4
        row.operator("lmm.create", icon='MOD_FLUIDSIM')
        box = layout.box()
        box.label(text="Studio", icon='LIGHT_AREA')
        col = box.column(align=True)
        col.prop(s, "studio_world")
        col.prop(s, "studio_camera")
        col.prop(s, "studio_standard")
        box.operator("lmm.studio", icon='LIGHT')
        layout.operator("lmm.select_control", icon='EMPTY_AXIS')


CLASSES = (LMM_Settings, LMM_OT_create, LMM_OT_studio, LMM_OT_select_control, LMM_PT_panel)


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)
    bpy.types.Scene.lmm = PointerProperty(type=LMM_Settings)


def unregister():
    del bpy.types.Scene.lmm
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)
