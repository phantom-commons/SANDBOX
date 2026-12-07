# Factory (local, general-purpose)

Small local orchestration layer for repeatable AI/asset workflows. **No hardcoded project values** in tools or pipeline templates — projects live in job JSON files.

## Layout

- `SANDBOX/tools/factory.ps1` — generic pipeline runner (JSON-driven)
- `SANDBOX/tools/download_refs.ps1` — generic manifest -> files downloader
- `SANDBOX/tools/build_ref_board.py` / `.ps1` — generic folder -> PureRef `.pur` board builder
- `SANDBOX/tools/asset_chain.ps1` — existing 3D route (image -> textured GLB -> Godot import -> verify)
- `SANDBOX/factory/pipelines/` — reusable pipeline templates (data)
- `SANDBOX/factory/pipelines/index.json` — pipeline registry/catalog (data)
- `SANDBOX/factory/jobs/` — project/job instances (data)
- `SANDBOX/factory/runs/` — run logs (generated)
- `SANDBOX/factory/cache/` — step cache (generated; keyed by step hash)

## Core idea

Pipelines are **data**. Jobs supply **params**. Tools stay generic.

```text
Job (params) + Pipeline (steps) -> factory.ps1 -> run log
```

## Run

```powershell
# dry run (copy the example and fill params first)
Copy-Item factory\jobs\character_project.example.json factory\jobs\my_job.json
powershell -ExecutionPolicy Bypass -File SANDBOX\tools\factory.ps1 `
  -Job factory\jobs\my_job.json -DryRun

# real run
powershell -ExecutionPolicy Bypass -File SANDBOX\tools\factory.ps1 `
  -Job factory\jobs\my_job.json

# run a pipeline with inline params
powershell -ExecutionPolicy Bypass -File SANDBOX\tools\factory.ps1 `
  -Pipeline factory\pipelines\asset_3d.json -Param "Name=Crate","Image=C:\refs\crate.png"
```

## Pipelines

- `ref_board.json` — manifest -> download refs -> build `.pur` board
- `asset_3d.json` — wraps `tools/asset_chain.ps1` (TRELLIS2 generate/refine/normalize/import/verify)
- `asset_pipeline.json` — general AI asset lifecycle composed of `asset_3d` + `lods`:
  `image -> mesh+texture -> import -> verify -> LODs`. Params: `Image`, `Name`,
  plus the `asset_3d` tuning keys and `LodsOutDir` / `LodsLevels`.

### Registry

`factory/pipelines/index.json` is the catalog of available pipelines (name, file,
kind, summary, composition). Add new pipelines there as entries as they are created;
jobs point at concrete pipeline files via `-Pipeline`.

## Job format

```json
{
  "name": "my_job",
  "params": { "Key": "Value" },
  "steps": [ ... ]   // optional; pipelines usually own steps
}
```

Use a pipeline as a template by copying it into a job and filling `params`, or pass `-Pipeline` + `-Param` overrides.

## Notes

- 3D generation and local LLMs share the same 6 GB GPU — run them in sequence, not together.
- `asset_chain.ps1` rules still apply (Modly backend via `modly_up.ps1`, params as JSON file, no `-col` mesh into refine, close Modly desktop app first).
- Run logs are written to `SANDBOX/factory/runs/<timestamp>_<name>/run.json`.
- **Visibility rule:** show the process live (PureRef/Blender/Godot/ComfyUI) and always report exact output paths after each stage (concept, `.pur`, `.glb`, `.blend`, log). Never finish silently.

## Step cache (efficiency)

The stateful orchestrator (`factory.ps1` wrapper -> `tools/orchestrator.py`) caches
successful steps in `SANDBOX/factory/cache/<step-key>.json`, where the key is a hash of
the step id/type + resolved args. If a run resumes or a new run hits the same step with
the same resolved params, the step is **skipped as a cache hit** instead of re-executed.

- `tools/orchestrator.py run-next --run <dir>` — normal (cache-aware)
- `tools/orchestrator.py run-next --run <dir> --no-cache` — force re-run
- `tools/factory.ps1 -Job ... | -Pipeline ... -NoCache` — the simple runner supports
  `-NoCache` to force re-run (cache hits skip the step)

Cache entries are plain JSON; delete `SANDBOX/factory/cache/` to invalidate.
