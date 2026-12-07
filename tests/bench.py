#!/usr/bin/python3 -I
import importlib.machinery
import importlib.util
import json
import os
import pathlib
import sys
import tempfile
import time

sys.dont_write_bytecode = True

ROOT = pathlib.Path(__file__).resolve().parents[1]


def load_script(name):
    path = ROOT / "bin" / name
    loader = importlib.machinery.SourceFileLoader(name.replace("-", "_"), str(path))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


grok = load_script("collect-grok")
bridge = load_script("usage-bridge")


def bench(name, fn, iters):
    for _ in range(min(3, iters)):
        fn()
    t0 = time.perf_counter()
    for _ in range(iters):
        fn()
    dt = (time.perf_counter() - t0) / iters
    print(f"{name:34s}: {dt*1e3:8.3f} ms/op ({dt*1e6:8.1f} us/op)")


def main():
    with tempfile.TemporaryDirectory() as tmp:
        # Build a realistic 4 MiB Grok session JSONL with 20,000 events (~150 turn_completed)
        p = pathlib.Path(tmp) / "updates.jsonl"
        lines = []
        noise = json.dumps({"params": {"update": {"sessionUpdate": "delta", "text": "x" * 120}}})
        for i in range(20000):
            if i % 130 == 0:
                lines.append(json.dumps({
                    "timestamp": "2026-10-19T12:00:00Z",
                    "params": {"update": {
                        "sessionUpdate": "turn_completed",
                        "prompt_id": f"p-{i}",
                        "usage": {"inputTokens": 5000, "outputTokens": 400, "cachedReadTokens": 1200},
                    }},
                }))
            else:
                lines.append(noise)
        p.write_text("\n".join(lines) + "\n")

        bench("grok.scan_updates(20k JSONL)", lambda: grok.scan_updates(p), 20)

        rec = {
            "id": "claude", "name": "Claude Code", "ready": True, "tierLabel": "Max",
            "limits": [{"label": "Session (5-hour)", "percent": 0.42, "resetsAt": "2026-10-19T17:00:00Z"},
                       {"label": "Weekly (7-day)", "percent": 0.71, "resetsAt": "2026-10-24T00:00:00Z"}],
            "recentDays": [{"date": f"2026-10-1{d}", "messageCount": d * 10000} for d in range(1, 8)],
            "modelUsage": {f"claude-opus-4-{i}": {"inputTokens": 1000, "outputTokens": 500} for i in range(8)},
            "limitsAsOf": "2026-10-19T11:55:00Z",
        }
        bench("bridge.sanitize_record", lambda: bridge.sanitize_record(rec), 3000)


if __name__ == "__main__":
    main()
