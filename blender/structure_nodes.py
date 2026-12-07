"""
Parametric structure generator for Blender 3.2 Geometry Nodes.

Creates a node group that turns a few inputs (width, depth, grid counts,
column size, height, slab thickness) into a column grid plus a roof slab.
The group is attached to a mesh object as a Geometry Nodes modifier, so it can
be tweaked live from the Modifier tab and exported to Godot as a GLB.

This module does NOT run anything on import; call create_structure_group().
"""

import bpy

GROUP_NAME = "SB_Structure_Frame"
OBJECT_NAME = "SB_Structure"
MATERIAL_NAME = "SB_Structure_Mat"


def _math(nodes, operation, location=(0, 0)):
    node = nodes.new("ShaderNodeMath")
    node.operation = operation
    node.location = location
    return node


def _combine(nodes, location=(0, 0)):
    node = nodes.new("ShaderNodeCombineXYZ")
    node.location = location
    return node


def _material():
    mat = bpy.data.materials.get(MATERIAL_NAME) or bpy.data.materials.new(MATERIAL_NAME)
    mat.diffuse_color = (0.62, 0.65, 0.70, 1.0)
    mat.use_nodes = True
    bsdf = next((node for node in mat.node_tree.nodes if node.type == "BSDF_PRINCIPLED"), None)
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = (0.62, 0.65, 0.70, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.75
    return mat


def create_structure_group(width=8.0, depth=8.0, cols_x=3, cols_y=3,
                           column=0.25, height=3.0, slab=0.2, material=None):
    old_object = bpy.data.objects.get(OBJECT_NAME)
    if old_object is not None:
        bpy.data.objects.remove(old_object, do_unlink=True)
    old_group = bpy.data.node_groups.get(GROUP_NAME)
    if old_group is not None:
        bpy.data.node_groups.remove(old_group)

    group = bpy.data.node_groups.new(GROUP_NAME, "GeometryNodeTree")

    def add_input(socket_type, name, value):
        socket = group.inputs.new(socket_type, name)
        socket.default_value = value
        return socket

    add_input("NodeSocketFloat", "Width X", width)
    add_input("NodeSocketFloat", "Depth Y", depth)
    add_input("NodeSocketInt", "Columns X", cols_x)
    add_input("NodeSocketInt", "Columns Y", cols_y)
    add_input("NodeSocketFloat", "Column Size", column)
    add_input("NodeSocketFloat", "Height", height)
    add_input("NodeSocketFloat", "Slab Thickness", slab)
    group.outputs.new("NodeSocketGeometry", "Geometry")

    nodes = group.nodes
    links = group.links
    group_input = nodes.new("NodeGroupInput")
    group_input.location = (-900, 100)
    group_output = nodes.new("NodeGroupOutput")
    group_output.location = (900, 100)

    mat = material or _material()

    # --- Column grid -------------------------------------------------------
    grid = nodes.new("GeometryNodeMeshGrid")
    grid.location = (-650, 300)
    links.new(group_input.outputs["Width X"], grid.inputs["Size X"])
    links.new(group_input.outputs["Depth Y"], grid.inputs["Size Y"])
    links.new(group_input.outputs["Columns X"], grid.inputs["Vertices X"])
    links.new(group_input.outputs["Columns Y"], grid.inputs["Vertices Y"])

    column_size = _combine(nodes, (-650, 40))
    links.new(group_input.outputs["Column Size"], column_size.inputs["X"])
    links.new(group_input.outputs["Column Size"], column_size.inputs["Y"])
    links.new(group_input.outputs["Height"], column_size.inputs["Z"])

    column_cube = nodes.new("GeometryNodeMeshCube")
    column_cube.location = (-420, 40)
    links.new(column_size.outputs["Vector"], column_cube.inputs["Size"])

    half_height = _math(nodes, "DIVIDE", (-650, -180))
    links.new(group_input.outputs["Height"], half_height.inputs[0])
    half_height.inputs[1].default_value = 2.0

    column_offset = _combine(nodes, (-420, -180))
    links.new(half_height.outputs[0], column_offset.inputs["Z"])

    column_transform = nodes.new("GeometryNodeTransform")
    column_transform.location = (-200, 40)
    links.new(column_cube.outputs["Mesh"], column_transform.inputs["Geometry"])
    links.new(column_offset.outputs["Vector"], column_transform.inputs["Translation"])

    instances = nodes.new("GeometryNodeInstanceOnPoints")
    instances.location = (0, 200)
    links.new(grid.outputs["Mesh"], instances.inputs["Points"])
    links.new(column_transform.outputs["Geometry"], instances.inputs["Instance"])

    realized = nodes.new("GeometryNodeRealizeInstances")
    realized.location = (200, 200)
    links.new(instances.outputs["Instances"], realized.inputs["Geometry"])

    # --- Roof slab ---------------------------------------------------------
    slab_size = _combine(nodes, (-420, -420))
    links.new(group_input.outputs["Width X"], slab_size.inputs["X"])
    links.new(group_input.outputs["Depth Y"], slab_size.inputs["Y"])
    links.new(group_input.outputs["Slab Thickness"], slab_size.inputs["Z"])

    slab_cube = nodes.new("GeometryNodeMeshCube")
    slab_cube.location = (-200, -420)
    links.new(slab_size.outputs["Vector"], slab_cube.inputs["Size"])

    half_slab = _math(nodes, "DIVIDE", (-420, -650))
    links.new(group_input.outputs["Slab Thickness"], half_slab.inputs[0])
    half_slab.inputs[1].default_value = 2.0

    slab_height = _math(nodes, "ADD", (-200, -650))
    links.new(half_height.outputs[0], slab_height.inputs[0])
    links.new(half_slab.outputs[0], slab_height.inputs[1])

    slab_offset = _combine(nodes, (0, -650))
    links.new(slab_height.outputs[0], slab_offset.inputs["Z"])

    slab_transform = nodes.new("GeometryNodeTransform")
    slab_transform.location = (200, -420)
    links.new(slab_cube.outputs["Mesh"], slab_transform.inputs["Geometry"])
    links.new(slab_offset.outputs["Vector"], slab_transform.inputs["Translation"])

    join = nodes.new("GeometryNodeJoinGeometry")
    join.location = (450, 100)
    links.new(realized.outputs["Geometry"], join.inputs["Geometry"])
    links.new(slab_transform.outputs["Geometry"], join.inputs["Geometry"])

    # Material is stored on the node itself: interface sockets of type Material
    # have a read-only default_value in Blender 3.2.
    set_material = nodes.new("GeometryNodeSetMaterial")
    set_material.location = (650, 100)
    set_material.inputs["Material"].default_value = mat
    links.new(join.outputs["Geometry"], set_material.inputs["Geometry"])
    links.new(set_material.outputs["Geometry"], group_output.inputs["Geometry"])

    mesh = bpy.data.meshes.new(OBJECT_NAME + "_Mesh")
    obj = bpy.data.objects.new(OBJECT_NAME, mesh)
    bpy.context.scene.collection.objects.link(obj)
    modifier = obj.modifiers.new("Parametric Structure", "NODES")
    modifier.node_group = group

    print("[Sandbox] Created node group '%s' with %d nodes on object '%s'." %
          (GROUP_NAME, len(nodes), OBJECT_NAME))
    return group, obj
