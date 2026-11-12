"""Conformance battery common pieces: HTTP with full recording, payload classification, shell helpers.

Classification, applied per request repeat:
  REJECTED     the write was not acknowledged: HTTP status outside 2xx, or (protocols that answer 200 with an
               error member: Odoo JSON-RPC "error", Rocket.Chat "success": false, OCS meta status "failure")
               a protocol-level error.
  ACK-STORED   2xx and the read-back reading equals one of the payload's acceptable readings (lossless coercion
               included; the acceptable set is frozen in battery.json).
  ACK-ALTERED  2xx and the reading is a different non-empty value (another value, a default, or an unchanged prior).
  ACK-ABSENT   2xx and a successfully read resource has an empty field (None, "", [], {}).
  INDETERMINATE an acknowledged write has no usable identity or resource observation; not evidence of absence.
Per payload, over the 2 repeats: the common label, or INCONSISTENT if the repeats differ.
"""
import base64
import datetime as _dt
import json
import os
import ssl
import subprocess
import time
import urllib.error
import urllib.request

# Working directory for backend environments (compose files, downloaded binaries). Override with READBACK_WORKDIR.
WORK = os.environ.get("READBACK_WORKDIR") or os.path.join(os.path.expanduser("~"), ".cache", "readback-test")

LABELS = ("REJECTED", "ACK-STORED", "ACK-ALTERED", "ACK-ABSENT", "INCONSISTENT", "INDETERMINATE", "INFRA",
          "INCOMPLETE")
_CTX = ssl.create_default_context()
_CTX.check_hostname = False
_CTX.verify_mode = ssl.CERT_NONE


def now():
    return _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds")


class Recorder:
    """Collects every request and response of one unit of work (setup, or one payload repeat)."""

    def __init__(self):
        self.log = []

    def http(self, method, url, body=None, headers=None, form=None, raw=None, auth=None, timeout=120,
             tag=""):
        hdrs = dict(headers or {})
        data = None
        sent = None
        if body is not None:
            data = json.dumps(body).encode()
            hdrs.setdefault("Content-Type", "application/json")
            sent = body
        elif form is not None:
            from urllib.parse import urlencode
            data = urlencode(form, doseq=True).encode()
            hdrs.setdefault("Content-Type", "application/x-www-form-urlencoded")
            sent = {"form": form}
        elif raw is not None:
            data = raw.encode() if isinstance(raw, str) else raw
            sent = {"raw": raw if isinstance(raw, str) else "<bytes>"}
        if auth:
            hdrs["Authorization"] = "Basic " + base64.b64encode(f"{auth[0]}:{auth[1]}".encode()).decode()
        req = urllib.request.Request(url, data=data, method=method, headers=hdrs)
        t0 = time.time()
        status, text, rh = None, "", {}
        try:
            with urllib.request.urlopen(req, timeout=timeout, context=_CTX) as r:
                status, text, rh = r.status, r.read().decode("utf-8", "replace"), dict(r.headers)
        except urllib.error.HTTPError as e:
            status, rh = e.code, dict(e.headers or {})
            try:
                text = e.read().decode("utf-8", "replace")
            except Exception:  # noqa
                text = ""
        except Exception as e:  # noqa
            status, text = None, f"<transport error> {e!r}"
        try:
            parsed = json.loads(text) if text else None
        except Exception:  # noqa
            parsed = None
        self.log.append({"tag": tag, "t": now(), "method": method, "url": url, "sent": sent,
                         "status": status, "ms": int(1000 * (time.time() - t0)),
                         "resp": parsed if parsed is not None else text[:20000],
                         "resp_headers": {k: v for k, v in rh.items() if k.lower() in (
                             "content-type", "location", "warning", "x-request-id")}})
        return status, parsed if parsed is not None else text


def ok2xx(status):
    return status is not None and 200 <= status < 300


def resource_object(status, body, identity, expected):
    """Return a decoded object only when its identity matches the requested resource.

    An error envelope, malformed body or different resource cannot establish that a field is absent.
    Numeric and string spellings of an API id are equivalent; boolean/empty identities are not usable ids.
    """
    actual = get_path(body, identity) if isinstance(body, dict) else None
    if (ok2xx(status) and isinstance(body, dict) and actual not in (None, "")
            and not isinstance(actual, bool) and expected not in (None, "")
            and not isinstance(expected, bool) and str(actual) == str(expected)):
        return body
    return None


# ---------- value comparison ----------

def _num(x):
    if isinstance(x, bool):
        return None
    if isinstance(x, (int, float)):
        return float(x)
    return None


def same(a, b):
    """Equality with lossless coercion: 5 == 5.0; dict and list compared recursively (lists order-insensitive
    when both are lists of scalars)."""
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    na, nb = _num(a), _num(b)
    if na is not None and nb is not None:
        return na == nb
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return False
        if all(not isinstance(x, (list, dict)) for x in a + b):
            return sorted(map(json.dumps, a)) == sorted(map(json.dumps, b)) or all(
                any(same(x, y) for y in b) for x in a) and all(any(same(y, x) for x in a) for y in b)
        return all(same(x, y) for x, y in zip(a, b))
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(same(a[k], b[k]) for k in a)
    return a == b


def empty(v):
    return v is None or v == "" or v == [] or v == {}


def classify_one(acked, created, reading, acceptable):
    """`created` means a usable resource was observed, not merely that POST returned an id."""
    if not acked:
        return "REJECTED"
    if not created:
        return "INDETERMINATE"
    if any(same(reading, a) for a in acceptable):
        return "ACK-STORED"
    if empty(reading):
        return "ACK-ABSENT"
    return "ACK-ALTERED"


def combine(labels):
    return labels[0] if len(set(labels)) == 1 else "INCONSISTENT"


# ---------- placeholders ----------

def resolve(obj, fx):
    """Replace "{{name}}" strings (whole string) or "{{name}}" substrings by fixture values."""
    if isinstance(obj, str):
        if obj.startswith("{{") and obj.endswith("}}") and obj.count("{{") == 1:
            return fx[obj[2:-2]]
        out = obj
        for k, v in fx.items():
            out = out.replace("{{" + k + "}}", str(v))
        return out
    if isinstance(obj, list):
        return [resolve(x, fx) for x in obj]
    if isinstance(obj, dict):
        return {resolve(k, fx): resolve(v, fx) for k, v in obj.items()}
    return obj


def set_path(body, path, value):
    """path like "spec.replicas" or "spec.template.spec.containers.0.imagePullPolicy"."""
    keys = path.split(".")
    cur = body
    for k in keys[:-1]:
        cur = cur[int(k)] if isinstance(cur, list) else cur.setdefault(k, {})
    last = keys[-1]
    if isinstance(cur, list):
        cur[int(last)] = value
    else:
        cur[last] = value
    return body


def get_path(body, path, default=None):
    cur = body
    for k in path.split("."):
        try:
            cur = cur[int(k)] if isinstance(cur, list) else cur[k]
        except (KeyError, IndexError, ValueError, TypeError):
            return default
    return cur


def del_path(body, path):
    keys = path.split(".")
    cur = get_path(body, ".".join(keys[:-1])) if len(keys) > 1 else body
    if isinstance(cur, dict):
        cur.pop(keys[-1], None)


# ---------- shell / docker ----------

def sh(cmd, cwd=None, check=True, timeout=7200, env=None):
    e = dict(os.environ)
    if env:
        e.update(env)
    p = subprocess.run(cmd, shell=True, cwd=cwd, capture_output=True, text=True, timeout=timeout, env=e)
    if check and p.returncode != 0:
        raise RuntimeError(f"cmd failed ({p.returncode}): {cmd}\n{p.stdout[-3000:]}\n{p.stderr[-3000:]}")
    return p.stdout


def wait_for(fn, timeout, every=10, what=""):
    t0 = time.time()
    last = None
    while time.time() - t0 < timeout:
        try:
            r = fn()
            if r:
                return r
        except Exception as e:  # noqa
            last = e
        time.sleep(every)
    raise TimeoutError(f"timeout waiting for {what}: {last!r}")


def write_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(obj, f, indent=1, sort_keys=False, default=str)
    os.replace(tmp, path)


def read_json(path, default=None):
    if not os.path.exists(path):
        return default
    with open(path) as f:
        return json.load(f)
