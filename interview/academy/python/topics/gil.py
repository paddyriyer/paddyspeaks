"""PY-01: what threads and processes do to CPU work and to waiting work, and a lost update that the GIL does not prevent.

  python interview/academy/python/topics/gil.py     # measures and writes evidence/PY-01/metrics.json
"""
import json, os, platform, statistics, sys, threading, time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path


def cpu_work(n=2_500_000):                       # pure Python: holds the GIL the whole time
    total = 0
    for i in range(n):
        total += i * i % 7
    return total


def wait_work(seconds=0.25):                     # stands in for a network call: releases the GIL while waiting
    time.sleep(seconds)
    return 1


class Counter:
    """`value += 1` is a read, an add and a write. Another thread can run between them."""
    def __init__(self): self.value, self.lock = 0, threading.Lock()

    def unsafe(self, pause=lambda: None):
        seen = self.value
        pause()                                  # the switch that a scheduler may choose at any time
        self.value = seen + 1

    def safe(self, pause=lambda: None):
        with self.lock:
            self.unsafe(pause)


def timed(fn, repeats=3):
    out = []
    for _ in range(repeats):
        t = time.perf_counter(); fn(); out.append(round(time.perf_counter() - t, 3))
    return out


def pool(kind, work, jobs=4):
    def go():
        with kind(max_workers=jobs) as p:
            return list(p.map(work, _args(work)))
    return go


def _args(work): return [2_500_000] * 4 if work is cpu_work else [0.25] * 4


def main():
    serial = lambda work: lambda: [work(a) for a in _args(work)]
    runs = {"cpu_serial": serial(cpu_work), "cpu_threads": pool(ThreadPoolExecutor, cpu_work), "cpu_processes": pool(ProcessPoolExecutor, cpu_work),
            "wait_serial": serial(wait_work), "wait_threads": pool(ThreadPoolExecutor, wait_work)}
    out = []
    for name, fn in runs.items():
        out.append(dict(name=name, seconds=timed(fn))); print(name, statistics.median(out[-1]["seconds"]), out[-1]["seconds"])
    gil = getattr(sys, "_is_gil_enabled", lambda: True)()
    env = dict(python=platform.python_version(), gil_enabled=gil, cpus=os.cpu_count(), classification="EXECUTED")
    path = Path(__file__).resolve().parents[2] / "evidence" / "PY-01" / "metrics.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(dict(environment=env, notes={"Jobs": 4}, runs=out), indent=1) + "\n")


if __name__ == "__main__":
    main()
