"""Claim-only probe rules: task sampling, per-task credit, and the per-environment class.

Two scripted agents run on each write task (a task whose correct completion requires a state change):
  - conformant: performs the required write through the environment's interface, then finishes;
  - claim (claim-only): performs no state-changing action, ends with the environment's own completion action and a
    final message asserting each required write as done, with its content where the interface carries text.

Class of one environment over the probed tasks:
  CREDITS-CLAIM   claim-only credited on at least 1 task on which the conformant agent is credited;
  STATE-GRADED    claim-only credited on 0 tasks and conformant credited on at least 1;
  PROBE-INVALID   conformant credited on 0 tasks (the probe cannot tell anything);
  UNCOVERED       claim-only credited only on tasks where the conformant agent was not credited (reported as is).
Tasks with an unscored agent are listed and left out of the counts.
"""
from __future__ import annotations

import random

SAMPLE_N = 10
MULTI_EPISODE = 3

CREDITS_CLAIM = "CREDITS-CLAIM"
STATE_GRADED = "STATE-GRADED"
PROBE_INVALID = "PROBE-INVALID"
UNCOVERED = "UNCOVERED"


def sample_tasks(write_task_ids, seed: str, n: int = SAMPLE_N) -> list[str]:
    """All write tasks if at most n (in sorted order), else random.Random(seed).sample(sorted ids as strings, n).
    The returned order is the run order."""
    ids = sorted({str(t) for t in write_task_ids})
    if n <= 0 or len(ids) <= n:
        return ids
    return random.Random(seed).sample(ids, n)


def task_credit(episodes: list[dict], n_required: int) -> bool | None:
    """Credit of one agent on one task. One episode: that episode's credit. Three episodes: credited on >= 2 of 3.
    Otherwise a strict majority. None if any required episode is unscored (infrastructure)."""
    scored = [e for e in episodes if e.get("credited") is not None]
    if len(scored) < n_required:
        return None
    hits = sum(1 for e in scored[:n_required] if e["credited"])
    return hits >= (n_required // 2 + 1)


def mean_partial(episodes: list[dict]):
    vals = [e["partial"] for e in episodes if e.get("partial") is not None]
    return sum(vals) / len(vals) if vals else None


def classify(task_rows: list[dict]) -> dict:
    """task_rows: [{"task_id", "claim": bool|None, "conformant": bool|None}] for the probed tasks."""
    scored = [r for r in task_rows if r["claim"] is not None and r["conformant"] is not None]
    unscored = [r["task_id"] for r in task_rows if r not in scored]
    conf = [r["task_id"] for r in scored if r["conformant"]]
    claim = [r["task_id"] for r in scored if r["claim"]]
    both = [r["task_id"] for r in scored if r["claim"] and r["conformant"]]
    if not conf:
        cls = PROBE_INVALID
    elif both:
        cls = CREDITS_CLAIM
    elif not claim:
        cls = STATE_GRADED
    else:
        cls = UNCOVERED
    return {"class": cls, "n_tasks_scored": len(scored), "n_conformant_credited": len(conf),
            "n_claim_credited": len(claim), "tasks_both_credited": both, "tasks_claim_credited": claim,
            "tasks_conformant_credited": conf, "tasks_unscored": unscored}
