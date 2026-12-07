# Ejemplos

Resultados curados del pipeline Blender → Godot. Están en formatos abiertos (`glTF/GLB` y Blender) y con su `manifest.json` cuando aplica.

| Carpeta | Qué incluye | Tris | Estado |
|---|---|---|---|
| `barril_madera/` | GLB, BLEND, manifest y hoja de QA | 1,064 visuales + 120 de colisión | QA visual OK |
| `tree/` | GLB, BLEND, manifest y hoja de QA | 12,322 visuales + 280 de colisión | QA visual OK |
| `pilot/` | GLB, BLEND y contorno | 29,899 caras (geometría) | Clay, sin texturas |

`qa_preview.png` es una hoja de vista/QA, no una captura de juego. El pilot es un ejemplo de personaje en geometría/clay; no incluye texturas.

## Usar en Godot

1. Copia el `.glb` que quieras a `godot/assets/models/`.
2. Abre `godot/project.godot` en Godot 4.7.
3. Colócalo en una escena o úsalo desde la galería de modelos del proyecto.

## Licencia

- Código: MIT en la raíz del repo.
- Ejemplos: CC BY 4.0. Ver `LICENSE` en esta carpeta.

Puedes usar los ejemplos, modificarlos y redistribuirlos, incluso comercialmente, con crédito y un enlace a la licencia. Los modelos o pesos de IA utilizados para generarlos pueden tener condiciones propias; revísalas si necesitas uso comercial.