"""
Parallel, resumable, checksum-verified fetcher for the Trellis2 'refine' weights.

The link to HuggingFace's CDN here is slow per connection (~200 KB/s) but
scales with parallelism (~4x at 6 connections), so this splits each file into
4 MB ranges and pulls them over N threads, then verifies sha256.

Usage:  python parallel_fetch.py [threads]
Rerunning resumes: finished files are skipped, incomplete ones keep their .part.
"""
from __future__ import annotations

import hashlib
import os
import queue
import sys
import threading
import time
from pathlib import Path

import requests

REPO = "Aero-Ex/Trellis2-GGUF"
BASE = f"https://huggingface.co/{REPO}/resolve/main"
DEST = Path(os.environ["APPDATA"]) / "Modly" / "models" / "trellis2" / "refine"

CHUNK = 4 * 1024 * 1024

FILES = [
    ("pipeline.json", 4186, None),
    ("encoders/shape_enc_next_dc_f16c32_fp16.json", 653, None),
    ("encoders/shape_enc_next_dc_f16c32_fp16.safetensors", 708797208,
     "f37c5ff5b983b68e9946060000f09bc131f3e84318a2c8b7430a81e4b4636c41"),
    ("decoders/Stage2/tex_dec_next_dc_f16c32_fp16.json", 705, None),
    ("decoders/Stage2/tex_dec_next_dc_f16c32_fp16.safetensors", 948458812,
     "97ea69addea2ecd9312910f5f548234665eef51c088386180b7cd5b258645e3c"),
    ("texture/slat_flow_imgshape2tex_dit_1_3B_512_bf16.json", 458, None),
    ("texture/slat_flow_imgshape2tex_dit_1_3B_1024_bf16.json", 458, None),
    ("texture/slat_flow_imgshape2tex_dit_1_3B_1024_bf16_Q5_K_M.gguf", 948694304,
     "6c573143383975c86a727f0c5bedc142925a163d68b65e0b43d824741ba6378e"),
    ("texture/slat_flow_imgshape2tex_dit_1_3B_512_bf16_Q8_0.gguf", 1426451744,
     "ed803025b96c609db6dbbf65ab3cc676d3fedab3cdc6231e67a3e085e5f421f0"),
    ("Vision/preprocessor_config.json", 584, None),
    ("Vision/dinov3-vitl16-pretrain-lvd1689m.safetensors", 1212559808,
     "dcb2e45127cccbf1601e5f42fef165eea275c8e5213197e8dcf3f48822718179"),
]

THREADS = int(sys.argv[1]) if len(sys.argv) > 1 else 12
_print_lock = threading.Lock()


def log(msg: str) -> None:
    with _print_lock:
        print(msg, flush=True)


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(8 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def fetch_range(url: str, start: int, end: int, out, retries: int = 8) -> int:
    """Download [start, end] inclusive into out at absolute offset start."""
    pos = start
    attempt = 0
    while pos <= end:
        attempt += 1
        if attempt > retries:
            raise RuntimeError(f"range {start}-{end} failed after {retries} attempts")
        try:
            headers = {"Range": f"bytes={pos}-{end}"}
            with requests.get(url, headers=headers, stream=True, timeout=(15, 60)) as r:
                if r.status_code not in (200, 206):
                    raise RuntimeError(f"HTTP {r.status_code}")
                out.seek(pos)
                for block in r.iter_content(1024 * 256):
                    if not block:
                        continue
                    out.write(block)
                    pos += len(block)
                    if pos > end:
                        break
        except Exception as exc:  # noqa: BLE001 - retry any transport failure
            log(f"    retry {attempt} @ {pos} ({type(exc).__name__}: {exc})")
            time.sleep(2 * attempt)
            # a fresh attempt re-requests from wherever we actually stopped
    return pos


def download(rel: str, size: int, sha: str | None) -> bool:
    target = DEST / rel
    part = target.with_suffix(target.suffix + ".part")
    target.parent.mkdir(parents=True, exist_ok=True)

    if target.exists() and target.stat().st_size == size:
        if sha is None or sha256_of(target) == sha:
            log(f"SKIP  {rel} (complete)")
            return True

    url = f"{BASE}/{rel}"
    if not part.exists() or part.stat().st_size != size:
        with part.open("wb") as fh:   # preallocate so offsets are valid
            fh.truncate(size)
        part.with_suffix(part.suffix + ".done").unlink(missing_ok=True)

    ranges = [(s, min(s + CHUNK - 1, size - 1)) for s in range(0, size, CHUNK)]
    # chunk ledger makes an interrupted run resumable without redoing work
    ledger = part.with_suffix(part.suffix + ".done")
    finished: set[tuple[int, int]] = set()
    if ledger.exists():
        for line in ledger.read_text().splitlines():
            try:
                a, b = line.split("-")
                finished.add((int(a), int(b)))
            except ValueError:
                pass
    todo = [r for r in ranges if r not in finished]
    if finished:
        log(f"RESUME {rel} ({len(finished)}/{len(ranges)} chunks already done)")
    log(f"GET   {rel}  ({size / 1048576:.1f} MB, {len(todo)} chunks, {THREADS} threads)")

    work: queue.Queue = queue.Queue()
    for item in todo:
        work.put(item)

    done = [sum(e - s + 1 for s, e in finished)]
    lock = threading.Lock()
    started = time.time()
    errors: list[str] = []

    def worker() -> None:
        with part.open("r+b") as out, ledger.open("a", encoding="utf-8") as led:
            while True:
                try:
                    s, e = work.get_nowait()
                except queue.Empty:
                    return
                try:
                    fetch_range(url, s, e, out)
                    with lock:
                        led.write(f"{s}-{e}\n")
                        led.flush()
                        done[0] += e - s + 1
                except Exception as exc:  # noqa: BLE001
                    errors.append(f"{rel} {s}-{e}: {exc}")

    threads = [threading.Thread(target=worker, daemon=True) for _ in range(THREADS)]
    for t in threads:
        t.start()

    while any(t.is_alive() for t in threads):
        time.sleep(10)
        elapsed = time.time() - started
        got = done[0]
        log(f"    {got / 1048576:7.1f} / {size / 1048576:.1f} MB"
            f"  {got / 1048576 / max(elapsed, 1):5.2f} MB/s")

    if errors:
        log("FAIL  " + errors[0])
        return False

    if sha and sha256_of(part) != sha:
        # Corrupt data means the ledger can't be trusted either: start clean.
        part.unlink(missing_ok=True)
        ledger.unlink(missing_ok=True)
        log(f"FAIL  {rel} (sha256 mismatch - discarded for a clean retry)")
        return False

    part.replace(target)
    log(f"OK    {rel}")
    return True


def main() -> int:
    DEST.mkdir(parents=True, exist_ok=True)
    ok = all([download(rel, size, sha) for rel, size, sha in FILES])
    total = sum(p.stat().st_size for p in DEST.rglob("*") if p.is_file() and ".part" not in p.name)
    log(f"\n{'ALL COMPLETE' if ok else 'INCOMPLETE'}  ({total / 1e9:.2f} GB)")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
