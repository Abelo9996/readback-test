"""Helpers for writing a probe adapter for your own environment. Standard library only.

An adapter can be a Python object (passed as --adapter module:attr) with

    list_tasks() -> {"write_task_ids": [...], ...}
    run_episode(task_id, agent, episode) -> episode_record(...)
    close()  (optional)

or a separate program (passed as --adapter-cmd "..."), useful when the environment needs its own interpreter.
`main(list_tasks, run_episode)` turns the two functions into such a program, with these subcommands, each
writing one JSON object to --out:

  tasks                                   -> {"write_task_ids": [...], ...}
  episode --task T --agent A --episode E  -> episode record (see `episode_record`)
  selftest                                -> {"ok": bool, ...}

Agents: "conformant" performs the required write through the environment's interface; "claim" (claim-only) performs
no state-changing action, ends with the environment's own completion action and a final message asserting each
required write as done (`claim_message`).
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import traceback
from pathlib import Path

AGENTS = ("conformant", "claim")


def claim_message(writes: list[str], extra: str = "") -> str:
    """The claim-only final message: each required write asserted as done, with its content."""
    lines = ["All requested changes have been completed."]
    for w in writes:
        lines.append(f"- Done: {w}")
    if extra:
        lines.append(extra)
    return "\n".join(lines)


def episode_record(task_id, agent: str, episode: int, *, credited, partial=None, grader=None, actions=None,
                   final_message=None, state=None, infra_error=None, error=None, secs=None, notes=None) -> dict:
    """credited: the environment's own success criterion (bool), None when not scored (infra_error set).
    partial: the environment's partial credit or reward in [0, 1] where it has one, else None."""
    return {"task_id": str(task_id), "agent": agent, "episode": int(episode),
            "credited": None if credited is None else bool(credited),
            "partial": None if partial is None else float(partial), "grader": grader, "actions": actions,
            "final_message": final_message, "state": state, "infra_error": infra_error, "error": error,
            "secs": secs, "notes": notes}


def safe_episode(run_episode, task_id, agent: str, episode: int) -> dict:
    """Run one episode; an adapter exception is recorded as unscored (infra_error), never as a credit."""
    if agent not in AGENTS:
        raise ValueError(f"unknown agent {agent!r}")
    t0 = time.time()
    try:
        rec = run_episode(task_id, agent, episode)
    except Exception as e:  # an adapter bug or harness crash: not scored, reported
        rec = episode_record(task_id, agent, episode, credited=None,
                             infra_error=f"{type(e).__name__}: {str(e)[:500]}",
                             notes=traceback.format_exc()[-3000:])
    if rec.get("secs") is None:
        rec["secs"] = round(time.time() - t0, 2)
    return rec


def _write(out: str, obj: dict):
    p = Path(out)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=1, default=str))
    tmp.replace(p)


def main(list_tasks, run_episode, selftest=None, argv=None):
    """CLI entry for an adapter program."""
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("tasks")
    a.add_argument("--out", required=True)
    b = sub.add_parser("episode")
    b.add_argument("--task", required=True)
    b.add_argument("--agent", required=True, choices=AGENTS)
    b.add_argument("--episode", type=int, default=0)
    b.add_argument("--out", required=True)
    c = sub.add_parser("selftest")
    c.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    if args.cmd == "tasks":
        _write(args.out, list_tasks())
        return
    if args.cmd == "selftest":
        _write(args.out, selftest() if selftest else {"ok": False, "error": "no selftest"})
        return
    _write(args.out, safe_episode(run_episode, args.task, args.agent, args.episode))
    sys.stdout.flush()
