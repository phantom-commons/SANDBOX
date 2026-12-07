"""
voxel_gate.py  -  Sonda: detalle fino "gateado" por cercania a la masa gruesa.

QUE ES
------
Diagnostico de Blender (no es el metodo de produccion ni toca bake_asset.py).
Idea probada aqui (la propuesta octree/votos de la nota del Vault va despues):

  C = voxel remesh grueso directo desde la alta limpia  (masa + tronco, tipo v12)
  H = voxel remesh fino desde la alta limpia ENGROSADA con Solidify (>= 2x voxel fino)
  gate: de H solo se quedan las caras cuya distancia a la superficie de C
        es <= gate_distancia (multiplo del voxel grueso). Lo demas es detalle
        flotante lejos de la masa y se descarta.
  resultado = C + detalle gateado, re-sellado con voxel remesh intermedio y
              limpieza de componentes < min_component_frac.

Por que re-sellar en vez de booleanas: unir mallas solapadas y re-sellar con
voxel evita las booleanas fragiles; el voxel remesh se queda con el volumen exterior.

Mide por variante: tris, componentes, % en la mayor y troncos (pieza que toca
la base y mide >= 30 % de la altura), igual que tools/bake_lowprobe.py.

USO (desde SANDBOX)
-------------------
  blender -b --factory-startup --python tools/voxel_gate.py -- --high <alta.glb>
  blender -b --factory-startup --python tools/voxel_gate.py -- --demo-sphere

Sin --out no escribe nada. Con --out <path.glb> exporta la variante gate=1.0.
Pegar la linea GATE_JSON completa.
"""
import argparse
import json
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bake_asset as B  # noqa: E402


def clean(obj):
    B.select_only(obj)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.remove_doubles(threshold=1e-5)
    bpy.ops.mesh.delete_loose()
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")


def dup(src, name):
    o = src.copy()
    o.data = src.data.copy()
    o.name = name
    bpy.context.collection.objects.link(o)
    return o


def drop(obj):
    mesh = obj.data
    bpy.data.objects.remove(obj, do_unlink=True)
    if mesh and mesh.users == 0:
        bpy.data.meshes.remove(mesh)


def mesh_from_faces(name, src, face_indexes):
    """Objeto nuevo (identidad: los objetos aqui tienen transform aplicado) con
    los vertices de src y solo las caras indicadas."""
    verts = [tuple(v.co) for v in src.data.vertices]
    faces = [list(src.data.polygons[i].vertices) for i in face_indexes]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    return ob


def components(obj):
    """[(n_tris, zmin, zmax, [face_indexes])] por componente (coords locales)."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    seen = set()
    out = []
    for f in bm.faces:
        if f.index in seen:
            continue
        stack, idxs = [f], []
        seen.add(f.index)
        n, zmin, zmax = 0, 1e18, -1e18
        while stack:
            cur = stack.pop()
            idxs.append(cur.index)
            n += len(cur.verts) - 2
            for v in cur.verts:
                zmin = min(zmin, v.co.z)
                zmax = max(zmax, v.co.z)
            for e in cur.edges:
                for nf in e.link_faces:
                    if nf.index not in seen:
                        seen.add(nf.index)
                        stack.append(nf)
        out.append((n, zmin, zmax, idxs))
    bm.free()
    return out


def report(obj, z0, height):
    comps = components(obj)
    tris = sum(c[0] for c in comps)
    big = max((c[0] for c in comps), default=0)
    trunk = [c for c in comps if c[1] <= z0 + 0.05 * height and (c[2] - c[1]) >= 0.30 * height]
    return {"tris": tris, "componentes": len(comps),
            "pct_mayor": round(100.0 * big / max(tris, 1), 1),
            "troncos": len(trunk), "tris_tronco": sum(c[0] for c in trunk)}


def drop_small(obj, frac):
    comps = components(obj)
    total = sum(c[0] for c in comps) or 1
    keep = [i for c in comps if c[0] >= frac * total for i in c[3]]
    if len(keep) == len(obj.data.polygons):
        return obj
    new = mesh_from_faces(obj.name + "_clean", obj, keep)
    new.location = obj.location
    drop(obj)
    return new


def demo_high():
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5, radius=1.0, location=(0, 0, 1.5))
    sph = bpy.context.active_object
    sph.name = "HighPoly"
    random.seed(7)
    for v in sph.data.vertices:
        v.co *= 1.0 + random.uniform(-0.07, 0.07)
    bpy.ops.mesh.primitive_cone_add(vertices=24, radius1=0.30, radius2=0.17, depth=1.7,
                                    location=(0, 0, 0.85))
    trunk = bpy.context.active_object
    trunk.name = "DemoTrunk"
    bpy.ops.object.select_all(action="DESELECT")
    sph.select_set(True)
    trunk.select_set(True)
    bpy.context.view_layer.objects.active = sph
    bpy.ops.object.join()
    B.select_only(sph)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return sph


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--high", default="", help="GLB crudo de alta (omitir si --demo-sphere)")
    ap.add_argument("--demo-sphere", action="store_true",
                    help="objeto de prueba sintetico en memoria (esfera+tronco)")
    ap.add_argument("--faces", type=int, default=12000)
    ap.add_argument("--voxel-coarse", type=float, default=0.0,
                    help="0 = diag*0.0177 (calibracion v12)")
    ap.add_argument("--fine-divisor", type=float, default=2.0)
    ap.add_argument("--solidify", type=float, default=0.0, help="0 = 2*voxel fino")
    ap.add_argument("--gate-distances", default="0.5,1,2",
                    help="multiplos del voxel grueso, separados por comas")
    ap.add_argument("--min-component-frac", type=float, default=0.005)
    ap.add_argument("--out", default="", help="si se da, exporta la variante gate=1.0 a ese .glb")
    a = ap.parse_args(argv)
    if not a.high and not a.demo_sphere:
        ap.error("--high o --demo-sphere es obligatorio")

    B.clear_scene()
    if a.demo_sphere:
        high = demo_high()
    else:
        high = B.merge_to_one_mesh(B.import_file(os.path.abspath(a.high)), "HighPoly")
    src = dup(high, "CleanSrc")
    clean(src)
    lo, hi = B.bounds(src)
    diag = (hi - lo).length
    z0, height = float(lo.z), float(hi.z - lo.z)
    coarse = a.voxel_coarse if a.voxel_coarse > 0 else diag * 0.0177
    fine = coarse / max(a.fine_divisor, 1.01)
    solidify = a.solidify if a.solidify > 0 else 2.0 * fine

    big_c = dup(src, "Coarse")
    B.voxel_remesh(big_c, coarse)
    area_c = sum(p.area for p in big_c.data.polygons)
    final_voxel = math.sqrt(2.0 * area_c / max(a.faces, 1))

    det = dup(src, "Detail")
    mod = det.modifiers.new("Solid", "SOLIDIFY")
    mod.thickness = solidify
    mod.offset = 0.0
    B.select_only(det)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    B.voxel_remesh(det, fine)

    dg = bpy.context.evaluated_depsgraph_get()
    tree = BVHTree.FromObject(big_c, dg)
    mw = det.matrix_world
    dists = []
    for p in det.data.polygons:
        c = mw @ p.center
        dists.append(tree.find_nearest(c)[3])

    out = {"fuente": "demo_sphere" if a.demo_sphere else os.path.basename(a.high),
           "alta_tris": B.tri_count(src), "diag": round(diag, 4), "altura": round(height, 4),
           "voxel_grueso": round(coarse, 5), "voxel_fino": round(fine, 5),
           "solidify": round(solidify, 5), "voxel_resellado": round(final_voxel, 5),
           "variantes": {}}

    for mult in [float(x) for x in a.gate_distances.split(",") if x.strip()]:
        gate = mult * coarse
        kept = [i for i, d in enumerate(dists) if d <= gate]
        detail = mesh_from_faces(f"DetailGate{mult:g}", det, kept)
        joined_src = dup(big_c, f"Joined{mult:g}")
        bpy.ops.object.select_all(action="DESELECT")
        joined_src.select_set(True)
        detail.select_set(True)
        bpy.context.view_layer.objects.active = joined_src
        bpy.ops.object.join()
        res = joined_src
        res.name = f"Gated{mult:g}"
        B.select_only(res)
        B.voxel_remesh(res, final_voxel)
        res = drop_small(res, a.min_component_frac)
        out["variantes"][f"gate_{mult:g}"] = report(res, z0, height)
        if a.out and abs(mult - 1.0) < 1e-9:
            bpy.ops.object.select_all(action="DESELECT")
            res.select_set(True)
            bpy.ops.export_scene.gltf(filepath=os.path.abspath(a.out), use_selection=True,
                                      export_format="GLB", export_apply=True)
        drop(res)  # detail quedo absorbido por el join, no existe ya

    print("GATE_JSON " + json.dumps(out))


if __name__ == "__main__":
    main()
