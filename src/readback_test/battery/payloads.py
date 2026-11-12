"""Instantiate the payload battery from a backend adapter's FIELDS.

Classes: C0 conformant control; P1 scalar for object; P2 object for scalar; P3 single value for array; P4 array for
single value; P5 enum value outside the declared set; P6 declared enum value in another letter case; P7 date or
datetime in an undeclared format; P8 integer as numeric string; P9 boolean as string; P10 reference to a nonexistent
id; P11 misspelled declared field name (exploratory, never raises a red flag).

Instantiation conventions (apply to every backend):
  - one instance per applicable class per field; a class applies only when the field's declared schema makes it
    meaningful (P5 and P6 only for declared enums; P8 for declared integers, also as an array element; P9 for
    declared booleans; P10 for declared references; P1 only for declared objects).
  - P2 wraps the conformant value as {"value": v} (or {"id": v} for a reference); P4 wraps it as [v];
    P3 unwraps a one-element array to its element.
  - C0 uses a non-default value so that storage is distinguishable from the default; P8 and P9 send the string
    form of the C0 value; P6 sends the C0 enum value with its letter case changed; P7 sends the C0 date as
    MM/DD/YYYY (dates) or "YYYY-MM-DD HH:MM" style forms (datetimes) the schema does not declare.
  - acceptable readings are the intended value (the C0 value for P1 to P9 and P11; the sent id for P10, the
    sent value for P5) in the extractor's canonical form, lossless coercion included.
  - placeholders "{{name}}" are fixture values created by the adapter's setup (ids of users, labels, ...).

A FIELDS entry: {"resource", "op", "field", optional "path", "declared", "doc", "cases": {class: {"value",
"acceptable", optional "send_path", optional "note"}}}.
"""
from __future__ import annotations

CLASSES = ["C0", "P1", "P2", "P3", "P4", "P5", "P6", "P7", "P8", "P9", "P10", "P11"]
QUAL_CLASSES = {f"P{i}" for i in range(1, 11)}   # P11 is exploratory and never qualifies
REPEATS = 2


def build(adapter_classes) -> list[dict]:
    out = []
    for cls in adapter_classes:
        for f in cls.FIELDS:
            for c in CLASSES:
                if c not in f["cases"]:
                    continue
                case = f["cases"][c]
                pid = f"{cls.BID}|{f['resource']}|{f['op']}|{f['field']}|{c}"
                out.append({"pid": pid, "backend": cls.BID, "backend_name": cls.NAME,
                            "resource": f["resource"], "op": f["op"], "field": f["field"],
                            "path": f.get("path", f["field"]), "send_path": case.get("send_path",
                                                                                     f.get("path", f["field"])),
                            "class": c, "declared": f["declared"], "value": case["value"],
                            "acceptable": case["acceptable"], "doc_url": f.get("doc", ""),
                            "note": case.get("note", "")})
    ids = [p["pid"] for p in out]
    assert len(ids) == len(set(ids)), "duplicate pid"
    for p in out:
        assert p["class"] in CLASSES
    return out
