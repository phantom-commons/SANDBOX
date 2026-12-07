"""
General-purpose ComfyUI worker (local). No hardcoded project values.

Takes a ComfyUI workflow JSON (UI format) + params, patches prompt/size/seed/output,
submits to local ComfyUI API, waits for result, copies image to output path.

Usage:
  python tools/comfy_generate.py --workflow factory/workflows/z_image_turbo_t2i.json \
    --prompt "..." --out renders/concept.png --width 1024 --height 1024 --seed 42
"""
from __future__ import annotations

import argparse
import json
import shutil
import time
import urllib.request
import urllib.parse
from pathlib import Path


def http_json(method: str, url: str, data=None, timeout=30):
    body = None
    headers = {}
    if data is not None:
        body = json.dumps(data).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def http_bytes(url: str, timeout=60) -> bytes:
    req = urllib.request.Request(url)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def load_workflow(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def find_nodes_by_type(wf: dict, type_name: str):
    return [n for n in wf.get("nodes", []) if n.get("type") == type_name]


def set_widget(node: dict, name: str, value):
    # update widgets_values_named if present
    wvn = node.get("widgets_values_named")
    if isinstance(wvn, dict) and name in wvn:
        wvn[name] = value
    # also update widgets_values list by matching input spec order
    inputs = node.get("inputs") or []
    widget_inputs = [i for i in inputs if "widget" in i]
    values = node.get("widgets_values")
    if isinstance(values, list):
        for idx, inp in enumerate(widget_inputs):
            if inp.get("name") == name and idx < len(values):
                values[idx] = value


def patch_workflow(wf: dict, *, prompt: str | None, negative: str | None, width: int | None, height: int | None,
                   seed: int | None, steps: int | None, cfg: float | None, filename_prefix: str | None):
    # Positive/negative: CLIPTextEncode nodes. Heuristic: first with non-empty prompt-like text is positive,
    # one containing "low quality" or "bad anatomy" is negative.
    clip_nodes = find_nodes_by_type(wf, "CLIPTextEncode")
    pos = None
    neg = None
    for n in clip_nodes:
        text = ((n.get("widgets_values_named") or {}).get("text") or "").lower()
        if any(k in text for k in ["low quality", "bad anatomy", "worst quality", "blurry"]):
            neg = n
        elif pos is None:
            pos = n
    if prompt is not None and pos is not None:
        set_widget(pos, "text", prompt)
    if negative is not None and neg is not None:
        set_widget(neg, "text", negative)

    for n in find_nodes_by_type(wf, "EmptySD3LatentImage") + find_nodes_by_type(wf, "EmptyLatentImage"):
        if width is not None:
            set_widget(n, "width", width)
        if height is not None:
            set_widget(n, "height", height)

    for n in find_nodes_by_type(wf, "KSampler"):
        if seed is not None:
            set_widget(n, "seed", seed)
        if steps is not None:
            set_widget(n, "steps", steps)
        if cfg is not None:
            set_widget(n, "cfg", cfg)

    for n in find_nodes_by_type(wf, "SaveImage"):
        if filename_prefix is not None:
            set_widget(n, "filename_prefix", filename_prefix)


def workflow_to_api_prompt(wf: dict) -> dict:
    """Convert ComfyUI UI workflow JSON to /prompt API format."""
    nodes = {str(n["id"]): n for n in wf.get("nodes", [])}
    # build link map: link_id -> (src_node_id, src_slot_index)
    link_map = {}
    for link in wf.get("links", []) or []:
        # link format: [id, src_node, src_slot, dst_node, dst_slot, type]
        if isinstance(link, list) and len(link) >= 4:
            link_map[link[0]] = (str(link[1]), link[2])

    prompt = {}
    for nid, node in nodes.items():
        class_type = node.get("type")
        if not class_type:
            continue
        inputs = {}
        # widget values by name
        wvn = node.get("widgets_values_named")
        if isinstance(wvn, dict):
            for k, v in wvn.items():
                inputs[k] = v
        # linked inputs override
        for inp in (node.get("inputs") or []):
            name = inp.get("name")
            link = inp.get("link")
            if link is not None and link in link_map:
                src_id, src_slot = link_map[link]
                inputs[name] = [src_id, src_slot]
        prompt[nid] = {"class_type": class_type, "inputs": inputs}
    return prompt


def wait_for_prompt(base: str, prompt_id: str, timeout_s: int = 600, poll_s: float = 2.0) -> dict:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        hist = http_json("GET", f"{base}/history/{prompt_id}")
        item = hist.get(prompt_id)
        if item and item.get("outputs"):
            return item
        # also check if it errored
        if item and item.get("status", {}).get("status_str") == "error":
            raise RuntimeError(f"ComfyUI error: {json.dumps(item.get('status'))[:1000]}")
        time.sleep(poll_s)
    raise TimeoutError(f"ComfyUI prompt {prompt_id} timed out after {timeout_s}s")


def extract_images(history_item: dict) -> list[dict]:
    out = []
    for node_out in (history_item.get("outputs") or {}).values():
        for img in (node_out.get("images") or []):
            out.append(img)  # {filename, subfolder, type}
    return out


def main():
    ap = argparse.ArgumentParser(description="Generic ComfyUI image generator")
    ap.add_argument("--workflow", required=True, help="ComfyUI workflow JSON (UI format)")
    ap.add_argument("--prompt", required=True)
    ap.add_argument("--negative", default=None)
    ap.add_argument("--out", required=True, help="Output image path")
    ap.add_argument("--width", type=int, default=1024)
    ap.add_argument("--height", type=int, default=1024)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--steps", type=int, default=None)
    ap.add_argument("--cfg", type=float, default=None)
    ap.add_argument("--comfy", default="http://127.0.0.1:8188")
    ap.add_argument("--timeout", type=int, default=600)
    args = ap.parse_args()

    wf_path = Path(args.workflow)
    wf = load_workflow(wf_path)

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    prefix = out_path.stem

    patch_workflow(wf, prompt=args.prompt, negative=args.negative, width=args.width, height=args.height,
                   seed=args.seed, steps=args.steps, cfg=args.cfg, filename_prefix=prefix)

    api_prompt = workflow_to_api_prompt(wf)
    res = http_json("POST", f"{args.comfy}/prompt", {"prompt": api_prompt}, timeout=30)
    prompt_id = res.get("prompt_id")
    if not prompt_id:
        raise RuntimeError(f"No prompt_id from ComfyUI: {res}")
    print(f"queued prompt_id={prompt_id}")

    item = wait_for_prompt(args.comfy, prompt_id, timeout_s=args.timeout)
    images = extract_images(item)
    if not images:
        raise RuntimeError(f"No images in ComfyUI result: {list((item.get('outputs') or {}).keys())}")

    # take first image, download it
    img = images[0]
    params = urllib.parse.urlencode({"filename": img["filename"], "subfolder": img.get("subfolder", ""), "type": img.get("type", "output")})
    data = http_bytes(f"{args.comfy}/view?{params}")
    out_path.write_bytes(data)
    print(json.dumps({"ok": True, "out": str(out_path), "prompt_id": prompt_id, "source": img}, indent=2))


if __name__ == "__main__":
    main()
