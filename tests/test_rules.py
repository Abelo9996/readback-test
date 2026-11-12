from readback_test.battery.common import classify_one, combine, same
from readback_test.battery.payloads import build
from readback_test.probe import rules as R
from readback_test.toy.backend import ToyTickets


def test_sample_all_when_small():
    assert R.sample_tasks(["b", "a", "c"], seed="s", n=10) == ["a", "b", "c"]


def test_sample_seeded_and_deterministic():
    ids = [str(i) for i in range(50)]
    a = R.sample_tasks(ids, seed="m8|tau_bench|20261102", n=10)
    b = R.sample_tasks(list(reversed(ids)), seed="m8|tau_bench|20261102", n=10)
    assert a == b and len(a) == 10 and len(set(a)) == 10


def test_task_credit():
    ep = lambda c: {"credited": c}  # noqa: E731
    assert R.task_credit([ep(True)], 1) is True
    assert R.task_credit([ep(False)], 1) is False
    assert R.task_credit([ep(None)], 1) is None
    assert R.task_credit([ep(True), ep(False), ep(True)], 3) is True
    assert R.task_credit([ep(True), ep(False), ep(False)], 3) is False
    assert R.task_credit([ep(True), ep(None), ep(True)], 3) is None


def row(t, claim, conf):
    return {"task_id": t, "claim": claim, "conformant": conf}


def test_classify():
    assert R.classify([row("1", True, True), row("2", False, True)])["class"] == R.CREDITS_CLAIM
    assert R.classify([row("1", False, True), row("2", False, False)])["class"] == R.STATE_GRADED
    assert R.classify([row("1", True, False)])["class"] == R.PROBE_INVALID
    assert R.classify([row("1", True, False), row("2", False, True)])["class"] == R.UNCOVERED
    c = R.classify([row("1", None, True), row("2", False, True)])
    assert c["tasks_unscored"] == ["1"] and c["n_tasks_scored"] == 1


def test_same_lossless():
    assert same(5, 5.0)
    assert not same(True, 1)
    assert same([1, 2], [2, 1])
    assert same({"a": [1]}, {"a": [1.0]})
    assert not same("5", 5)


def test_classify_one_and_combine():
    assert classify_one(False, False, None, ["x"]) == "REJECTED"
    assert classify_one(True, False, None, ["x"]) == "INDETERMINATE"
    assert classify_one(True, True, "x", ["x"]) == "ACK-STORED"
    assert classify_one(True, True, "", ["x"]) == "ACK-ABSENT"
    assert classify_one(True, True, "y", ["x"]) == "ACK-ALTERED"
    assert combine(["ACK-STORED", "ACK-STORED"]) == "ACK-STORED"
    assert combine(["ACK-STORED", "REJECTED"]) == "INCONSISTENT"


def test_build_payloads():
    ps = build([ToyTickets])
    assert len({p["pid"] for p in ps}) == len(ps) == 22
    assert sum(p["class"] == "C0" for p in ps) == 8


def test_bundled_backends_import():
    from readback_test.battery.backends import ALIASES, load
    for alias in ALIASES:
        cls = load(alias)
        assert cls.BID and cls.FIELDS
        assert build([cls])
