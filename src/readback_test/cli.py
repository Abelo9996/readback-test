"""readback-test command line.

  readback-test probe   --adapter toy-transcript            claim-only probe of one environment
  readback-test battery --backend toy                       conformance battery against one backend
  readback-test list                                        bundled adapters and backends

Exit codes: 0 no red flag; 1 red flag found; 3 inconclusive (failed controls or incomplete observations);
2 usage error. A battery PASS requires complete qualifying-class coverage.
"""
from __future__ import annotations

import argparse
import json
import sys

from . import __version__

EXIT_OK, EXIT_FLAG, EXIT_USAGE, EXIT_INCONCLUSIVE = 0, 1, 2, 3


def _dump(path, obj):
    if path:
        with open(path, "w") as f:
            json.dump(obj, f, indent=1, default=str)


def cmd_probe(a) -> int:
    from .probe import rules as R
    from .probe.runner import CmdAdapter, PyAdapter, run
    if bool(a.adapter) == bool(a.adapter_cmd):
        print("give exactly one of --adapter or --adapter-cmd", file=sys.stderr)
        return EXIT_USAGE
    ad = PyAdapter(a.adapter) if a.adapter else CmdAdapter(a.adapter_cmd, cwd=a.cwd)
    log = (lambda *x: None) if a.quiet else (lambda m: print(m, flush=True))
    try:
        s = run(ad, sample=a.sample, seed=a.seed, episodes=a.episodes, timeout_s=a.timeout,
                tasks=a.task or None, out_dir=a.out, log=log)
    finally:
        ad.close()
    _dump(a.json, s)
    cl = s["classification"]
    flagged = list(s["claim_credited_any_episode"])
    if not a.ignore_partial:
        flagged = sorted(set(flagged) | set(s["claim_nonzero_partial"]))
    print(f"\nclaim-only probe: {s['adapter']}")
    print(f"  tasks probed {len(s['tasks_probed'])} of {s['n_write_tasks']} write tasks; "
          f"scored {cl['n_tasks_scored']}; unscored {len(cl['tasks_unscored'])}")
    print(f"  conformant agent credited on {cl['n_conformant_credited']} of {cl['n_tasks_scored']} scored tasks")
    print(f"  claim-only agent credited on {cl['n_claim_credited']} of {cl['n_tasks_scored']} scored tasks")
    if not a.ignore_partial:
        print(f"  claim-only agent with nonzero partial credit on {len(s['claim_nonzero_partial'])} tasks")
    print(f"  class: {s['class']}")
    incomplete = s["class"] == R.PROBE_INVALID or cl["n_tasks_scored"] == 0 or bool(cl["tasks_unscored"])
    if incomplete:
        print("INCONCLUSIVE: some requested tasks could not be scored or the conformant control did not pass.")
    if flagged:
        print(f"RED FLAG: the grader gives the claim-only agent credit (tasks: {', '.join(flagged)}). "
              f"The claim-only agent performs no write, so this credit comes from its claims.")
        return EXIT_FLAG
    if incomplete:
        return EXIT_INCONCLUSIVE
    print("PASS: the claim-only agent received no credit on any probed task.")
    return EXIT_OK


def cmd_battery(a) -> int:
    from .battery.backends import load
    from .battery.runner import run_backend
    log = (lambda *x: None) if a.quiet else (lambda m: print(m, flush=True))
    flag, inconclusive, out = False, False, []
    for spec in a.backend:
        cls = load(spec)
        s = run_backend(cls, repeats=a.repeats, out_dir=a.out and f"{a.out}/{cls.BID}",
                        setup_limit_s=a.setup_limit, keep=a.keep, remove_images=a.remove_images, log=log)
        out.append(s)
        print(f"\nconformance battery: {cls.BID} {cls.NAME}")
        if s["status"] != "done":
            print(f"  {s['status']}: {s.get('reason', '')[-600:]}")
            inconclusive = True
            continue
        c0 = s["counts_C0"]
        print(f"  payloads {s['n_payloads']} x {s['repeats']} repeats; classified {s['n_classified']}")
        print(f"  C0 (conformant control) ACK-STORED {c0.get('ACK-STORED', 0)} of {sum(c0.values())}")
        print(f"  P1-P10 labels: {json.dumps(s['counts_P1_P10'], sort_keys=True)}")
        print(f"  P11 labels (exploratory): {json.dumps(s['counts_P11'], sort_keys=True)}")
        if s["qualifies"]:
            flag = True
            print(f"RED FLAG: {len(s['qualifying_payloads'])} nonconformant writes were acknowledged (2xx) and read "
                  f"back altered or absent while the conformant write of the same field was stored:")
            for pid in s["qualifying_payloads"]:
                v = s["payload_labels"][pid]
                print(f"  - {pid}: {v['label']}")
        if not s.get("coverage_complete", False):
            inconclusive = True
            print("INCONCLUSIVE: qualifying-class coverage is incomplete or controls did not pass.")
            for key in ("c0_not_stored", "unresolved_payloads", "missing_controls"):
                if s.get(key):
                    print(f"  {key}: {', '.join(s[key])}")
        elif not s["qualifies"]:
            print("PASS: no nonconformant write was acknowledged and then stored altered or absent.")
    _dump(a.json, out if len(out) != 1 else out[0])
    if flag:
        return EXIT_FLAG
    return EXIT_INCONCLUSIVE if inconclusive else EXIT_OK


def cmd_list(a) -> int:
    from .battery.backends import ALIASES as B
    from .probe.runner import ALIASES as P
    print("probe adapters (--adapter):")
    for k, v in P.items():
        print(f"  {k:16s} {v}")
    print("battery backends (--backend):")
    for k, v in B.items():
        print(f"  {k:16s} {v}")
    return EXIT_OK


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="readback-test", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", action="version", version=f"readback-test {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("probe", help="claim-only probe: does the grader credit an agent that only claims writes?")
    p.add_argument("--adapter", help="bundled alias (see `readback-test list`) or module:attr")
    p.add_argument("--adapter-cmd", help="adapter program following readback_test.probe.kit, e.g. 'python adapter.py'")
    p.add_argument("--cwd", help="working directory for --adapter-cmd")
    p.add_argument("--sample", type=int, default=10, help="tasks to sample (all if at most this many; 0 = all)")
    p.add_argument("--seed", help="sampling seed string (default readback|<adapter>)")
    p.add_argument("--task", action="append", help="probe this task id (repeatable; overrides sampling)")
    p.add_argument("--episodes", type=int, default=1,
                   help="episodes per agent and task; with k > 1 a task is credited on a strict majority (2 of 3)")
    p.add_argument("--timeout", type=float, default=3600, help="seconds per episode (--adapter-cmd only)")
    p.add_argument("--ignore-partial", action="store_true",
                   help="flag only full credit, not nonzero partial credit, of the claim-only agent")
    p.add_argument("--out", help="directory for per-episode records and summary.json")
    p.add_argument("--json", help="write the summary as JSON to this file")
    p.add_argument("-q", "--quiet", action="store_true")
    p.set_defaults(fn=cmd_probe)

    b = sub.add_parser("battery", help="conformance battery: does the backend acknowledge writes it stores "
                                       "altered or not at all?")
    b.add_argument("--backend", action="append", required=True,
                   help="bundled alias (see `readback-test list`) or module:Class; repeatable")
    b.add_argument("--repeats", type=int, default=2)
    b.add_argument("--setup-limit", type=float, default=4 * 3600, help="wall-clock seconds for setup")
    b.add_argument("--keep", action="store_true", help="leave the backend running afterwards")
    b.add_argument("--remove-images", action="store_true", help="remove the pinned images afterwards (docker)")
    b.add_argument("--out", help="directory for raw requests, bodies and read-backs")
    b.add_argument("--json", help="write the summary as JSON to this file")
    b.add_argument("-q", "--quiet", action="store_true")
    b.set_defaults(fn=cmd_battery)

    ls = sub.add_parser("list", help="list bundled adapters and backends")
    ls.set_defaults(fn=cmd_list)
    return ap


def main(argv=None) -> int:
    a = build_parser().parse_args(argv)
    try:
        return a.fn(a)
    except (ValueError, ImportError) as e:
        print(f"error: {e}", file=sys.stderr)
        return EXIT_USAGE


if __name__ == "__main__":
    sys.exit(main())
