bl_info = {
    "name": "Basic Rigging Tools",
    "author": "Pablo Tamariz",
    "version": (1, 0, 0),
    "blender": (4, 0, 0),
    "location": "View3D > Sidebar (N) > Rig Tools & Item",
    "description": "Modular rigging chain generator, automatic 2-bone IK setup, spline control shapes, and animator world-space transform matching.",
    "warning": "",
    "doc_url": "https://github.com/PabloTamarizCajas/Blender_Basic_Rigging_Tools",
    "tracker_url": "https://github.com/PabloTamarizCajas/Blender_Basic_Rigging_Tools/issues",
    "category": "Rigging",
}

import bpy
import math
import mathutils

# Global clipboard to store shape data
shape_clipboard = {}

# Global clipboard to store bone transformations (World Space)
transform_clipboard = {"global_matrix": None}

# ==============================================================================
# VIEW3D TOOLS (Cursor & Instancing)
# ==============================================================================

class VIEW3D_OT_cursor_to_center(bpy.types.Operator):
    bl_idname = "view3d.cursor_to_center"
    bl_label = "Center Cursor"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        try:
            bpy.ops.view3d.snap_cursor_to_selected()
            self.report({'INFO'}, "Cursor snapped to selection")
        except Exception as e:
            self.report({'ERROR'}, f"Error: {str(e)}")
        return {'FINISHED'}

class VIEW3D_OT_selection_to_cursor(bpy.types.Operator):
    bl_idname = "view3d.selection_to_cursor"
    bl_label = "Selection to Cursor"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        try:
            bpy.ops.view3d.snap_selected_to_cursor(use_offset=False)
            self.report({'INFO'}, "Selection snapped to cursor")
        except Exception as e:
            self.report({'ERROR'}, f"Error: {str(e)}")
        return {'FINISHED'}

class VIEW3D_OT_create_helper_empty(bpy.types.Operator):
    bl_idname = "view3d.create_helper_empty"
    bl_label = "Create Helper Empty"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        cursor = context.scene.cursor
        saved_loc = cursor.location.copy()

        bpy.ops.view3d.snap_cursor_to_selected()
        target_loc = cursor.location.copy()
        cursor.location = saved_loc

        coll_name = "Helpers Position"
        if coll_name not in bpy.data.collections:
            new_coll = bpy.data.collections.new(coll_name)
            context.scene.collection.children.link(new_coll)
        target_coll = bpy.data.collections[coll_name]

        empty = bpy.data.objects.new("Helper_Empty", None)
        empty.empty_display_type = 'PLAIN_AXES'
        empty.empty_display_size = 1.0
        empty.location = target_loc
        target_coll.objects.link(empty)

        if context.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
            
        for obj in context.selected_objects:
            obj.select_set(False)
            
        empty.select_set(True)
        context.view_layer.objects.active = empty

        self.report({'INFO'}, "Helper Empty created")
        return {'FINISHED'}


# ==============================================================================
# RIGGING CHAIN GENERATION (Edit Mode)
# ==============================================================================

class ARMATURE_OT_generate_rig_chain(bpy.types.Operator):
    bl_idname = "armature.generate_rig_chain"
    bl_label = "Duplicate & Constrain Chain"
    bl_options = {'REGISTER', 'UNDO'}

    prefix_from: bpy.props.StringProperty(name="Find Prefix", default="DEF_")
    prefix_to: bpy.props.StringProperty(name="Replace With", default="MCH_")

    @classmethod
    def poll(cls, context):
        return context.mode == 'EDIT_ARMATURE'

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        if not self.prefix_from or not self.prefix_to:
            self.report({'WARNING'}, "Prefixes cannot be empty")
            return {'CANCELLED'}

        original_names = [b.name for b in context.selected_editable_bones if b.name.startswith(self.prefix_from)]
        if not original_names:
            self.report({'WARNING'}, f"No bones selected starting with '{self.prefix_from}'")
            return {'CANCELLED'}
            
        for b in context.selected_editable_bones:
            if b.name not in original_names:
                b.select = b.select_head = b.select_tail = False
                
        bpy.ops.armature.duplicate()
        
        arm_data = context.active_object.data
        coll_name = self.prefix_to.strip("_")
        target_coll = arm_data.collections.get(coll_name)
        if not target_coll:
            target_coll = arm_data.collections.new(coll_name)
        
        bone_map = {}
        for b in context.selected_editable_bones:
            for old_name in original_names:
                if b.name.startswith(old_name):
                    new_name = old_name.replace(self.prefix_from, self.prefix_to, 1)
                    if new_name.rfind(".") != -1:
                        base_name, suffix = new_name.rsplit(".", 1)
                        if suffix.isdigit():
                            new_name = base_name
                            
                    b.name = new_name
                    b.use_deform = False 
                    bone_map[old_name] = new_name
                    
                    target_coll.assign(b)
                    for coll in arm_data.collections:
                        if coll != target_coll:
                            coll.unassign(b)
                    break
                    
        bpy.ops.object.mode_set(mode='POSE')
        armature_obj = context.active_object
        
        for old_name, new_name in bone_map.items():
            new_pose_bone = armature_obj.pose.bones.get(new_name)
            if new_pose_bone:
                for c in reversed(new_pose_bone.constraints):
                    new_pose_bone.constraints.remove(c)
                    
            old_pose_bone = armature_obj.pose.bones.get(old_name)
            if old_pose_bone:
                constraint = old_pose_bone.constraints.new('COPY_TRANSFORMS')
                constraint.name = f"CopyTrans_{new_name}"
                constraint.target = armature_obj
                constraint.subtarget = new_name
                
        bpy.ops.object.mode_set(mode='EDIT')
        self.report({'INFO'}, f"Generated {len(bone_map)} {coll_name} bones successfully")
        return {'FINISHED'}

class ARMATURE_OT_create_ik_system(bpy.types.Operator):
    bl_idname = "armature.create_ik_system"
    bl_label = "MCH to IK System"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.mode == 'EDIT_ARMATURE'

    def execute(self, context):
        sel_bones = context.selected_editable_bones
        
        if len(sel_bones) != 2:
            self.report({'WARNING'}, "Select exactly 2 connected bones (e.g., UpperArm and Forearm)")
            return {'CANCELLED'}
            
        if sel_bones[0].parent == sel_bones[1]:
            b_upper, b_lower = sel_bones[1], sel_bones[0]
        elif sel_bones[1].parent == sel_bones[0]:
            b_upper, b_lower = sel_bones[0], sel_bones[1]
        else:
            self.report({'WARNING'}, "Bones must be parented sequentially")
            return {'CANCELLED'}

        arm_obj = context.active_object
        arm_data = arm_obj.data

        A = b_upper.head 
        B = b_lower.head 
        C = b_lower.tail 

        AC = C - A
        AB = B - A
        
        if AC.dot(AC) != 0:
            proj = AC * (AB.dot(AC) / AC.dot(AC))
        else:
            proj = mathutils.Vector((0, 0, 0))
            
        pv_dir = AB - proj
        pv_dir.normalize()
        pv_loc = B + (pv_dir * b_upper.length * 1.5)

        ik_name = b_lower.name.replace("MCH_", "CTRL_IK_")
        ik_bone = arm_data.edit_bones.new(ik_name)
        ik_bone.head = b_lower.tail
        ik_bone.tail = b_lower.tail + mathutils.Vector((0, b_lower.length * 0.2, 0)) 
        ik_bone.use_deform = False
        ik_bone.parent = None 

        pv_name = b_lower.name.replace("MCH_", "CTRL_PV_")
        pv_bone = arm_data.edit_bones.new(pv_name)
        pv_bone.head = pv_loc
        pv_bone.tail = pv_loc + mathutils.Vector((0, b_lower.length * 0.2, 0))
        pv_bone.use_deform = False
        pv_bone.parent = None 

        ik_coll = arm_data.collections.get("CTRL_IK")
        if not ik_coll:
            ik_coll = arm_data.collections.new("CTRL_IK")
        
        ik_coll.assign(ik_bone)
        ik_coll.assign(pv_bone)

        for coll in arm_data.collections:
            if coll != ik_coll:
                coll.unassign(ik_bone)
                coll.unassign(pv_bone)

        bpy.ops.object.mode_set(mode='POSE')
        
        lower_pose_bone = arm_obj.pose.bones.get(b_lower.name)
        if lower_pose_bone:
            for c in reversed(lower_pose_bone.constraints):
                lower_pose_bone.constraints.remove(c)
                
            ik_constraint = lower_pose_bone.constraints.new('IK')
            ik_constraint.name = "IK_System"
            ik_constraint.target = arm_obj
            ik_constraint.subtarget = ik_name
            ik_constraint.pole_target = arm_obj
            ik_constraint.pole_subtarget = pv_name
            ik_constraint.chain_count = 2
            
        bpy.ops.object.mode_set(mode='EDIT')
        self.report({'INFO'}, f"IK System generated: {ik_name} & {pv_name}")
        return {'FINISHED'}


# ==============================================================================
# CUSTOM SHAPES ENGINE (Pose Mode)
# ==============================================================================

class ARMATURE_OT_assign_sphere(bpy.types.Operator):
    bl_idname = "armature.assign_sphere"
    bl_label = "Sphere Shape (Curve)"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.mode == 'POSE'

    def execute(self, context):
        if not context.selected_pose_bones: return {'CANCELLED'}
        
        wgt_name = "WGT_Shapes"
        wgt_coll = bpy.data.collections.get(wgt_name)
        if not wgt_coll:
            wgt_coll = bpy.data.collections.new(wgt_name)
            context.scene.collection.children.link(wgt_coll)

        shape_name = "WGT_Sphere"
        obj = bpy.data.objects.get(shape_name)
        
        if not obj:
            curve = bpy.data.curves.new(shape_name, 'CURVE')
            curve.dimensions = '3D'
            res = 16 
            r = 0.5
            
            s_xy = curve.splines.new('POLY')
            s_xy.use_cyclic_u = True
            s_xy.points.add(res - 1)
            for i in range(res):
                angle = i * (2 * math.pi / res)
                s_xy.points[i].co = (r * math.cos(angle), r * math.sin(angle), 0, 1)
                
            s_xz = curve.splines.new('POLY')
            s_xz.use_cyclic_u = True
            s_xz.points.add(res - 1)
            for i in range(res):
                angle = i * (2 * math.pi / res)
                s_xz.points[i].co = (r * math.cos(angle), 0, r * math.sin(angle), 1)

            s_yz = curve.splines.new('POLY')
            s_yz.use_cyclic_u = True
            s_yz.points.add(res - 1)
            for i in range(res):
                angle = i * (2 * math.pi / res)
                s_yz.points[i].co = (0, r * math.cos(angle), r * math.sin(angle), 1)

            obj = bpy.data.objects.new(shape_name, curve)
            wgt_coll.objects.link(obj)
            obj.hide_viewport = True
            obj.hide_render = True

        for pb in context.selected_pose_bones:
            pb.custom_shape = obj
            pb.use_custom_shape_bone_size = True

        self.report({'INFO'}, "True Spline Sphere assigned")
        return {'FINISHED'}

class ARMATURE_OT_assign_ring(bpy.types.Operator):
    bl_idname = "armature.assign_ring"
    bl_label = "Ring Shape (Curve)"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.mode == 'POSE'

    def execute(self, context):
        if not context.selected_pose_bones: return {'CANCELLED'}
        arm_obj = context.active_object

        wgt_name = "WGT_Shapes"
        wgt_coll = bpy.data.collections.get(wgt_name)
        if not wgt_coll:
            wgt_coll = bpy.data.collections.new(wgt_name)
            context.scene.collection.children.link(wgt_coll)

        shape_name = "WGT_Ring"
        obj = bpy.data.objects.get(shape_name)
        
        if not obj:
            bpy.ops.object.mode_set(mode='OBJECT')
            bpy.ops.curve.primitive_bezier_circle_add(radius=1.0)
            obj = context.active_object
            obj.name = shape_name
            obj.data.name = shape_name
            
            for coll in obj.users_collection: 
                coll.objects.unlink(obj)
            wgt_coll.objects.link(obj)
            obj.hide_viewport = True
            obj.hide_render = True
            
            context.view_layer.objects.active = arm_obj
            bpy.ops.object.mode_set(mode='POSE')

        for pb in context.selected_pose_bones:
            pb.custom_shape = obj
            pb.use_custom_shape_bone_size = True

        self.report({'INFO'}, "Spline Ring assigned")
        return {'FINISHED'}

class ARMATURE_OT_assign_cylinder(bpy.types.Operator):
    bl_idname = "armature.assign_cylinder"
    bl_label = "Cylinder Shape (Curve)"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.mode == 'POSE'

    def execute(self, context):
        if not context.selected_pose_bones: return {'CANCELLED'}
        
        wgt_name = "WGT_Shapes"
        wgt_coll = bpy.data.collections.get(wgt_name)
        if not wgt_coll:
            wgt_coll = bpy.data.collections.new(wgt_name)
            context.scene.collection.children.link(wgt_coll)

        shape_name = "WGT_Cylinder"
        obj = bpy.data.objects.get(shape_name)
        
        if not obj:
            curve = bpy.data.curves.new(shape_name, 'CURVE')
            curve.dimensions = '3D'
            res = 8 
            
            s_bottom = curve.splines.new('POLY')
            s_bottom.use_cyclic_u = True
            s_bottom.points.add(res - 1)
            for i in range(res):
                angle = i * (2 * math.pi / res)
                s_bottom.points[i].co = (0.5 * math.cos(angle), 0.5 * math.sin(angle), -0.5, 1)
                
            s_top = curve.splines.new('POLY')
            s_top.use_cyclic_u = True
            s_top.points.add(res - 1)
            for i in range(res):
                angle = i * (2 * math.pi / res)
                s_top.points[i].co = (0.5 * math.cos(angle), 0.5 * math.sin(angle), 0.5, 1)
                
            for i in range(0, res, 2):
                angle = i * (2 * math.pi / res)
                x, y = 0.5 * math.cos(angle), 0.5 * math.sin(angle)
                s_pillar = curve.splines.new('POLY')
                s_pillar.points.add(1)
                s_pillar.points[0].co = (x, y, -0.5, 1)
                s_pillar.points[1].co = (x, y, 0.5, 1)

            obj = bpy.data.objects.new(shape_name, curve)
            wgt_coll.objects.link(obj)
            obj.hide_viewport = True
            obj.hide_render = True

        for pb in context.selected_pose_bones:
            pb.custom_shape = obj
            pb.use_custom_shape_bone_size = True

        self.report({'INFO'}, "True Spline Cylinder assigned")
        return {'FINISHED'}

class ARMATURE_OT_assign_box(bpy.types.Operator):
    bl_idname = "armature.assign_box"
    bl_label = "Box Shape (Curve)"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.mode == 'POSE'

    def execute(self, context):
        if not context.selected_pose_bones: return {'CANCELLED'}
        
        wgt_name = "WGT_Shapes"
        wgt_coll = bpy.data.collections.get(wgt_name)
        if not wgt_coll:
            wgt_coll = bpy.data.collections.new(wgt_name)
            context.scene.collection.children.link(wgt_coll)

        shape_name = "WGT_Box"
        obj = bpy.data.objects.get(shape_name)
        
        if not obj:
            curve = bpy.data.curves.new(shape_name, 'CURVE')
            curve.dimensions = '3D'
            
            pts = [
                (-0.5,-0.5,-0.5), (0.5,-0.5,-0.5), (0.5,0.5,-0.5), (-0.5,0.5,-0.5), (-0.5,-0.5,-0.5),
                (-0.5,-0.5,0.5), (0.5,-0.5,0.5), (0.5,0.5,0.5), (-0.5,0.5,0.5), (-0.5,-0.5,0.5)
            ]
            s1 = curve.splines.new('POLY')
            s1.points.add(len(pts)-1)
            for i, c in enumerate(pts): s1.points[i].co = (*c, 1)
            
            pillars = [
                [(0.5,-0.5,-0.5), (0.5,-0.5,0.5)],
                [(0.5,0.5,-0.5), (0.5,0.5,0.5)],
                [(-0.5,0.5,-0.5), (-0.5,0.5,0.5)]
            ]
            for p in pillars:
                s = curve.splines.new('POLY')
                s.points.add(1)
                s.points[0].co = (*p[0], 1)
                s.points[1].co = (*p[1], 1)

            obj = bpy.data.objects.new(shape_name, curve)
            wgt_coll.objects.link(obj)
            obj.hide_viewport = True
            obj.hide_render = True

        for pb in context.selected_pose_bones:
            pb.custom_shape = obj
            pb.use_custom_shape_bone_size = True

        self.report({'INFO'}, "True Spline Box assigned")
        return {'FINISHED'}

class ARMATURE_OT_shape_transform(bpy.types.Operator):
    bl_idname = "armature.shape_transform"
    bl_label = "Transform Shape"
    bl_options = {'REGISTER', 'UNDO'}
    
    action: bpy.props.StringProperty() 
    axis: bpy.props.IntProperty()      
    amount: bpy.props.FloatProperty()  

    @classmethod
    def poll(cls, context):
        return context.mode == 'POSE'

    def execute(self, context):
        for pb in context.selected_pose_bones:
            if self.action == "SCALE":
                pb.custom_shape_scale_xyz[self.axis] *= self.amount
            elif self.action == "OFFSET":
                pb.custom_shape_translation[self.axis] += self.amount
            elif self.action == "ROTATE":
                pb.custom_shape_rotation_euler[self.axis] += self.amount
        return {'FINISHED'}

class ARMATURE_OT_shape_mirror(bpy.types.Operator):
    bl_idname = "armature.shape_mirror"
    bl_label = "Mirror Shape (.L <-> .R)"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.mode == 'POSE'

    def execute(self, context):
        arm = context.active_object
        count = 0
        for pb in context.selected_pose_bones:
            name = pb.name
            
            if name.endswith(".L"): target_name = name[:-2] + ".R"
            elif name.endswith(".R"): target_name = name[:-2] + ".L"
            else: continue
            
            target_pb = arm.pose.bones.get(target_name)
            if target_pb:
                target_pb.custom_shape = pb.custom_shape
                target_pb.use_custom_shape_bone_size = pb.use_custom_shape_bone_size
                target_pb.custom_shape_scale_xyz = pb.custom_shape_scale_xyz
                
                t = pb.custom_shape_translation
                target_pb.custom_shape_translation = (-t[0], t[1], t[2])
                
                r = pb.custom_shape_rotation_euler
                target_pb.custom_shape_rotation_euler = (r[0], -r[1], -r[2])
                
                count += 1
                
        self.report({'INFO'}, f"Mirrored {count} shapes successfully")
        return {'FINISHED'}

class ARMATURE_OT_shape_copy(bpy.types.Operator):
    bl_idname = "armature.shape_copy"
    bl_label = "Copy Shape (To Clipboard)"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.mode == 'POSE' and context.active_pose_bone

    def execute(self, context):
        global shape_clipboard
        pb = context.active_pose_bone
        
        shape_clipboard = {
            'shape': pb.custom_shape,
            'use_size': pb.use_custom_shape_bone_size,
            'scale': pb.custom_shape_scale_xyz.copy(),
            'trans': pb.custom_shape_translation.copy(),
            'rot': pb.custom_shape_rotation_euler.copy()
        }
        
        self.report({'INFO'}, f"Shape copied from {pb.name}")
        return {'FINISHED'}

class ARMATURE_OT_shape_paste(bpy.types.Operator):
    bl_idname = "armature.shape_paste"
    bl_label = "Paste Shape (From Clipboard)"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.mode == 'POSE'

    def execute(self, context):
        global shape_clipboard
        if not shape_clipboard:
            self.report({'WARNING'}, "Clipboard is empty! Copy a shape first.")
            return {'CANCELLED'}
            
        count = 0
        for pb in context.selected_pose_bones:
            pb.custom_shape = shape_clipboard['shape']
            pb.use_custom_shape_bone_size = shape_clipboard['use_size']
            pb.custom_shape_scale_xyz = shape_clipboard['scale'].copy()
            pb.custom_shape_translation = shape_clipboard['trans'].copy()
            pb.custom_shape_rotation_euler = shape_clipboard['rot'].copy()
            count += 1
            
        self.report({'INFO'}, f"Shape pasted to {count} bones")
        return {'FINISHED'}

class ARMATURE_OT_transform_copy_global(bpy.types.Operator):
    bl_idname = "armature.transform_copy_global"
    bl_label = "Copy Global Transform"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.mode == 'POSE' and context.active_pose_bone

    def execute(self, context):
        global transform_clipboard
        arm_obj = context.active_object
        pb = context.active_pose_bone
        
        transform_clipboard["global_matrix"] = arm_obj.matrix_world @ pb.matrix.copy()
        
        self.report({'INFO'}, f"Global transform copied from {pb.name}")
        return {'FINISHED'}

class ARMATURE_OT_transform_paste_global(bpy.types.Operator):
    bl_idname = "armature.transform_paste_global"
    bl_label = "Paste Global Transform"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.mode == 'POSE'

    def execute(self, context):
        global transform_clipboard
        if transform_clipboard["global_matrix"] is None:
            self.report({'WARNING'}, "Transform clipboard is empty! Copy first.")
            return {'CANCELLED'}
            
        arm_obj = context.active_object
        target_matrix = transform_clipboard["global_matrix"]
        
        count = 0
        for pb in context.selected_pose_bones:
            pb.matrix = arm_obj.matrix_world.inverted() @ target_matrix
            context.view_layer.update()
            count += 1
            
        self.report({'INFO'}, f"Global transform pasted to {count} bones")
        return {'FINISHED'}

class ARMATURE_OT_set_custom_color(bpy.types.Operator):
    bl_idname = "armature.set_custom_color"
    bl_label = "Set Custom Color"
    bl_options = {'REGISTER', 'UNDO'}
    
    color_name: bpy.props.StringProperty()

    @classmethod
    def poll(cls, context):
        return context.mode == 'POSE'

    def execute(self, context):
        colors = {
            'RED': (1.0, 0.05, 0.05),
            'BLUE': (0.05, 0.3, 1.0),
            'YELLOW': (1.0, 0.9, 0.0),
            'GREEN': (0.0, 1.0, 0.1),
            'PURPLE': (0.6, 0.1, 0.9),
            'CYAN': (0.0, 0.8, 1.0),
            'ORANGE': (1.0, 0.4, 0.0)
        }
        
        rgb = colors.get(self.color_name, (1, 1, 1))
        
        for pb in context.selected_pose_bones:
            pb.bone.color.palette = 'CUSTOM'
            pb.bone.color.custom.normal = rgb
            pb.bone.color.custom.select = (min(rgb[0]+0.3, 1), min(rgb[1]+0.3, 1), min(rgb[2]+0.3, 1))
            pb.bone.color.custom.active = (min(rgb[0]+0.6, 1), min(rgb[1]+0.6, 1), min(rgb[2]+0.6, 1))
            
        return {'FINISHED'}


# ==============================================================================
# UI PANELS (Split for Rigging vs Animation)
# ==============================================================================

# PANEL 1: Tools for the Rigger (Stays in its own tab)
class VIEW3D_PT_rigging_builder(bpy.types.Panel):
    bl_label = "Rig Builder & Shapes"
    bl_idname = "VIEW3D_PT_rigging_builder"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Rig Tools" # Dedicated tab for rig building

    def draw(self, context):
        layout = self.layout
        
        # --- VIEW3D TOOLS ---
        col = layout.column(align=True)
        col.label(text="Cursor & Origins", icon='CURSOR')
        col.operator("view3d.cursor_to_center", text="Cursor to Selection", icon='SNAP_GRID')
        col.operator("view3d.selection_to_cursor", text="Selection to Cursor", icon='SNAP_ON')
        col.operator("view3d.create_helper_empty", text="Empty at Center", icon='EMPTY_AXIS')
        
        layout.separator()
        
        # --- RIGGING AUTOMATION ---
        col = layout.column(align=True)
        col.label(text="Modular Chain Generator", icon='BONE_DATA')
        col.operator("armature.generate_rig_chain", text="Duplicate & Constrain Chain", icon='COPYDOWN')
        
        layout.separator()
        col.label(text="Advanced Kinematics", icon='CON_KINEMATIC')
        col.operator("armature.create_ik_system", text="Create IK System (from MCH)", icon='CON_TRACKTO')
        
        layout.separator()
        
        # --- CUSTOM SHAPES (ASSIGNMENT) ---
        col = layout.column(align=True)
        col.label(text="Control Shapes (Pose Mode)", icon='OUTLINER_OB_CURVE')
        
        row = col.row(align=True)
        row.operator("armature.assign_ring", text="Ring", icon='CURVE_NCIRCLE')
        row.operator("armature.assign_cylinder", text="Cylinder", icon='MESH_CYLINDER')
        
        row = col.row(align=True)
        row.operator("armature.assign_box", text="Box", icon='MESH_CUBE')
        row.operator("armature.assign_sphere", text="Sphere", icon='MESH_UVSPHERE')

        layout.separator()

        col.operator("armature.shape_mirror", text="Mirror Shape (.L ↔ .R)", icon='MOD_MIRROR')
        row = col.row(align=True)
        row.operator("armature.shape_copy", text="Copy Shape", icon='COPYDOWN')
        row.operator("armature.shape_paste", text="Paste Shape", icon='PASTEDOWN')
        
        layout.separator()
        
        # --- ROTATION TRANSFORM ---
        col = layout.column(align=True)
        col.label(text="Rotate Shape (90°):", icon='FILE_REFRESH')
        row = col.row(align=True)
        op = row.operator("armature.shape_transform", text="X")
        op.action = "ROTATE"; op.axis = 0; op.amount = 1.5708
        op = row.operator("armature.shape_transform", text="Y")
        op.action = "ROTATE"; op.axis = 1; op.amount = 1.5708
        op = row.operator("armature.shape_transform", text="Z")
        op.action = "ROTATE"; op.axis = 2; op.amount = 1.5708

        layout.separator()

        # --- SCALE TRANSFORM ---
        col = layout.column(align=True)
        col.label(text="Scale (Thickness):", icon='FULLSCREEN_ENTER')
        for i, axis in enumerate(["X", "Y", "Z"]):
            row = col.row(align=True)
            row.label(text=axis)
            op_down = row.operator("armature.shape_transform", text="-")
            op_down.action = "SCALE"; op_down.axis = i; op_down.amount = 0.9
            op_up = row.operator("armature.shape_transform", text="+")
            op_up.action = "SCALE"; op_up.axis = i; op_up.amount = 1.1

        layout.separator()

        # --- OFFSET TRANSFORM ---
        col = layout.column(align=True)
        col.label(text="Offset (Move):", icon='VIEW_PAN')
        for i, axis in enumerate(["X", "Y", "Z"]):
            row = col.row(align=True)
            row.label(text=axis)
            op_down = row.operator("armature.shape_transform", text="◄")
            op_down.action = "OFFSET"; op_down.axis = i; op_down.amount = -0.1
            op_up = row.operator("armature.shape_transform", text="►")
            op_up.action = "OFFSET"; op_up.axis = i; op_up.amount = 0.1
            
        layout.separator()

        # --- BONE COLORS ---
        col = layout.column(align=True)
        col.label(text="Control Colors (Pure):", icon='COLOR')
        
        row = col.row(align=True)
        op = row.operator("armature.set_custom_color", text="Red"); op.color_name = 'RED'
        op = row.operator("armature.set_custom_color", text="Blue"); op.color_name = 'BLUE'
        op = row.operator("armature.set_custom_color", text="Yellow"); op.color_name = 'YELLOW'
        
        row = col.row(align=True)
        op = row.operator("armature.set_custom_color", text="Green"); op.color_name = 'GREEN'
        op = row.operator("armature.set_custom_color", text="Purple"); op.color_name = 'PURPLE'
        op = row.operator("armature.set_custom_color", text="Cyan"); op.color_name = 'CYAN'

        row = col.row(align=True)
        op = row.operator("armature.set_custom_color", text="Orange"); op.color_name = 'ORANGE'


# PANEL 2: Tools for the Animator (Moves to the "Item" tab)
class VIEW3D_PT_animator_tools(bpy.types.Panel):
    bl_label = "Animator Rig Tools"
    bl_idname = "VIEW3D_PT_animator_tools"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Item" # Native Item tab for animators

    def draw(self, context):
        layout = self.layout
        
        # --- GLOBAL TRANSFORMS (SPACE MATCHING) ---
        col = layout.column(align=True)
        col.label(text="Global Transforms (Space Match):", icon='ORIENTATION_GLOBAL')
        
        row = col.row(align=True)
        row.operator("armature.transform_copy_global", text="Copy Transform", icon='COPYDOWN')
        row.operator("armature.transform_paste_global", text="Paste Transform", icon='PASTEDOWN')


# ==============================================================================
# REGISTRATION
# ==============================================================================

classes = (
    VIEW3D_OT_cursor_to_center,
    VIEW3D_OT_selection_to_cursor,
    VIEW3D_OT_create_helper_empty,
    
    ARMATURE_OT_generate_rig_chain,
    ARMATURE_OT_create_ik_system,
    
    ARMATURE_OT_assign_ring,
    ARMATURE_OT_assign_cylinder,
    ARMATURE_OT_assign_box,
    ARMATURE_OT_assign_sphere,
    
    ARMATURE_OT_shape_transform,
    ARMATURE_OT_shape_mirror,
    ARMATURE_OT_shape_copy,
    ARMATURE_OT_shape_paste,
    ARMATURE_OT_set_custom_color,
    
    ARMATURE_OT_transform_copy_global,
    ARMATURE_OT_transform_paste_global,
    
    VIEW3D_PT_rigging_builder, # Rigging Builder panel
    VIEW3D_PT_animator_tools,  # Animator Space-Matching panel
)

def register():
    for cls in classes:
        bpy.utils.register_class(cls)

def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)

if __name__ == "__main__":
    register()
