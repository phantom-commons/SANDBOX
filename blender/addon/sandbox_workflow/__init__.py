"""
SANDBOX Workflow addon for Blender 3.2.

Sidebar panel (N key -> SANDBOX tab) with one-click actions:
  - Build apartment
  - Detail apartment
  - Add parametric structure (Geometry Nodes)
  - Export to Godot

All heavy logic lives in the scripts next to this addon, so the panel is only
a thin launcher. Install: Edit > Preferences > Add-ons > Install... and select
this folder (or a zip of it).
"""

import bpy
import os
import importlib.util

bl_info = {
    "name": "SANDBOX Workflow",
    "author": "SANDBOX",
    "version": (1, 0, 0),
    "blender": (3, 2, 0),
    "location": "View3D > Sidebar > SANDBOX",
    "description": "One-click apartment building, detailing, parametric structures and GLB export to Godot.",
    "category": "Object",
}

ROOT = r"C:/Path/To/SANDBOX\blender"


def load_module(filename):
    path = os.path.join(ROOT, filename)
    spec = importlib.util.spec_from_file_location(filename[:-3], path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class SANDBOX_OT_build(bpy.types.Operator):
    bl_idname = "sandbox.build_apartment"
    bl_label = "Build apartment"
    bl_description = "Create the base apartment under Apartment_Root"

    def execute(self, context):
        load_module("build_apartment.py")
        self.report({"INFO"}, "Apartment built")
        return {"FINISHED"}


class SANDBOX_OT_detail(bpy.types.Operator):
    bl_idname = "sandbox.detail_apartment"
    bl_label = "Detail apartment"
    bl_description = "Add partitions, trim, fire escape and furniture"

    def execute(self, context):
        load_module("detail_apartment.py")
        self.report({"INFO"}, "Apartment detailed")
        return {"FINISHED"}


class SANDBOX_OT_structure(bpy.types.Operator):
    bl_idname = "sandbox.add_structure"
    bl_label = "Add parametric structure"
    bl_description = "Create the SB_Structure_Frame Geometry Nodes group"

    def execute(self, context):
        module = load_module("structure_nodes.py")
        module.create_structure_group()
        self.report({"INFO"}, "Parametric structure added")
        return {"FINISHED"}


class SANDBOX_OT_export(bpy.types.Operator):
    bl_idname = "sandbox.export_godot"
    bl_label = "Export to Godot"
    bl_description = "Export the SANDBOX_Apartment collection to the Godot project"

    def execute(self, context):
        module = load_module("export_to_godot.py")
        collection = bpy.data.collections.get("SANDBOX_Apartment")
        if collection is None:
            self.report({"ERROR"}, "SANDBOX_Apartment collection not found")
            return {"CANCELLED"}
        module.export_collection("Apartment", collection)
        self.report({"INFO"}, "Apartment.glb exported")
        return {"FINISHED"}


class SANDBOX_OT_export_structure(bpy.types.Operator):
    bl_idname = "sandbox.export_structure"
    bl_label = "Export structure"
    bl_description = "Export SB_Structure to godot/assets/models/Structure.glb"

    def execute(self, context):
        module = load_module("export_to_godot.py")
        obj = bpy.data.objects.get("SB_Structure")
        if obj is None:
            self.report({"ERROR"}, "SB_Structure not found")
            return {"CANCELLED"}
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        context.view_layer.objects.active = obj
        module.export_to_godot("Structure", use_selection=True)
        self.report({"INFO"}, "Structure.glb exported")
        return {"FINISHED"}


class SANDBOX_PT_panel(bpy.types.Panel):
    bl_label = "SANDBOX Pipeline"
    bl_idname = "SANDBOX_PT_panel"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "SANDBOX"

    def draw(self, context):
        layout = self.layout
        layout.label(text="Apartment")
        layout.operator("sandbox.build_apartment", icon="HOME")
        layout.operator("sandbox.detail_apartment", icon="MODIFIER")
        layout.separator()
        layout.label(text="Structures")
        layout.operator("sandbox.add_structure", icon="NODETREE")
        layout.operator("sandbox.export_structure", icon="EXPORT")
        layout.separator()
        layout.label(text="Godot")
        layout.operator("sandbox.export_godot", icon="EXPORT")
        layout.label(text="Then run godot_import.ps1", icon="INFO")


def register():
    bpy.utils.register_class(SANDBOX_OT_build)
    bpy.utils.register_class(SANDBOX_OT_detail)
    bpy.utils.register_class(SANDBOX_OT_structure)
    bpy.utils.register_class(SANDBOX_OT_export)
    bpy.utils.register_class(SANDBOX_OT_export_structure)
    bpy.utils.register_class(SANDBOX_PT_panel)


def unregister():
    bpy.utils.unregister_class(SANDBOX_PT_panel)
    bpy.utils.unregister_class(SANDBOX_OT_export_structure)
    bpy.utils.unregister_class(SANDBOX_OT_export)
    bpy.utils.unregister_class(SANDBOX_OT_structure)
    bpy.utils.unregister_class(SANDBOX_OT_detail)
    bpy.utils.unregister_class(SANDBOX_OT_build)


if __name__ == "__main__":
    register()
