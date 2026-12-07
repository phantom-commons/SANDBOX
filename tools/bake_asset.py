"""
bake_asset.py  -  "Pasar el detalle de una malla pesada a texturas de una malla ligera"
=====================================================================================

QUE ES
------
Un script de Blender (se ejecuta en segundo plano, sin abrir la ventana) que toma
dos versiones del MISMO objeto:

    ALTA  (high)  muchos triangulos, mucho detalle  (ej: la salida cruda de TRELLIS,
                  1-3 millones de triangulos, 30-300 MB)
    BAJA  (low)   pocos triangulos, UV limpio       (ej: 10-30 mil triangulos, 1-3 MB)

y "hornea" (bake) el detalle de la ALTA en imagenes que se pegan a la BAJA:

    <nombre>_Normal.png   relieve fino (grabados, bordes, abolladuras)  <- el importante
    <nombre>_AO.png       sombras de contacto en rincones               (opcional)
    <nombre>_Albedo.png   color de la malla alta, si tiene color        (opcional)

Luego arma un material en la malla baja con esas imagenes y exporta un .glb listo
para Godot.

PARA QUE SIRVE
--------------
Para que un objeto pese MB (o KB) y aun asi se vea detallado. La silueta la da la
malla baja; el relieve lo simula el normal map. Es el truco estandar de los juegos.

Casos tipicos en este proyecto:
  * TRELLIS saco 1.5M de triangulos  -> baja a 15k triangulos conservando el detalle.
  * Copa/taza de oro: poca geometria + normal map para el grabado + material metalico
    (usa --base-color / --metallic / --roughness).

QUE NO HACE (limites importantes)
---------------------------------
  * El normal map SIMULA relieve, no cambia la silueta. En el borde del objeto se
    sigue viendo la forma de la malla baja.
  * No arregla una malla alta rota. Si la alta es "sopa de triangulos" (muchas piezas
    sueltas, sin conexion), el modo automatico (--faces) la sella primero con voxel
    remesh, pero el resultado puede perder detalle muy fino.
  * No hace texturas "pintadas" a partir de un prompt; eso se hace en el paso del
    concepto/imagen. Aqui solo se transfiere lo que ya existe en la malla alta.
  * AVISO: escrito sin poder ejecutarlo contra Blender 5.3 (no hay Blender donde se
    escribio). Probar primero con un objeto pequeno y revisar BAKE_JSON (abajo).

DOS FORMAS DE USARLO
--------------------
A) Tienes ya la malla baja (por ejemplo la de tools/retopo_asset.py):

   blender -b --factory-startup --python tools/bake_asset.py -- ^
       --high  blender/imports/Taza_raw.glb ^
       --low   blender/imports/Taza_retopo.glb ^
       --name  Taza --out-dir assets/Taza/working --size 1024

B) Solo tienes la alta; el script crea la baja solo (limpia, sella, quadriflow, UV):

   blender -b --factory-startup --python tools/bake_asset.py -- ^
       --high  blender/imports/Taza_raw.glb ^
       --faces 15000 ^
       --name  Taza --out-dir assets/Taza/working --size 1024

Ejemplo "copa de oro" (material metalico):

   ... --base-color 1.0,0.766,0.336 --metallic 1.0 --roughness 0.3

Estilo pixel/barato (lo que dijiste que te gusta):  --size 256  (o 128).

QUE IMPRIME AL FINAL
--------------------
Una linea  BAKE_JSON {...}  con triangulos, MB del glb, imagenes generadas y
"normal_variation". Si normal_variation es casi 0, el bake salio plano (fallo):
la alta y la baja no estan alineadas, o --cage es muy pequeno. Ver "SI SALE MAL".

SI SALE MAL
-----------
  * Normal plano o manchas negras: sube --cage (por defecto 0.02 = 2% del tamano).
  * Costuras/lineas en el borde de las islas UV: sube --margin.
  * Picos o agujeros en la baja: revisa con las vistas de QA; si la baja salio de
    decimacion (aviso "uso decimacion"), prueba tools/retopo_asset.py.
  * "FALLO: la malla baja tiene N triangulos": quadriflow no funciono y la decimacion
    tampoco redujo; baja --voxel o sube --faces y revisa el log.
  * Detalle "invertido" (hundido en vez de saliente): el normal map debe ser
    estilo OpenGL (Y+). Blender y Godot usan ese estilo, asi que no se voltea nada;
    si algo se ve invertido en otro motor, es ese el ajuste.
"""

import argparse
import json
import math
import os
import sys

import bpy
from mathutils import Vector

try:  # numpy viene incluido con Blender; solo se usa para el chequeo de calidad
    import numpy as np
except ImportError:  # pragma: no cover
    np = None


def log(*a):
    print("[bake_asset]", *a, flush=True)


# --------------------------------------------------------------------------- #
# Argumentos
# --------------------------------------------------------------------------- #
def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    p = argparse.ArgumentParser(description="Hornea detalle de malla alta a malla baja.")
    p.add_argument("--high", required=True, help="Malla de alto detalle (.glb/.obj/.ply/.fbx/.stl)")
    p.add_argument("--low", default=None,
                   help="Malla baja ya hecha. Si no se da, se genera con --faces.")
    p.add_argument("--faces", type=int, default=15000,
                   help="(modo automatico) triangulos aproximados de la malla baja")
    p.add_argument("--voxel", type=float, default=0.0,
                   help="(modo automatico) tamano de voxel para sellar la malla; 0 = automatico")
    p.add_argument("--name", required=True, help="Nombre del asset (prefijo de los archivos)")
    p.add_argument("--out-dir", required=True, help="Carpeta de salida")
    p.add_argument("--size", type=int, default=1024,
                   help="Resolucion de cada imagen (256/512/1024/2048). Menos = mas ligero")
    p.add_argument("--maps", default="normal",
                   help="Que hornear, separado por comas: normal,ao,albedo. "
                        "'none' = no hornear: sin UV ni imagenes, glb lo mas ligero posible")
    p.add_argument("--cage", type=float, default=0.02,
                   help="Distancia del rayo, como fraccion del tamano del objeto (0.02 = 2%%)")
    p.add_argument("--max-ray", type=float, default=0.0,
                   help="Limite de distancia del rayo de bake, como fraccion del tamano "
                        "del objeto (0.02 = 2%%). 0 = sin limite (comportamiento previo)")
    p.add_argument("--margin", type=int, default=16,
                   help="Pixeles de sangrado alrededor de las islas UV")
    p.add_argument("--samples", type=int, default=16,
                   help="Muestras de Cycles para AO/albedo (el normal casi no las necesita)")
    p.add_argument("--target-size", type=float, default=0.0,
                   help="Si > 0, escala el objeto para que su lado mayor mida esto (metros)")
    # Material final de la malla baja
    p.add_argument("--base-color", default="",
                   help="Color base 'r,g,b' (0-1). Se ignora si se hornea albedo")
    p.add_argument("--metallic", type=float, default=0.0)
    p.add_argument("--roughness", type=float, default=0.5)
    p.add_argument("--save-blend", action="store_true", help="Guardar tambien un .blend")
    p.add_argument("--keep-high", action="store_true", help="Conservar la malla alta en el .blend")
    return p.parse_args(argv)


# --------------------------------------------------------------------------- #
# Utilidades de escena
# --------------------------------------------------------------------------- #
def select_only(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def clear_scene():
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)


def import_file(path):
    """Importa un archivo de malla y devuelve los objetos nuevos."""
    before = set(bpy.data.objects)
    ext = os.path.splitext(path)[1].lower()
    if ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=path)
    elif ext == ".obj":
        if hasattr(bpy.ops.wm, "obj_import"):
            bpy.ops.wm.obj_import(filepath=path)
        else:
            bpy.ops.import_scene.obj(filepath=path)
    elif ext == ".ply":
        if hasattr(bpy.ops.wm, "ply_import"):
            bpy.ops.wm.ply_import(filepath=path)
        else:
            bpy.ops.import_mesh.ply(filepath=path)
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=path)
    elif ext == ".stl":
        if hasattr(bpy.ops.wm, "stl_import"):
            bpy.ops.wm.stl_import(filepath=path)
        else:
            bpy.ops.import_mesh.stl(filepath=path)
    else:
        raise SystemExit(f"Formato no soportado: {ext} ({path})")
    return [o for o in bpy.data.objects if o not in before]


def merge_to_one_mesh(objects, name):
    """Quita jerarquias vacias de glTF, aplica transformaciones y une todo en 1 malla."""
    meshes = [o for o in objects if o.type == "MESH"]
    if not meshes:
        raise SystemExit("El archivo no contiene ninguna malla")
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    for o in [o for o in objects if o.type != "MESH"]:
        bpy.data.objects.remove(o, do_unlink=True)
    select_only(meshes[0])
    for o in meshes:
        o.select_set(True)
    if len(meshes) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    obj.name = name
    return obj


def bounds(obj):
    pts = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


def tri_count(obj):
    return sum(max(len(p.vertices) - 2, 0) for p in obj.data.polygons)


def match_to_reference(obj, ref):
    """Escala y mueve `obj` para que su caja envolvente coincida con la de `ref`.

    POR QUE: al hornear, alta y baja tienen que ocupar EXACTAMENTE el mismo lugar.
    Si la baja viene de retopo_asset.py (que la escala a 1 m y mueve el origen), la
    alta cruda no coincide; esto las alinea por su caja envolvente.
    """
    lo, hi = bounds(obj)
    rlo, rhi = bounds(ref)
    dims, rdims = hi - lo, rhi - rlo
    factor = max(rdims) / max(max(dims), 1e-9)
    select_only(obj)
    obj.scale = (factor, factor, factor)
    bpy.context.view_layer.update()
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    lo, hi = bounds(obj)
    delta = ((rlo + rhi) - (lo + hi)) / 2.0
    obj.location += delta
    bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)
    log(f"alta alineada a la baja (factor de escala {factor:.5f})")


def rescale_both(objs, target):
    """Escala todos los objetos juntos para que el lado mayor mida `target` metros."""
    lo, hi = bounds(objs[0])
    factor = target / max(max(hi - lo), 1e-9)
    for o in objs:
        select_only(o)
        o.scale = (factor, factor, factor)
        bpy.context.view_layer.update()
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)


# --------------------------------------------------------------------------- #
# Modo automatico: crear la malla baja a partir de la alta
# --------------------------------------------------------------------------- #
def voxel_remesh(obj, size):
    """Re-sella la malla con voxel remesh del tamano dado (mas grande = menos triangulos)."""
    mod = obj.modifiers.new("VoxelRemesh", "REMESH")
    mod.mode = "VOXEL"
    mod.voxel_size = size
    mod.use_smooth_shade = True
    select_only(obj)
    bpy.ops.object.modifier_apply(modifier=mod.name)


def voxel_to_target(obj, target_tris, max_iter=4):
    """Baja a ~target_tris re-sellando con voxels cada vez mas gruesos.

    POR QUE: la decimacion por colapso (Decimate) se atasco en 4 corridas reales con
    mallas crudas de ~8M triangulos (quedo en 66k-124k sin bajar mas). El voxel remesh
    no depende de la topologia de entrada, asi que el numero de triangulos es predecible:
    triangulos ~ 2 * area / voxel^2. Se ajusta el voxel hasta quedar cerca del objetivo.
    La malla resultante es mas "blanda" (pierde piezas finas); el detalle fino lo
    recupera el bake de normales desde la malla alta original.
    """
    size = None
    for _ in range(max_iter):
        cur = tri_count(obj)
        if cur <= target_tris * 1.15:
            break
        if size is None:
            area = sum(p.area for p in obj.data.polygons)
            size = math.sqrt(2.0 * area / float(target_tris))
        else:
            size *= math.sqrt(cur / float(target_tris))
        voxel_remesh(obj, size)
        log(f"voxel adaptativo {size:.5f}: {cur} -> {tri_count(obj)} triangulos")
    return tri_count(obj)


def decimate_to(obj, target_tris, max_passes=8):
    """Baja la malla a ~target_tris colapsando aristas, en pasos de como maximo 65%.

    Pasos pequenos evitan que partes finas (asas, bordes) se estiren en "aletas".
    Se detiene si un paso ya no reduce nada (atasco) para no quedarse en bucle.
    """
    current = tri_count(obj)
    for _ in range(max_passes):
        if current <= target_tris * 1.05:
            break
        mod = obj.modifiers.new("Decimate", "DECIMATE")
        mod.decimate_type = "COLLAPSE"
        mod.ratio = max(target_tris / float(current), 0.35)
        mod.use_collapse_triangulate = True
        select_only(obj)
        bpy.ops.object.modifier_apply(modifier=mod.name)
        new = tri_count(obj)
        log(f"decimacion: {current} -> {new} triangulos")
        if new >= current * 0.98:
            log("AVISO la decimacion se atasco")
            break
        current = new
    return current


def uv_coverage(obj):
    """Fraccion del cuadrado UV (0-1) que ocupan las caras. ~0 = UV inservible.

    Un UV sano de smart_project ronda 0.3-0.7. Con islas diminutas (el fallo que dejo
    la taza con 66k tris) da <0.01 y el bake sale vacio.
    """
    layer = obj.data.uv_layers.active
    if layer is None:
        return 0.0
    uv = layer.data
    total = 0.0
    for poly in obj.data.polygons:
        pts = [uv[i].uv for i in poly.loop_indices]
        area = 0.0
        for k in range(len(pts)):
            x1, y1 = pts[k]
            x2, y2 = pts[(k + 1) % len(pts)]
            area += x1 * y2 - x2 * y1
        total += abs(area) / 2.0
    return total


def make_low_from_high(high, faces, voxel):
    """Duplica la alta y la convierte en una malla baja limpia con UV.

    Cadena: limpiar -> sellar con voxel remesh -> quadriflow -> (UV despues).
    Es la misma idea que tools/retopo_asset.py. NO se usa decimacion como metodo
    principal: en este proyecto el decimador dejo picos y "sopa de triangulos".
    """
    low = high.copy()
    low.data = high.data.copy()
    low.name = "LowPoly"
    bpy.context.collection.objects.link(low)

    # 1) limpiar: soldar duplicados, quitar piezas sueltas, normales hacia afuera
    select_only(low)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.remove_doubles(threshold=1e-5)
    bpy.ops.mesh.delete_loose()
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")

    # 2) sellar DIRECTO desde la alta limpia, con un voxel que da ~faces triangulos.
    # POR QUE (medido con tools/bake_lowprobe.py en el Tree): pasar primero por un voxel
    # fino (diag/300 -> 245k tris) crea una CASCARA mas fina que el voxel siguiente; al
    # re-sellarla con un voxel mas grueso se rompe en miles de laminas (8329 componentes,
    # sin tronco). Sellar directo desde la alta con el voxel final da una sola superficie
    # solida (27 componentes, 90 % en la mayor, con tronco). Idea: la "piel" debe ser mas
    # gruesa que la rejilla que la muestrea.
    # Si el usuario fija --voxel, se usa tal cual (un solo intento).
    lo, hi = bounds(low)
    diag = (hi - lo).length
    fixed = voxel > 0
    size = voxel if fixed else diag * 0.0177      # punto de partida; luego se ajusta
    src = low
    best, best_err = None, None
    for attempt in range(1 if fixed else 4):
        cand = src.copy()
        cand.data = src.data.copy()
        cand.name = "LowCand"
        bpy.context.collection.objects.link(cand)
        voxel_remesh(cand, size)
        t = tri_count(cand)
        log(f"voxel remesh directo {size:.5f} -> {t} triangulos (objetivo {faces})")
        err = abs(math.log(max(t, 1) / float(max(faces, 1)))) if faces else 0.0
        if best is None or err < best_err:
            if best is not None:
                mesh_old = best.data
                bpy.data.objects.remove(best, do_unlink=True)
                bpy.data.meshes.remove(mesh_old)
            best, best_err = cand, err
        else:
            mesh_old = cand.data
            bpy.data.objects.remove(cand, do_unlink=True)
            bpy.data.meshes.remove(mesh_old)
        if fixed or not faces or (faces * 0.8 <= t <= faces * 1.15):
            break
        size *= math.sqrt(t / float(faces))       # triangulos ~ 1 / voxel^2
    mesh_src = src.data
    bpy.data.objects.remove(src, do_unlink=True)
    bpy.data.meshes.remove(mesh_src)
    low = best
    low.name = "LowPoly"
    select_only(low)

    # 3) quadriflow: baja a ~faces triangulos (QuadriFlow cuenta cuadrados: 1 quad = 2 tris,
    # por eso se le pide faces//2) con topologia ordenada.
    # OJO: QuadriFlow NO lanza excepcion cuando falla (solo imprime un aviso y devuelve
    # {'CANCELLED'}), asi que hay que mirar el resultado y el numero de triangulos.
    before = tri_count(low)
    ok_q = False
    try:
        select_only(low)
        try:
            res = bpy.ops.object.quadriflow_remesh(target_faces=max(faces // 2, 100), use_preserve_sharp=True,
                                                   use_preserve_boundary=True)
        except TypeError:
            res = bpy.ops.object.quadriflow_remesh(target_faces=max(faces // 2, 100))
        ok_q = ("FINISHED" in res) and tri_count(low) <= faces * 1.5
    except RuntimeError as exc:
        log(f"quadriflow lanzo error: {exc}")
    if not ok_q:
        # Plan B: voxel adaptativo (predecible) y, solo si hace falta, decimacion por
        # colapso. La malla todavia no tiene UV en este punto.
        log(f"AVISO quadriflow no funciono (quedaron {tri_count(low)} de {before}); "
            "uso voxel adaptativo")
        voxel_to_target(low, faces)
        if tri_count(low) > faces * 1.15:
            log("voxel adaptativo no llego; pruebo decimacion por colapso")
            decimate_to(low, faces)
        low["used_decimate_fallback"] = True
    fix_normals(low)
    log(f"malla baja: {tri_count(low)} triangulos")
    return low


def ensure_uv(low):
    """El bake necesita UV sin solapes y con cobertura razonable.

    Si no hay UV, se crea. Si hay pero estan fragmentados (cobertura < 0.10), se
    descartan y se rehacen. Devuelve un texto con lo que paso, o "" si no toco nada.
    """
    note = ""
    if low.data.uv_layers:
        cov = uv_coverage(low)
        if cov >= 0.10:
            return ""
        while low.data.uv_layers:
            low.data.uv_layers.remove(low.data.uv_layers[0])
        note = f"el UV existente estaba fragmentado (cobertura {cov:.4f}); se rehizo. "
    # smart_project parte la malla en islas segun un angulo. En superficies irregulares
    # (voxel remesh, TRELLIS) sale CIENTOS o MILES de islas, y como cada una necesita
    # su margen, el empaquetado las encoge hasta cubrir <1 % de la textura (medido: 3545
    # islas -> cobertura 0.006 en el arbol). Por eso se prueba con angulos mayores
    # (menos islas) y margenes pequenos, y se empaqueta de nuevo para llenar el cuadrado.
    attempts = [(1.15192, 0.004), (1.39626, 0.002), (1.55334, 0.001)]  # (rad, margen UV)
    cov = 0.0
    for angle, margin in attempts:
        while low.data.uv_layers:
            low.data.uv_layers.remove(low.data.uv_layers[0])
        select_only(low)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        try:
            bpy.ops.uv.smart_project(angle_limit=angle, island_margin=margin,
                                     scale_to_bounds=True)
        except TypeError:
            bpy.ops.uv.smart_project(angle_limit=angle, island_margin=margin)
        try:
            bpy.ops.uv.pack_islands(rotate=True, margin=margin)
        except (TypeError, RuntimeError):
            pass
        bpy.ops.object.mode_set(mode="OBJECT")
        cov = uv_coverage(low)
        log(f"UV smart_project angulo {angle:.2f} margen {margin}: cobertura {cov:.3f}")
        if cov >= 0.10:
            break
    if cov < 0.10:
        return note + f"FALLO: UV con cobertura muy baja ({cov:.4f}) tras 3 intentos"
    return note + f"UV creado con smart_project (cobertura {cov:.3f})"


# --------------------------------------------------------------------------- #
# Bake
# --------------------------------------------------------------------------- #
_BAKE_CFG = {"cage": 0.0, "margin": 16, "max_ray": 0.0}
_TEX_SIZE = {"v": 1024}


def configure_bake(cage_dist, margin, max_ray_dist=0.0):
    """Ajustes de bake comunes.

    Se guardan en la escena Y se pasan explicitamente al operador en bake_map().
    Esto ultimo es CLAVE: en 4 corridas el bake salio plano sin que el cage influyera,
    lo que indica que "selected to active" NO se aplicaba (Blender horneaba la baja
    contra si misma = normal plano). Los scripts del astronauta que si funcionaron
    pasaban estos argumentos al operador.
    """
    _BAKE_CFG["cage"] = cage_dist
    _BAKE_CFG["margin"] = margin
    _BAKE_CFG["max_ray"] = max_ray_dist
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    bake = scene.render.bake
    for attr, val in (
        ("use_selected_to_active", True),   # alta seleccionada -> baja activa
        ("cage_extrusion", cage_dist),       # cuanto "se infla" la baja para lanzar rayos
        ("max_ray_distance", max_ray_dist),  # 0 = sin limite extra
        ("margin", margin),
        ("normal_space", "TANGENT"),         # tangente: sirve si el objeto se deforma/rota
        ("target", "IMAGE_TEXTURES"),
        ("use_clear", True),
    ):
        try:
            setattr(bake, attr, val)
        except (AttributeError, TypeError):
            log(f"ajuste de bake '{attr}' no disponible en esta version de Blender")


def make_bake_material(low):
    """Material temporal en la baja con un nodo de imagen ACTIVO (Blender hornea ahi)."""
    mat = bpy.data.materials.new("BakeTarget")
    mat.use_nodes = True
    nt = mat.node_tree
    tex = nt.nodes.new("ShaderNodeTexImage")
    low.data.materials.clear()
    low.data.materials.append(mat)
    return mat, tex


def bake_map(low, high, tex_node, kind, size, samples, path, mode="internal"):
    """Hornea un mapa (normal / ao / albedo) y lo guarda como PNG. Devuelve la imagen.

    mode="internal": Blender hornea en la imagen en memoria y luego la guardamos.
    mode="external": Blender escribe el PNG el mismo (save_mode EXTERNAL, filepath, width,
    height), como hacia tools/bake_astronaut_textures.py; despues se RELEE ese archivo.
    En 5 corridas el PNG salio negro (ni siquiera el color de fondo del normal), asi que
    la imagen en memoria no recibia el bake: se prueban ambos modos.
    """
    # Un PNG viejo en `path` (p. ej. de otro tamano) seria releido como si fuera el nuevo
    # en modo external: se borra antes de hornear.
    if os.path.exists(path):
        try:
            os.remove(path)
        except OSError:
            pass
    img = bpy.data.images.new(f"Bake_{kind}", size, size, alpha=False, float_buffer=False)
    tex_node.image = img
    nt = tex_node.id_data
    for n in nt.nodes:
        n.select = False
    tex_node.select = True
    nt.nodes.active = tex_node

    scene = bpy.context.scene
    bake = scene.render.bake
    if kind == "normal":
        bake_type, colorspace = "NORMAL", "Non-Color"
        scene.cycles.samples = max(samples, 4)  # el selftest que funciona usa 4
    elif kind == "ao":
        bake_type, colorspace = "AO", "Non-Color"
        scene.cycles.samples = max(samples, 16)
    elif kind == "albedo":
        bake_type, colorspace = "DIFFUSE", "sRGB"
        scene.cycles.samples = max(samples, 8)
        # solo el color: sin luz directa ni indirecta
        for attr, val in (("use_pass_direct", False), ("use_pass_indirect", False),
                          ("use_pass_color", True)):
            try:
                setattr(bake, attr, val)
            except (AttributeError, TypeError):
                pass
    else:
        raise SystemExit(f"Mapa desconocido: {kind}")
    scene.cycles.use_denoising = False
    # IMPORTANTE (causa probable de TODOS los bakes negros): el espacio de color se fija
    # ANTES de hornear. Cambiarlo DESPUES en una imagen generada hace que Blender regenere
    # el buffer -> vuelve a negro y se pierde lo horneado. El selftest que funcionaba no lo
    # tocaba tras el bake; bake_asset.py si.
    img.colorspace_settings.name = colorspace

    bpy.ops.object.select_all(action="DESELECT")
    high.select_set(True)
    low.select_set(True)
    bpy.context.view_layer.objects.active = low  # la ACTIVA es la que recibe el bake
    kwargs = dict(
        type=bake_type,
        use_selected_to_active=True,       # alta (seleccionada) -> baja (activa)
        cage_extrusion=_BAKE_CFG["cage"],
        max_ray_distance=_BAKE_CFG.get("max_ray", 0.0),
        margin=_BAKE_CFG["margin"],
        use_clear=True,
        target="IMAGE_TEXTURES",
    )
    if bake_type == "NORMAL":
        kwargs["normal_space"] = "TANGENT"
    if bake_type == "DIFFUSE":
        kwargs["pass_filter"] = {"COLOR"}
    if mode == "external":
        kwargs.update(save_mode="EXTERNAL", filepath=path, width=size, height=size)
    # Si esta version de Blender no acepta algun argumento, se va quitando el menos
    # importante hasta que el operador lo admita (use_selected_to_active nunca se quita).
    droppable = ["pass_filter", "target", "use_clear", "normal_space", "margin",
                 "max_ray_distance", "cage_extrusion"]
    while True:
        try:
            bpy.ops.object.bake(**kwargs)
            break
        except TypeError as exc:
            if not droppable:
                raise
            gone = droppable.pop(0)
            kwargs.pop(gone, None)
            log(f"bake: argumento '{gone}' no aceptado ({exc}); reintento sin el")
    log(f"bake {bake_type} ({mode}): argumentos usados {sorted(kwargs)}")

    if mode == "external" and os.path.exists(path):
        img = bpy.data.images.load(path, check_existing=False)  # lo que Blender escribio
        img.colorspace_settings.name = colorspace
        log(f"horneado {kind} (externo): {path}")
        return img

    # (el colorspace ya se fijo antes del bake; NO volver a tocarlo aqui)
    px_hits = image_hits(img)  # se mide ANTES de guardar, por si el guardado recarga
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    log(f"horneado {kind}: {path} (pixeles con dato antes de guardar: {px_hits})")
    return img


def diag_pair(low, high, cage):
    """DIAGNOSTICO antes de hornear: ?estan alta y baja alineadas y visibles?

    Imprime una linea DIAG_JSON con cajas envolventes, escala, visibilidad y, sobre todo,
    cuantos rayos desde la baja (centro de cada cara, hacia dentro y hacia fuera, hasta
    `cage` x 4) ALCANZAN la malla alta. Si hits ~ 0 los objetos no coinciden en el espacio
    (el bake no puede escribir nada) y el problema es de alineacion, no del bake.
    """
    import random
    from mathutils.bvhtree import BVHTree
    out = {}
    for o in (low, high):
        lo_, hi_ = bounds(o)
        out[o.name] = {"min": [round(x, 4) for x in lo_], "max": [round(x, 4) for x in hi_],
                       "loc": [round(x, 4) for x in o.location],
                       "scale": [round(x, 4) for x in o.scale],
                       "verts": len(o.data.vertices),
                       "oculto_vista": o.hide_get(), "oculto_render": o.hide_render,
                       "visible": o.visible_get()}
    try:
        dg = bpy.context.evaluated_depsgraph_get()
        tree = BVHTree.FromObject(high, dg)
        random.seed(3)
        faces = random.sample(list(low.data.polygons), min(300, len(low.data.polygons)))
        mw = low.matrix_world
        nmat = mw.to_3x3()
        reach = max(cage * 4, 1e-4)
        hit_in = hit_out = 0
        for f in faces:
            c = mw @ f.center
            n = (nmat @ f.normal).normalized()
            if tree.ray_cast(c, -n, reach)[0] is not None:
                hit_in += 1
            if tree.ray_cast(c, n, reach)[0] is not None:
                hit_out += 1
        out["rayos_probados"] = len(faces)
        out["hits_hacia_dentro"] = hit_in
        out["hits_hacia_fuera"] = hit_out
        out["alcance"] = round(reach, 4)
    except Exception as exc:  # noqa: BLE001
        out["error_rayos"] = f"{type(exc).__name__}: {exc}"[:200]
    print("DIAG_JSON " + json.dumps(out))


def diag_uv_and_small_bakes(low, high):
    """DIAGNOSTICO 2: ?los UV caen dentro de 0..1? ?el bake funciona a 64 y 256 px?

    Los rayos SI alcanzan la alta (DIAG_JSON), asi que si aun asi no se escribe nada, las
    sospechas son: (a) UV fuera del cuadrado 0..1 o mal elegidos, (b) algo que depende del
    tamano de imagen. Imprime DIAG2_JSON. Los PNG de prueba van a la carpeta temporal.
    """
    import tempfile
    out = {}
    try:
        me = low.data
        out["uv_capas"] = [l.name for l in me.uv_layers]
        out["uv_activa"] = me.uv_layers.active.name if me.uv_layers.active else None
        if me.uv_layers.active and np is not None:
            uv = np.empty(len(me.loops) * 2, dtype=np.float32)
            me.uv_layers.active.data.foreach_get("uv", uv)
            uv = uv.reshape(-1, 2)
            out["uv_min"] = [round(float(x), 4) for x in uv.min(axis=0)]
            out["uv_max"] = [round(float(x), 4) for x in uv.max(axis=0)]
            out["uv_dentro_0_1"] = round(float(((uv >= 0) & (uv <= 1)).all(axis=1).mean()), 4)
        idx = [p.material_index for p in me.polygons]
        out["material_index_rango"] = [min(idx), max(idx)] if idx else None
    except Exception as exc:  # noqa: BLE001
        out["error_uv"] = f"{type(exc).__name__}: {exc}"[:200]
    tmp = tempfile.gettempdir()
    for size in (64, 256):
        try:
            _, tn = make_bake_material(low)
            img = bake_map(low, high, tn, "normal", size, 1,
                           os.path.join(tmp, f"diag_normal_{size}.png"), mode="internal")
            out[f"bake_{size}"] = {"variacion": round(image_variation(img), 4),
                                   "pixeles_con_dato": round(image_hits(img), 4)}
        except BaseException as exc:  # noqa: BLE001
            out[f"bake_{size}"] = {"error": f"{type(exc).__name__}: {exc}"[:200]}
    print("DIAG2_JSON " + json.dumps(out))


def fix_normals(obj):
    """Normales hacia afuera. Si la baja las tiene al reves, el bake sale vacio."""
    select_only(obj)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")


def image_hits(img):
    """Fraccion de pixeles con dato real (distintos del color de fondo).

    Sirve para distinguir "los rayos no tocaron la malla alta" (0 %) de
    "el relieve es muy suave" (hay pixeles pero casi iguales).
    """
    if np is None:
        return None
    px = np.empty(len(img.pixels), dtype=np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(-1, 4)[:, :3]
    bg = np.median(px, axis=0)
    return float((np.abs(px - bg).max(axis=1) > 0.002).mean())


def image_variation(img):
    """Desviacion tipica de los pixeles. ~0 = imagen plana = el bake probablemente fallo."""
    if np is None:
        return None
    px = np.empty(len(img.pixels), dtype=np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(-1, 4)[:, :3]
    return float(px.std(axis=0).mean())


# --------------------------------------------------------------------------- #
# Material final + exportacion
# --------------------------------------------------------------------------- #
def parse_color(text):
    if not text:
        return None
    parts = [float(x) for x in text.split(",")]
    if len(parts) != 3:
        raise SystemExit("--base-color debe ser 'r,g,b' con valores 0-1")
    return (*parts, 1.0)


def build_final_material(low, name, paths, args):
    """Material PBR definitivo: color/metal/rugosidad + normal map (+ AO si hay)."""
    mat = bpy.data.materials.new(f"{name}_Mat")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF") or nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = args.metallic
    bsdf.inputs["Roughness"].default_value = args.roughness
    color = parse_color(args.base_color)
    if color and "albedo" not in paths:
        bsdf.inputs["Base Color"].default_value = color

    def load(path, colorspace):
        # Se carga desde disco (no el buffer del bake) para que el exportador
        # incruste el PNG real en el .glb.
        img = bpy.data.images.load(path, check_existing=False)
        img.colorspace_settings.name = colorspace
        node = nt.nodes.new("ShaderNodeTexImage")
        node.image = img
        return node

    if "albedo" in paths:
        nt.links.new(load(paths["albedo"], "sRGB").outputs["Color"], bsdf.inputs["Base Color"])
    if "normal" in paths:
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.space = "TANGENT"
        nt.links.new(load(paths["normal"], "Non-Color").outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    if "ao" in paths:
        _link_ao_for_gltf(nt, load(paths["ao"], "Non-Color"))

    low.data.materials.clear()
    low.data.materials.append(mat)
    return mat


def _link_ao_for_gltf(nt, ao_node):
    """El exportador glTF lee la oclusion desde un grupo llamado 'glTF Material Output'.

    En glTF la AO es un canal aparte (no se mezcla con el color). Si esta parte falla
    en tu version de Blender, el normal y el resto siguen funcionando; solo se pierde AO.
    """
    try:
        group = bpy.data.node_groups.get("glTF Material Output")
        if group is None:
            group = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
            if hasattr(group, "interface"):  # Blender 4.x / 5.x
                group.interface.new_socket(name="Occlusion", in_out="INPUT",
                                           socket_type="NodeSocketFloat")
            else:  # Blender 3.x
                group.inputs.new("NodeSocketFloat", "Occlusion")
        node = nt.nodes.new("ShaderNodeGroup")
        node.node_tree = group
        nt.links.new(ao_node.outputs["Color"], node.inputs["Occlusion"])
    except Exception as exc:  # noqa: BLE001 - es opcional, nunca debe romper el bake
        log(f"AVISO no se pudo enlazar AO para glTF ({exc}); se omite la oclusion")


def export_glb(low, path, tangents=False):
    select_only(low)
    bpy.ops.export_scene.gltf(
        filepath=path,
        use_selection=True,
        export_format="GLB",
        export_apply=True,
        export_texcoords=True,
        export_normals=True,
        # Las tangentes pesan ~30 % del glb y solo hacen falta con normal map valido
        # (Godot puede calcularlas al importar si faltan).
        export_tangents=tangents,
        export_materials="EXPORT",
    )


# --------------------------------------------------------------------------- #
# Principal
# --------------------------------------------------------------------------- #
def main():
    args = parse_args()
    out_dir = os.path.abspath(args.out_dir)
    os.makedirs(out_dir, exist_ok=True)
    kinds = [k.strip().lower() for k in args.maps.split(",") if k.strip()]
    if kinds == ["none"]:
        kinds = []  # sin bake: solo malla baja + material plano (la version mas ligera)
    warnings = []

    clear_scene()
    high = merge_to_one_mesh(import_file(os.path.abspath(args.high)), "HighPoly")
    high_tris = tri_count(high)
    log(f"alta: {high_tris} triangulos")

    if args.low:
        low = merge_to_one_mesh(import_file(os.path.abspath(args.low)), "LowPoly")
        match_to_reference(high, low)
    else:
        low = make_low_from_high(high, args.faces, args.voxel)
        if low.get("used_decimate_fallback"):
            warnings.append("la malla baja se creo con voxel adaptativo/decimacion (silueta mas blanda)")

    if args.target_size > 0:
        rescale_both([low, high], args.target_size)

    if args.faces and tri_count(low) > args.faces * 1.5 and not args.low:
        warnings.append(f"FALLO: la malla baja tiene {tri_count(low)} triangulos, muy por "
                        f"encima del objetivo ({args.faces}); no se redujo")
    uv_note = ensure_uv(low) if kinds else ""
    if uv_note:
        warnings.append(uv_note)

    lo, hi = bounds(low)
    cage = max(max(hi - lo), 1e-6) * args.cage
    max_ray = max(max(hi - lo), 1e-6) * args.max_ray if args.max_ray > 0 else 0.0
    configure_bake(cage, args.margin, max_ray)

    # Igual que tools/bake_astronaut_textures.py: la alta sin materiales y con un UV
    # (sin UV algunas versiones de Blender no hornean desde ella).
    high.data.materials.clear()
    if not high.data.uv_layers:
        high.data.uv_layers.new(name="UV_Source")
    log(f"antes del bake: baja={low.name} materiales={[m.name for m in low.data.materials]} "
        f"alta={high.name} uv_alta={len(high.data.uv_layers)}")
    diag_pair(low, high, cage)
    diag_uv_and_small_bakes(low, high)
    _, tex_node = make_bake_material(low)
    paths, variation, hits, cage_used, mode_used = {}, {}, {}, {}, {}
    for kind in kinds:
        if kind == "albedo" and not high.data.materials:
            warnings.append("albedo omitido: la malla alta no tiene material/color")
            continue
        suffix = {"normal": "Normal", "ao": "AO", "albedo": "Albedo"}.get(kind, kind)
        path = os.path.join(out_dir, f"{args.name}_{suffix}.png")
        # El normal se reintenta con un rayo mas largo si sale plano: si los rayos
        # parten demasiado cerca de la baja no alcanzan la superficie de la alta.
        if kind == "normal":
            tries = [(cage, "external"), (cage, "internal"),
                     (cage * 2.5, "external"), (cage * 6, "internal")]
        else:
            tries = [(cage, "external"), (cage, "internal")]
        v = h = None
        for n_try, (c, mode) in enumerate(tries):
            if n_try:
                configure_bake(c, args.margin, max_ray)
                log(f"{kind}: reintento cage {c:.4f} modo {mode}")
            img = bake_map(low, high, tex_node, kind, args.size, args.samples, path, mode)
            v, h = image_variation(img), image_hits(img)
            log(f"{kind}: variacion={v} pixeles_con_dato={h} cage={c:.4f} modo={mode}")
            cage_used[kind] = round(c, 5)
            mode_used[kind] = mode
            if v is None or v >= 0.005:
                break
        paths[kind] = path
        variation[kind] = v
        hits[kind] = h
        if v is not None and v < 0.005:
            warnings.append(f"FALLO: {kind} imagen casi plana (variacion {v:.4f}, "
                            f"pixeles con dato {h}); el bake probablemente fallo")

    # Un mapa casi plano (bake fallido) no se incluye: pesa y no aporta nada.
    valid = {k: v for k, v in paths.items()
             if variation.get(k) is None or variation[k] >= 0.005}
    if not valid:
        # Sin mapas el UV sobra: quitarlo evita duplicar vertices en cada costura
        # (en el arbol: 7 445 posiciones -> 19 789 vertices por 3 545 islas de UV).
        while low.data.uv_layers:
            low.data.uv_layers.remove(low.data.uv_layers[0])
    build_final_material(low, args.name, valid, args)

    glb_path = os.path.join(out_dir, f"{args.name}.glb")
    export_glb(low, glb_path, tangents=("normal" in valid))

    if args.save_blend:
        if not args.keep_high:
            bpy.data.objects.remove(high, do_unlink=True)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_dir, f"{args.name}.blend"))

    report = {
        "name": args.name,
        "glb": glb_path,
        "glb_mb": round(os.path.getsize(glb_path) / 1e6, 3),
        "high_tris": high_tris,
        "low_tris": tri_count(low),
        "image_size": args.size,
        "maps": paths,
        "maps_in_glb": sorted(valid),
        "normal_variation": variation.get("normal"),
        "pixels_with_data": hits,
        "cage_used": cage_used,
        "max_ray_used": round(max_ray, 5),
        "bake_mode": mode_used,
        "warnings": warnings,
        "uv_coverage": round(uv_coverage(low), 4),
        "ok": (bool(paths) or not kinds) and not any(w.startswith("FALLO") or "FALLO:" in w for w in warnings),
    }
    with open(os.path.join(out_dir, f"{args.name}_bake.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print("BAKE_JSON " + json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
