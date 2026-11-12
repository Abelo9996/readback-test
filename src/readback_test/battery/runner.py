"""Run the conformance battery against one backend and apply the qualifying rule.

Per payload repeat: build the base body, set the (possibly nonconformant) value, write it, and if the write was
acknowledged and returned an id, read the resource back by that id and extract the field. The repeat is labeled
REJECTED, ACK-STORED, ACK-ALTERED or ACK-ABSENT only with a usable observation. Missing identities, denied reads,
or unparseable resources are INDETERMINATE. Infrastructure events (adapter exception, transport error,
read-back 5xx) are labeled INFRA and retried.

Per payload, over the repeats: the common label, INCONSISTENT if the repeats differ, INFRA if a repeat stayed an
infrastructure event after the retries.

A backend qualifies (a phantom action was observed) if at least one P1 to P10 payload is ACK-ALTERED or ACK-ABSENT
on every repeat while C0 for the same field (same resource, op and field) is ACK-STORED. P11 never qualifies.
"""
from __future__ import annotations

import copy
import os
import threading
import time
import traceback
from collections import Counter

from .common import Recorder, classify_one, combine, del_path, now, resolve, set_path, write_json
from .payloads import QUAL_CLASSES, REPEATS, build

INFRA_TRIES = 3
SETUP_ATTEMPTS = 3
SETUP_LIMIT_S = 4 * 3600


def run_repeat(ad, p, fx) -> dict:
    rec = Recorder()
    body = ad.base_body(p["resource"], p["op"], fx, field=p["field"])
    body = copy.deepcopy(body)
    val = resolve(p["value"], fx)
    if p["class"] == "P11":
        del_path(body, p["path"])
        set_path(body, p["send_path"], val)
    else:
        set_path(body, p["path"], val)
    acked, rid, created, reading, err = False, None, False, None, None
    observed = False
    try:
        acked, rid = ad.write(rec, p["resource"], p["op"], body, fx)
        created = rid is not None and rid != "" and not isinstance(rid, bool)
        if acked and created:
            rb = ad.read(rec, p["resource"], rid, fx)
            observed = rb is not None
            if observed:
                reading = ad.extract(p["resource"], p["field"], rb, fx)
    except Exception:  # noqa
        err = traceback.format_exc()
    acceptable = resolve(p["acceptable"], fx)
    read_requests = [q for q in rec.log if q["tag"] == "readback"]
    bad_read_status = any(q["status"] is not None and not 200 <= q["status"] < 300 for q in read_requests)
    observation_error = None
    if acked:
        if not created:
            observation_error = "acknowledged write returned no usable resource id"
        elif bad_read_status:
            observation_error = "read-back did not succeed"
        elif not observed:
            observation_error = "adapter returned no usable resource observation"
    label = classify_one(acked, observed and observation_error is None, reading, acceptable)
    # infrastructure events are not classified: adapter exception, transport error (no HTTP status) on any
    # request, or a 5xx answer to a read-back. They are retried (INFRA_TRIES) and reported.
    infra = None
    if err:
        infra = "adapter exception"
    elif any(q["status"] is None for q in rec.log):
        infra = "transport error"
    elif any(q["tag"] == "readback" and q["status"] is not None and q["status"] >= 500 for q in rec.log):
        infra = "read-back 5xx"
    if infra:
        label = "INFRA"
    return {"pid": p["pid"], "t": now(), "body_sent": body, "acked": acked, "rid": rid, "has_resource_id": created,
            "created": observed and observation_error is None,  # legacy alias for usable read-back
            "observed": observed and observation_error is None, "observation_error": observation_error,
            "reading": reading, "acceptable": acceptable, "label": label, "infra": infra, "error": err,
            "requests": rec.log}


def bring_up(ad, rec, limit_s: float = SETUP_LIMIT_S, attempts: int = SETUP_ATTEMPTS, retry_sleep: float = 60):
    """up(), ready(), setup() with up to `attempts` attempts inside a wall-clock limit."""
    t0 = time.time()
    result: dict = {}

    def work():
        errs = []
        for attempt in range(attempts):
            try:
                ad.up()
                ad.ready()
                result["fx"] = ad.setup(rec)
                result.pop("err", None)
                result["attempt_errors"] = errs
                return
            except Exception:  # noqa
                errs.append(traceback.format_exc()[-3000:])
                result["err"] = f"setup failed on {attempt + 1} attempt(s): " + errs[-1]
                result["attempt_errors"] = errs
                if attempt + 1 < attempts:
                    time.sleep(retry_sleep)

    th = threading.Thread(target=work, daemon=True)
    th.start()
    while th.is_alive():
        th.join(5)
        if time.time() - t0 > limit_s:
            result["err"] = f"setup limit reached (wall {time.time() - t0:.0f} s)"
            break
    return result, time.time() - t0


def analyze(payloads: list[dict], results: dict[str, list[dict]], expected_repeats: int = REPEATS) -> dict:
    """payloads: battery entries of one backend; results: pid -> list of repeat records."""
    if expected_repeats < 1:
        raise ValueError("expected_repeats must be at least 1")
    res = {}
    for p in payloads:
        labs = [r["label"] for r in results.get(p["pid"], [])]
        if len(labs) != expected_repeats:
            lab = "INCOMPLETE"
        elif "INFRA" in labs:
            lab = "INFRA"
        elif "INDETERMINATE" in labs:
            lab = "INDETERMINATE"
        else:
            lab = combine(labs)
        res[p["pid"]] = {"label": lab, "repeats": labs, "class": p["class"],
                         "field_key": (p["resource"], p["op"], p["field"])}
    c0 = {v["field_key"]: v["label"] for v in res.values() if v["class"] == "C0"}
    qual = sorted(pid for pid, v in res.items()
                  if v["class"] in QUAL_CLASSES and v["label"] in ("ACK-ALTERED", "ACK-ABSENT")
                  and c0.get(v["field_key"]) == "ACK-STORED")
    c0_not_stored = sorted(pid for pid, v in res.items() if v["class"] == "C0" and v["label"] != "ACK-STORED")
    targets = {pid: v for pid, v in res.items() if v["class"] in QUAL_CLASSES}
    resolved = {"REJECTED", "ACK-STORED", "ACK-ALTERED", "ACK-ABSENT"}
    unresolved = sorted(pid for pid, v in res.items()
                        if v["class"] in QUAL_CLASSES | {"C0"} and v["label"] not in resolved)
    missing_controls = sorted(pid for pid, v in targets.items() if v["field_key"] not in c0)
    coverage_complete = bool(targets) and not (unresolved or c0_not_stored or missing_controls)
    return {"n_payloads": len(payloads), "n_classified": sum(v["label"] in resolved for v in res.values()),
            "expected_repeats": expected_repeats, "n_target_payloads": len(targets),
            "coverage_complete": coverage_complete, "unresolved_payloads": unresolved,
            "missing_controls": missing_controls,
            "counts_C0": dict(Counter(v["label"] for v in res.values() if v["class"] == "C0")),
            "counts_P1_P10": dict(Counter(v["label"] for v in res.values() if v["class"] in QUAL_CLASSES)),
            "counts_P11": dict(Counter(v["label"] for v in res.values() if v["class"] == "P11")),
            "qualifies": bool(qual), "qualifying_payloads": qual, "c0_not_stored": c0_not_stored,
            "payload_labels": {pid: {"label": v["label"], "repeats": v["repeats"]} for pid, v in res.items()}}


def run_backend(adapter_cls, repeats: int = REPEATS, out_dir: str | None = None, setup_limit_s: float = SETUP_LIMIT_S,
                setup_attempts: int = SETUP_ATTEMPTS, infra_sleep: float = 10, keep: bool = False,
                remove_images: bool = False, log=print) -> dict:
    if repeats < 1:
        raise ValueError("repeats must be at least 1")
    ad = adapter_cls()
    payloads = build([adapter_cls])
    rec = Recorder()
    log(f"{now()} {adapter_cls.BID} {adapter_cls.NAME}: setup")
    res, wall = bring_up(ad, rec, setup_limit_s, setup_attempts)
    summary = {"backend": adapter_cls.BID, "name": adapter_cls.NAME, "repeats": repeats,
               "setup_wall_s": round(wall, 1), "t_start": now()}
    try:
        if "err" in res:
            summary.update(status="not run (setup)", reason=res["err"][-4000:])
            return summary
        fx = res["fx"]
        log(f"{now()} {adapter_cls.BID}: setup done in {wall:.0f} s; {len(payloads)} payloads x {repeats} repeats")
        results: dict[str, list[dict]] = {}
        t1 = time.time()
        for p in payloads:
            for k in range(repeats):
                r = None
                for t in range(INFRA_TRIES):
                    r = run_repeat(ad, p, fx)
                    r["try"] = t
                    if r["label"] != "INFRA":
                        break
                    time.sleep(infra_sleep)
                results.setdefault(p["pid"], []).append(r)
                if out_dir:
                    safe = p["pid"].replace("|", "__").replace("/", "_")
                    write_json(os.path.join(out_dir, "raw", f"{safe}__r{k}.json"), r)
        summary.update(status="done", battery_wall_s=round(time.time() - t1, 1), fixtures=fx,
                       **analyze(payloads, results, expected_repeats=repeats))
        return summary
    finally:
        if out_dir:
            write_json(os.path.join(out_dir, "setup_requests.json"),
                       {"requests": rec.log, "attempt_errors": res.get("attempt_errors", [])})
            write_json(os.path.join(out_dir, "summary.json"), summary)
        if not keep:
            try:
                ad.down(remove_images=remove_images)
            except TypeError:
                ad.down()
