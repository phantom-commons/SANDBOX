"""
bake_selftest.py (v2)  -  "?Funciona el bake en ESTE Blender? y, si no, ?que variante si?"
===========================================================================================

QUE ES
------
Un script de Blender (segundos de ejecucion) que prueba VARIAS formas de hornear sobre
una esfera de prueba y dice cual escribe pixeles y cual no. No usa el arbol ni mallas
pesadas. No escribe nada fuera de --out-dir (y casi nada: solo trabaja en memoria).

PARA QUE SIRVE
--------------
La v1 dio variacion 0 en los dos modos con una esfera trivial: el problema NO es la malla
del arbol, es la forma de hornear o el entorno. Esta version identifica cual:

  A_actual            el metodo de bake_asset.py (nodo de imagen suelto en el material)
  B_emision_cableada  como tools/bake_astronaut_detail.py (Tex -> Emission -> Output)
  C_sin_cage          selected-to-active con los argumentos minimos
  D_solo_escena       ajustes solo en scene.render.bake, operador con solo type=
  E_emit_un_objeto    SIN selected-to-active: hornear emision roja de un solo objeto
  F_diffuse_un_objeto SIN selected-to-active: hornear color difuso rojo

Si E y F tampoco escriben (imagen negra) -> ningun bake escribe en este entorno
(Cycles/Blender/GPU): no es culpa de bake_asset.py.
Si E/F si y A-D no -> el fallo esta en selected-to-active (alineacion, normales, cage).

COMO USARLO (desde SANDBOX)
---------------------------
  blender -b --factory-startup --python tools/bake_selftest.py

Pegar la linea  SELFTEST2_JSON  completa, sin resumir.
"""
import json
import os
import random
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bake_asset as B  # noqa: E402

try:
    import numpy as np
except ImportError:  # pragma: no cover
    np = None


def pixel_mean(img):
    """Color medio (R,G,B) de la imagen: negro puro = (0,0,0) = no se escribio nada."""
    if np is None:
        return None
    px = np.empty(len(img.pixels), dtype=np.float32)
    img.pixels.foreach_get(px)
    return [round(float(x), 3) for x in px.reshape(-1, 4)[:, :3].mean(axis=0)]


def fresh_scene():
    B.clear_scene()
    for im in list(bpy.data.images):
        bpy.data.images.remove(im)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 4
    sc.cycles.use_denoising = False
    return sc


def make_pair():
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=6, radius=1.0)
    high = bpy.context.active_object
    high.name = "HighPoly"
    random.seed(1)
    for v in high.data.vertices:
        v.co *= 1.0 + random.uniform(-0.04, 0.04)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1.0)
    low = bpy.context.active_object
    low.name = "LowPoly"
    B.ensure_uv(low)
    high.data.materials.clear()
    return high, low


def target_material(low, img, wired, color=None):
    """Material con un nodo de imagen ACTIVO. wired=True lo cablea a Emission (-> Output)."""
    mat = bpy.data.materials.new("BakeTarget")
    mat.use_nodes = True
    nt = mat.node_tree
    if wired:
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        em = nt.nodes.new("ShaderNodeEmission")
        if color:
            em.inputs["Color"].default_value = color
        nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    for n in nt.nodes:
        n.select = False
    tex.select = True
    nt.nodes.active = tex
    low.data.materials.clear()
    low.data.materials.append(mat)


def select_pair(high, low):
    bpy.ops.object.select_all(action="DESELECT")
    high.select_set(True)
    low.select_set(True)
    bpy.context.view_layer.objects.active = low


def run(name, wired, kwargs, single=False, color=None, scene_only=False):
    try:
        sc = fresh_scene()
        high, low = make_pair()
        img = bpy.data.images.new("T", 128, 128, alpha=False, float_buffer=False)
        target_material(low, img, wired, color)
        if single:
            bpy.ops.object.select_all(action="DESELECT")
            low.select_set(True)
            bpy.context.view_layer.objects.active = low
        else:
            select_pair(high, low)
        if scene_only:
            b = sc.render.bake
            b.use_selected_to_active = True
            b.cage_extrusion = 0.1
            b.margin = 4
            b.normal_space = "TANGENT"
            b.target = "IMAGE_TEXTURES"
        res = bpy.ops.object.bake(**kwargs)
        return {"operador": sorted(res), "variacion": B.image_variation(img),
                "pixeles_con_dato": B.image_hits(img), "color_medio": pixel_mean(img)}
    except Exception as exc:  # noqa: BLE001
        return {"error": f"{type(exc).__name__}: {exc}"[:300]}


def main():
    base = dict(type="NORMAL", use_selected_to_active=True, cage_extrusion=0.1, margin=4,
                use_clear=True, target="IMAGE_TEXTURES", normal_space="TANGENT")
    out = {
        "blender": bpy.app.version_string,
        "motor_cycles_disponible": "CYCLES" in [e.bl_idname for e in
                                                 bpy.types.RenderEngine.__subclasses__()
                                                 if hasattr(e, "bl_idname")],
        "addons": sorted(k for k in bpy.context.preferences.addons.keys() if "cycles" in k),
    }
    out["A_actual"] = run("A", False, dict(base))
    out["B_emision_cableada"] = run("B", True, dict(base))
    out["C_sin_cage"] = run("C", False, dict(type="NORMAL", use_selected_to_active=True,
                                              target="IMAGE_TEXTURES"))
    out["D_solo_escena"] = run("D", False, dict(type="NORMAL"), scene_only=True)
    out["E_emit_un_objeto"] = run("E", True, dict(type="EMIT", margin=4, use_clear=True,
                                                   target="IMAGE_TEXTURES"),
                                  single=True, color=(1, 0, 0, 1))
    out["F_diffuse_un_objeto"] = run("F", False, dict(type="DIFFUSE", margin=4, use_clear=True,
                                                       target="IMAGE_TEXTURES",
                                                       pass_filter={"COLOR"}), single=True)
    out["ok"] = any((v.get("variacion") or 0) > 0.005 or
                    (v.get("color_medio") not in (None, [0.0, 0.0, 0.0]))
                    for k, v in out.items() if isinstance(v, dict) and k[0] in "ABCDEF")
    print("SELFTEST2_JSON " + json.dumps(out))


if __name__ == "__main__":
    main()
