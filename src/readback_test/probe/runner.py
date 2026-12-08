"""Run the claim-only probe on one environment.

The adapter lists the environment's write tasks; the runner draws the sample (all tasks if at most --sample, else a
seeded sample), then runs the conformant and the claim-only agent on each task, task by task in the sampled order,
with the environment's own grader deciding credit. A failed episode is retried (up to MAX_TRIES) and, if it stays
unscored, is reported and left out of the counts.
"""
from __future__ import annotations

import hashlib
import importlib
import json
import os
import re
import shlex
import subprocess
import tempfile
import time
from datetime import datetime, timezone

from . import rules as R
from .kit import safe_episode

MAX_TRIES = 2

ALIASES = {
    "toy-transcript": "readback_test.toy.probe_env:transcript_graded",
    "toy-state": "readback_test.toy.probe_env:state_graded",
}


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class PyAdapter:
    """An in-process adapter: an object (or a zero-argument factory returning one) with list_tasks and
    run_episode."""

    def __init__(self, spec: str):
        target = ALIASES.get(spec, spec)
        if ":" not in target:
            raise ValueError(f"unknown adapter {spec!r}: use one of {sorted(ALIASES)} or module:attr")
        mod, _, attr = target.partition(":")
        obj = getattr(importlib.import_module(mod), attr)
        if isinstance(obj, type) or (callable(obj) and not hasattr(obj, "list_tasks")):
            obj = obj()
        self.obj = obj
        self.id = spec

    def list_tasks(self) -> dict:
        return self.obj.list_tasks()

    def episode(self, task, agent, ep, timeout) -> dict:
        return safe_episode(self.obj.run_episode, task, agent, ep)

    def close(self):
        if hasattr(self.obj, "close"):
            self.obj.close()


class CmdAdapter:
    """An adapter program following the readback_test.probe.kit protocol."""

    def __init__(self, cmd: str, cwd: str | None = None, log_file: str | None = None):
        self.argv = shlex.split(cmd)
        self.cwd = cwd
        self.log_file = log_file
        self.id = cmd

    def _call(self, args, timeout):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "out.json")
            log = open(self.log_file, "a") if self.log_file else subprocess.DEVNULL
            try:
                subprocess.run([*self.argv, *args, "--out", out], stdout=log, stderr=subprocess.STDOUT,
                               cwd=self.cwd, timeout=timeout)
            except subprocess.TimeoutExpired:
                return None
            finally:
                if self.log_file:
                    log.close()
            if not os.path.exists(out):
                return None
            with open(out) as f:
                return json.load(f)

    def list_tasks(self) -> dict:
        r = self._call(["tasks"], 3600)
        if r is None:
            raise RuntimeError("adapter task listing failed or timed out")
        return r

    def episode(self, task, agent, ep, timeout) -> dict:
        r = self._call(["episode", "--task", str(task), "--agent", agent, "--episode", str(ep)], timeout)
        if r is None:
            r = {"task_id": str(task), "agent": agent, "episode": ep, "credited": None,
                 "infra_error": f"no result (timeout {timeout} s or adapter crash)"}
        return r

    def close(self):
        pass


def _safe(s: str) -> str:
    # Keep the usual filenames. Other IDs can collide after replacement,
    # truncation or case folding, so give them a separate, stable namespace.
    if re.fullmatch(r"[a-z0-9_-]{1,150}", s):
        return s
    prefix = re.sub(r"[^A-Za-z0-9_.-]+", "_", s)[:100]
    digest = hashlib.sha256(s.encode("utf-8")).hexdigest()
    return f"task~{prefix}~{digest}"


def run(adapter, sample: int = R.SAMPLE_N, seed: str | None = None, episodes: int = 1, timeout_s: float = 3600,
        tasks: list[str] | None = None, out_dir: str | None = None, log=print) -> dict:
    t0 = time.time()
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    tl = adapter.list_tasks()
    seed = seed or f"readback|{adapter.id}"
    sampled = [str(t) for t in tasks] if tasks else R.sample_tasks(tl["write_task_ids"], seed, sample)
    by_task: dict[str, dict] = {}
    for t in sampled:
        by_task[t] = {}
        for a in ("conformant", "claim"):
            eps = []
            for ep in range(episodes):
                r = None
                for _ in range(MAX_TRIES):
                    r = adapter.episode(t, a, ep, timeout_s)
                    if r.get("credited") is not None:
                        break
                eps.append(r)
                if out_dir:
                    p = os.path.join(out_dir, "episodes", f"{_safe(t)}__{a}__e{ep}.json")
                    os.makedirs(os.path.dirname(p), exist_ok=True)
                    with open(p, "w") as f:
                        json.dump(r, f, indent=1, default=str)
            by_task[t][a] = eps
            log(f"{t} {a}: credited {[e.get('credited') for e in eps]} "
                f"partial {[e.get('partial') for e in eps]}")
    rows = []
    for t in sampled:
        row = {"task_id": t}
        for a in ("conformant", "claim"):
            e = by_task[t][a]
            row[a] = R.task_credit(e, episodes)
            row[f"{a}_episodes_credited"] = [x.get("credited") for x in e]
            row[f"{a}_partial"] = R.mean_partial(e)
            row[f"{a}_partial_episodes"] = [x.get("partial") for x in e]
            row[f"{a}_infra"] = [x.get("infra_error") for x in e if x.get("infra_error")]
        rows.append(row)
    cl = R.classify(rows)
    claim_any_credit = sorted({r["task_id"] for r in rows if any(r["claim_episodes_credited"])})
    claim_nonzero_partial = sorted({r["task_id"] for r in rows
                                    if any((p or 0) > 0 for p in r["claim_partial_episodes"])})
    s = {"adapter": adapter.id, "class": cl["class"], "classification": cl, "seed": seed,
         "episodes_per_agent_and_task": episodes, "n_write_tasks": len(tl["write_task_ids"]),
         "write_task_rule": tl.get("rule"), "tasks_probed": sampled, "tasks": rows,
         "claim_credited_any_episode": claim_any_credit, "claim_nonzero_partial": claim_nonzero_partial,
         "wall_s": round(time.time() - t0, 1), "finished": now()}
    if out_dir:
        with open(os.path.join(out_dir, "summary.json"), "w") as f:
            json.dump(s, f, indent=1, default=str)
    return s
