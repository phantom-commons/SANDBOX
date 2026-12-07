"""
General-purpose local orchestrator ("factory foreman"). No hardcoded project values.

Manages stateful job runs with review gates. Pipelines/jobs are JSON data.
State is stored per run so agents/humans can resume, inspect, and approve gates.

Usage:
  python tools/orchestrator.py init --job factory/jobs/space_character_board.json
  python tools/orchestrator.py status --run factory/runs/<run_id>
  python tools/orchestrator.py run-next --run factory/runs/<run_id>
  python tools/orchestrator.py approve --run factory/runs/<run_id> --gate review_refs
  python tools/orchestrator.py set --run factory/runs/<run_id> --key Image --value C:/path/concept.png

Job format (extends factory job):
{
  "name": "my_job",
  "params": { ... },
  "steps": [
    {"id":"refs","type":"ps1","script":"tools/download_refs.ps1","args":{...}},
    {"id":"review_refs","type":"gate","message":"Review refs/board, then approve."},
    {"id":"make_3d","type":"ps1","script":"tools/asset_chain.ps1","args":{...}}
  ]
}
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]  # SANDBOX


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def save_json(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def resolve_local(base: Path, value: str) -> str:
    if not value:
        return value
    p = Path(value)
    if p.is_absolute():
        return str(p)
    return str((base / p).resolve())


def merge_params(defn: dict, overrides: dict) -> dict:
    params = {}
    for k, v in (defn.get("params") or {}).items():
        params[k] = v
    params.update(overrides)
    params.setdefault("SANDBOX", str(ROOT))
    params.setdefault("TOOLS", str(ROOT / "tools"))
    params.setdefault("FACTORY", str(ROOT / "factory"))
    params.setdefault("RUNS", str(ROOT / "factory" / "runs"))
    return params


def expand(value, params: dict):
    if isinstance(value, str):
        out = value
        for k, v in params.items():
            out = out.replace("{{" + str(k) + "}}", str(v))
        return out
    if isinstance(value, list):
        return [expand(v, params) for v in value]
    if isinstance(value, dict):
        return {k: expand(v, params) for k, v in value.items()}
    return value


def now_iso():
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def run_dir_for(name: str) -> Path:
    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in (name or "run"))
    return ROOT / "factory" / "runs" / f"{stamp}_{safe}"


CACHE_DIR = ROOT / "factory" / "cache"


def step_cache_key(step_def: dict, params: dict) -> str:
    """Deterministic key for a step: step id/type + resolved args."""
    payload = {
        "id": step_def.get("id") or "",
        "type": step_def.get("type") or "command",
        "args": step_def.get("args") or {},
    }
    blob = json.dumps(payload, sort_keys=True, default=str)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def read_step_cache(key: str):
    p = CACHE_DIR / f"{key}.json"
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def write_step_cache(key: str, entry: dict):
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    save_json(CACHE_DIR / f"{key}.json", entry)


def cmd_init(args):
    job_path = Path(resolve_local(ROOT, args.job))
    defn = load_json(job_path)
    name = defn.get("name") or job_path.stem
    overrides = {}
    for kv in args.param or []:
        if "=" not in kv:
            raise SystemExit(f"invalid --param '{kv}' (expected Key=Value)")
        k, v = kv.split("=", 1)
        overrides[k] = v
    params = merge_params(defn, overrides)

    required = defn.get("required") or []
    missing = [k for k in required if not str(params.get(k, "")).strip()]
    if missing:
        raise SystemExit(f"missing required params: {', '.join(missing)}")

    run_dir = Path(resolve_local(ROOT, args.run_dir)) if args.run_dir else run_dir_for(name)
    state = {
        "name": name,
        "job": str(job_path),
        "created": now_iso(),
        "updated": now_iso(),
        "status": "ready",  # ready | waiting_gate | done | error
        "current": 0,
        "params": params,
        "steps": [],
    }
    for i, step in enumerate(defn.get("steps") or []):
        state["steps"].append({
            "index": i,
            "id": step.get("id") or f"step_{i+1}",
            "type": step.get("type", "command"),
            "status": "pending",  # pending | waiting | ok | error | skipped
            "message": step.get("message", ""),
            "started": None,
            "finished": None,
            "error": None,
        })
    save_json(run_dir / "state.json", state)
    print(json.dumps({"ok": True, "run": str(run_dir), "name": name, "steps": len(state["steps"])}, indent=2))


def load_state(run: str):
    run_dir = Path(resolve_local(ROOT, run))
    state_path = run_dir / "state.json"
    if not state_path.exists():
        raise SystemExit(f"no state.json in {run_dir}")
    return run_dir, state_path, load_json(state_path)


def persist(run_dir: Path, state_path: Path, state: dict):
    state["updated"] = now_iso()
    save_json(state_path, state)


def find_step(state, step_id=None):
    steps = state.get("steps") or []
    if step_id:
        for s in steps:
            if s["id"] == step_id:
                return s
        raise SystemExit(f"unknown step/gate: {step_id}")
    cur = state.get("current", 0)
    if cur >= len(steps):
        return None
    return steps[cur]


def run_shell(cmd: str, cwd: Path):
    proc = subprocess.run(cmd, cwd=str(cwd), shell=True)
    return proc.returncode


def run_ps1(script: str, args: dict, cwd: Path):
    script_path = Path(resolve_local(ROOT, script))
    if not script_path.exists():
        raise RuntimeError(f"script not found: {script_path}")
    cmd = ["powershell", "-ExecutionPolicy", "Bypass", "-File", str(script_path)]
    for k, v in (args or {}).items():
        if isinstance(v, bool):
            if v:
                cmd.append(f"-{k}")
        elif v is None:
            continue
        elif str(v).strip() == "":
            continue
        elif str(v).lower() == "true":
            cmd.append(f"-{k}")
        elif str(v).lower() == "false":
            continue
        else:
            cmd += [f"-{k}", str(v)]
    print("+ " + " ".join(cmd))
    proc = subprocess.run(cmd, cwd=str(cwd))
    return proc.returncode


def cmd_status(args):
    run_dir, _, state = load_state(args.run)
    # compact view
    view = {
        "name": state["name"],
        "run": str(run_dir),
        "status": state["status"],
        "current": state["current"],
        "params": state.get("params", {}),
        "steps": [{"id": s["id"], "type": s["type"], "status": s["status"], "message": s.get("message"), "error": s.get("error")} for s in state.get("steps", [])],
    }
    print(json.dumps(view, ensure_ascii=False, indent=2))


def cmd_approve(args):
    run_dir, state_path, state = load_state(args.run)
    step = find_step(state, args.gate)
    if not step:
        raise SystemExit("no step to approve")
    if step["type"] != "gate":
        raise SystemExit(f"step '{step['id']}' is not a gate")
    if step["status"] not in ("waiting", "pending"):
        raise SystemExit(f"gate '{step['id']}' is not waiting (status={step['status']})")
    step["status"] = "ok"
    step["finished"] = now_iso()
    state["current"] = step["index"] + 1
    state["status"] = "ready" if state["current"] < len(state["steps"]) else "done"
    persist(run_dir, state_path, state)
    print(json.dumps({"ok": True, "approved": step["id"], "status": state["status"]}, indent=2))


def cmd_set(args):
    run_dir, state_path, state = load_state(args.run)
    state.setdefault("params", {})[args.key] = args.value
    persist(run_dir, state_path, state)
    print(json.dumps({"ok": True, "key": args.key, "value": args.value}, indent=2))


def cmd_run_next(args):
    run_dir, state_path, state = load_state(args.run)
    steps = state.get("steps") or []
    idx = state.get("current", 0)
    if idx >= len(steps):
        state["status"] = "done"
        persist(run_dir, state_path, state)
        print(json.dumps({"ok": True, "status": "done"}, indent=2))
        return

    # load original job def for step bodies (state keeps status only)
    defn = load_json(Path(resolve_local(ROOT, state["job"])))
    step_def = (defn.get("steps") or [])[idx]
    step_state = steps[idx]
    stype = step_def.get("type", "command")
    sid = step_state["id"]

    if stype == "gate":
        step_state["status"] = "waiting"
        step_state["message"] = step_def.get("message", "Review required.")
        state["status"] = "waiting_gate"
        persist(run_dir, state_path, state)
        print(json.dumps({"ok": True, "status": "waiting_gate", "gate": sid, "message": step_state["message"]}, indent=2))
        return

    # resolve params with latest state params (allows set/approve between steps)
    params = merge_params(defn, {})
    params.update(state.get("params") or {})
    key = step_cache_key(step_def, params)
    cache = None if getattr(args, "no_cache", False) else read_step_cache(key)
    if cache is not None and cache.get("status") == "ok":
        step_state["status"] = "ok"
        step_state["finished"] = cache.get("finished") or now_iso()
        step_state["error"] = None
        state["current"] = idx + 1
        state["status"] = "done" if state["current"] >= len(steps) else "ready"
        persist(run_dir, state_path, state)
        print(json.dumps({
            "ok": True,
            "step": sid,
            "status": "done",
            "next": state["current"],
            "cache": "hit",
            "key": key,
        }, indent=2))
        return

    step_state["started"] = now_iso()
    step_state["status"] = "running"
    state["status"] = "running"
    persist(run_dir, state_path, state)

    try:
        if stype == "command":
            cmd = expand(step_def.get("command", ""), params)
            print("+ " + cmd)
            rc = run_shell(cmd, ROOT)
        elif stype == "ps1":
            script = expand(step_def.get("script", ""), params)
            sargs = expand(step_def.get("args") or {}, params)
            rc = run_ps1(script, sargs, ROOT)
        else:
            raise RuntimeError(f"unknown step type: {stype}")
        if rc != 0:
            raise RuntimeError(f"step exited with code {rc}")
    except Exception as e:
        step_state["status"] = "error"
        step_state["error"] = str(e)
        step_state["finished"] = now_iso()
        state["status"] = "error"
        persist(run_dir, state_path, state)
        print(json.dumps({"ok": False, "step": sid, "error": str(e)}, indent=2))
        raise SystemExit(1)

    step_state["status"] = "ok"
    step_state["finished"] = now_iso()
    write_step_cache(key, {"key": key, "status": "ok", "step": sid, "finished": step_state["finished"], "cache_time": now_iso()})
    state["current"] = idx + 1
    state["status"] = "done" if state["current"] >= len(steps) else "ready"
    persist(run_dir, state_path, state)
    print(json.dumps({"ok": True, "step": sid, "status": state["status"], "next": state["current"], "cache": "miss"}, indent=2))


def cmd_list_pipelines(args):
    reg_path = ROOT / "factory" / "pipelines" / "index.json"
    if not reg_path.exists():
        raise SystemExit(f"no pipeline registry: {reg_path}")
    reg = load_json(reg_path)
    entries = []
    for p in reg.get("pipelines") or []:
        entries.append({
            "name": p.get("name"),
            "file": p.get("file"),
            "kind": p.get("kind", ""),
            "summary": p.get("summary", ""),
            "composed_of": p.get("composed_of") or [],
        })
    print(json.dumps({"ok": True, "registry": str(reg_path), "version": reg.get("version", 1), "pipelines": entries}, ensure_ascii=False, indent=2))


def main():
    p = argparse.ArgumentParser(description="Local factory orchestrator")
    sub = p.add_subparsers(dest="cmd", required=True)

    i = sub.add_parser("init")
    i.add_argument("--job", required=True)
    i.add_argument("--run-dir", default="")
    i.add_argument("--param", action="append", default=[])
    i.set_defaults(func=cmd_init)

    s = sub.add_parser("status")
    s.add_argument("--run", required=True)
    s.set_defaults(func=cmd_status)

    rn = sub.add_parser("run-next")
    rn.add_argument("--run", required=True)
    rn.add_argument("--no-cache", action="store_true")
    rn.set_defaults(func=cmd_run_next)

    lp = sub.add_parser("list-pipelines")
    lp.set_defaults(func=cmd_list_pipelines)

    a = sub.add_parser("approve")
    a.add_argument("--run", required=True)
    a.add_argument("--gate", required=True)
    a.set_defaults(func=cmd_approve)

    st = sub.add_parser("set")
    st.add_argument("--run", required=True)
    st.add_argument("--key", required=True)
    st.add_argument("--value", required=True)
    st.set_defaults(func=cmd_set)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
