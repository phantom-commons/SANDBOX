"""
Export Blender objects to a glTF 2.0 .glb inside the SANDBOX Godot project.

Works on Blender 3.2 and 4.x: exporter arguments are filtered against the
operator properties actually available in the running version.

Usage from Blender:
    import os, sys
    sys.path.append(os.path.dirname(__file__))
    from export_to_godot import export_to_godot, export_collection
    export_to_godot("Apartment", use_selection=False)
    export_collection("Apartment", bpy.data.collections["SANDBOX_Apartment"])

Conventions:
    - 1 Blender unit = 1 metre (Godot uses metres).
    - Apply scale/rotation before export (this script applies modifiers).
    - Principled BSDF materials are embedded in the GLB.
    - Mesh names ending in -col become Godot collision shapes on import.
"""

import os
import re

import bpy

GODOT_PROJECT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "godot"))
MODELS_SUBDIR = os.path.join("assets", "models")

EXPORT_OPTIONS = {
    "export_format": "GLB",
    "export_yup": True,
    "export_apply": True,
    "export_materials": "EXPORT",
    "export_texcoords": True,
    "export_normals": True,
    "export_tangents": False,
    "export_cameras": False,
    "export_lights": False,
    "export_animations": True,
    "export_skins": True,
    "export_morph": True,
    "export_draco_mesh_compression_enable": False,
}


def slug(name):
    name = re.sub(r"[^\w\- ]+", "", name, flags=re.UNICODE).strip()
    name = re.sub(r"\s+", "_", name)
    return name or "model"


def supported_kwargs(operator, kwargs):
    props = operator.get_rna_type().properties.keys()
    return {key: value for key, value in kwargs.items() if key in props}


def select_collection(collection):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in collection.all_objects:
        if obj.type in {"MESH", "ARMATURE", "EMPTY"}:
            obj.hide_set(False)
            obj.select_set(True)
    if collection.all_objects:
        bpy.context.view_layer.objects.active = collection.all_objects[0]


def export_to_godot(name, use_selection=True, collection=None, animations=True):
    if collection is not None:
        select_collection(collection)
        use_selection = True
    elif use_selection and not any(obj.select_get() for obj in bpy.context.scene.objects):
        print("[export_to_godot] No selection: exporting the whole scene.")
        use_selection = False

    out_dir = os.path.join(GODOT_PROJECT, MODELS_SUBDIR)
    os.makedirs(out_dir, exist_ok=True)
    filepath = os.path.join(out_dir, slug(name) + ".glb")

    options = dict(EXPORT_OPTIONS)
    options["use_selection"] = use_selection
    options["export_animations"] = animations
    options = supported_kwargs(bpy.ops.export_scene.gltf, options)
    bpy.ops.export_scene.gltf(filepath=filepath, **options)

    size = os.path.getsize(filepath)
    res_path = "res://" + os.path.relpath(filepath, GODOT_PROJECT).replace("\\", "/")
    print("[export_to_godot] Exported: %s (%d bytes)" % (filepath, size))
    print("[export_to_godot] In Godot: %s" % res_path)
    return filepath


def export_collection(name, collection, animations=True):
    return export_to_godot(name, use_selection=True, collection=collection, animations=animations)


if __name__ == "__main__":
    active = bpy.context.active_object
    export_to_godot(active.name if active else "scene_export", use_selection=True)
