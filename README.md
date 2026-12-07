# SANDBOX — Pipeline Blender → Godot

Repositorio público curado del sandbox de assets. Incluye el código del pipeline y una muestra pequeña de resultados listos para usar. No es el sandbox completo: los archivos crudos, las cachés y los modelos pesados permanecen en la carpeta local.

## Qué incluye

- `blender/` — scripts Python y addon del pipeline de Blender.
- `godot/` — proyecto Godot: código, escenas, scripts y shaders. Está sin `assets/models/` pesado.
- `tools/` — utilidades de QA, normalización, voxel, LODs e integración.
- `factory/` — plantillas de pipelines y jobs de ejemplo.
- `examples/` — tres resultados curados: barril, árbol y pilot.
- `LICENSE` — MIT para el código.
- `examples/LICENSE` — CC BY 4.0 para los ejemplos.

## Ejemplos

| Carpeta | Qué incluye | Tris | Estado |
|---|---|---|---|
| `examples/barril_madera/` | GLB, BLEND, manifest y hoja de QA | 1,064 visuales + 120 de colisión | QA visual OK |
| `examples/tree/` | GLB, BLEND, manifest y hoja de QA | 12,322 visuales + 280 de colisión | QA visual OK |
| `examples/pilot/` | GLB, BLEND y contorno | 29,899 caras (geometría) | Clay, sin texturas |

El barril es una lathe procedural con texturas procedurales y mapas Laigter. El árbol viene de un bake voxel y normalización, sin UV ni texturas. El pilot es un ejemplo de personaje en geometría/clay, no un modelo texturado.

## Usar un ejemplo en Godot

1. Copia el `.glb` que quieras a `godot/assets/models/` (crea la carpeta si no existe).
2. Abre `godot/project.godot` en Godot 4.7.
3. Ejecuta el proyecto. Puedes colocarlo en una escena o usarlo desde la galería de modelos si está disponible.

El proyecto no incluye los 168 MB de modelos originales del sandbox; los ejemplos son una muestra ligera. Si falta otro modelo, el proyecto puede mostrar un placeholder.

## Cómo funciona el pipeline

1. Brief y concepto (2D o referencia).
2. Blender: modelado procedural o imagen-a-3D, normalización y QA de malla.
3. Export a `.glb` (y `.blend` como fuente).
4. Import en Godot y comprobación de escala, origen, colisión y materiales.

En este repo están los scripts y los resultados; no están los modelos pesados de ComfyUI/TRELLIS ni las salidas crudas.

## Alcance y notas

- No incluye `blender/imports`, salidas `_raw`, `.blend1`, `.godot/`, `.import`, venv, `Vault`, logs, cachés ni el `renders` completo.
- Algunos scripts conservan rutas de ejemplo del sandbox (`C:/Path/To/...`). Ajústalas o pásalas como parámetro.
- Los ejemplos están curados, no forman una demo completa de juego.
- `tools/` incluye utilidades de experimentación junto con las principales; los nombres indican su propósito.

## Requisitos

- Blender 4.x/5.x para los scripts de Blender (algunos se probaron en 5.3 headless).
- Godot 4.7 para abrir el proyecto (`godot/project.godot`).
- Python 3 para las herramientas; algunas necesitan paquetes locales.
- PowerShell para los scripts `.ps1` de Windows.

## Licencia

- **Código:** MIT. Consulta `LICENSE`.
- **Ejemplos:** CC BY 4.0. Consulta `examples/LICENSE`. Puedes usarlos, modificarlos y redistribuirlos, incluso comercialmente, con crédito.

Los ejemplos fueron generados con herramientas de IA (ComfyUI/Z-Image Turbo y TRELLIS.2). Estas licencias no reemplazan las condiciones de los modelos o pesos utilizados; revisa sus términos si planeas un uso comercial.

Créditos y procedencia: ver `CREDITS.md`. Algunos archivos de `tools/` incluyen código de terceros o envoltorios; sus licencias siguen aplicando.