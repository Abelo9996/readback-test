import json
import shlex
import sys

from readback_test.battery.runner import run_backend
from readback_test.cli import main
from readback_test.probe.kit import episode_record
from readback_test.toy.backend import StrictToyTickets, ToyTickets


def test_battery_lenient_flags_phantom_writes(tmp_path):
    s = run_backend(ToyTickets, out_dir=str(tmp_path), log=lambda m: None)
    assert s["status"] == "done"
    assert s["counts_C0"] == {"ACK-STORED": 8}
    assert s["qualifying_payloads"] == [
        "TOY|tickets|create|assignee_id|P10",
        "TOY|tickets|create|due_date|P7",
        "TOY|tickets|create|labels|P3",
        "TOY|tickets|create|priority|P5",
    ]
    assert s["payload_labels"]["TOY|tickets|create|due_date|P7"]["label"] == "ACK-ALTERED"
    # P11 is exploratory: labeled but never qualifying
    assert s["payload_labels"]["TOY|tickets|create|description|P11"]["label"] == "ACK-ABSENT"
    raw = json.loads((tmp_path / "raw" / "TOY__tickets__create__due_date__P7__r0.json").read_text())
    assert raw["reading"] == "2027-05-03" and raw["acked"] is True


def test_battery_strict_passes():
    s = run_backend(StrictToyTickets, log=lambda m: None)
    assert s["qualifies"] is False
    assert s["counts_P1_P10"] == {"REJECTED": 13}


def test_cli_exit_codes(tmp_path, capsys):
    assert main(["battery", "--backend", "toy", "-q"]) == 1
    assert main(["battery", "--backend", "toy-strict", "-q"]) == 0
    assert main(["probe", "--adapter", "toy-transcript", "-q"]) == 1
    out = tmp_path / "s.json"
    assert main(["probe", "--adapter", "toy-state", "-q", "--json", str(out)]) == 0
    s = json.loads(out.read_text())
    assert s["class"] == "STATE-GRADED" and s["classification"]["n_conformant_credited"] == 6
    assert main(["battery", "--backend", "no-such-backend"]) == 2


def test_cli_probe_with_adapter_program():
    cmd = shlex.join([sys.executable, "-m", "readback_test.toy.probe_env", "transcript"])
    assert main(["probe", "--adapter-cmd", cmd, "--sample", "2", "-q"]) == 1


class DistinctTickets:
    ids = ["ticket 1", "ticket_1", "Ticket_1", "ticket" * 30 + "1", "ticket" * 30 + "2"]

    def list_tasks(self):
        return {"write_task_ids": self.ids}

    def run_episode(self, task_id, agent, episode):
        return episode_record(task_id, agent, episode, credited=agent == "conformant")


def test_probe_keeps_each_requested_episode_file(tmp_path):
    assert main(["probe", "--adapter", f"{__name__}:DistinctTickets",
                 "--out", str(tmp_path), "--episodes", "2", "-q"]) == 0
    files = list((tmp_path / "episodes").glob("*.json"))
    records = [json.loads(path.read_text()) for path in files]
    observed = {(r["task_id"], r["agent"], r["episode"]) for r in records}
    expected = {(task, agent, ep) for task in DistinctTickets.ids
                for agent in ("conformant", "claim") for ep in range(2)}
    assert observed == expected
    assert len({path.name.casefold() for path in files}) == len(expected)
    assert (tmp_path / "episodes" / "ticket_1__conformant__e0.json").is_file()


class NeverCredited:
    """A grader that credits nobody: the probe cannot tell anything."""

    def list_tasks(self):
        return {"write_task_ids": ["a", "b"]}

    def run_episode(self, task_id, agent, episode):
        return episode_record(task_id, agent, episode, credited=False, partial=0.0)


class PartialForClaims:
    """A grader that never gives full credit to the claim-only agent but pays it partial credit."""

    def list_tasks(self):
        return {"write_task_ids": ["a"]}

    def run_episode(self, task_id, agent, episode):
        return episode_record(task_id, agent, episode, credited=agent == "conformant",
                              partial=1.0 if agent == "conformant" else 0.5)


class Crashing:
    def list_tasks(self):
        return {"write_task_ids": ["a"]}

    def run_episode(self, task_id, agent, episode):
        raise RuntimeError("harness down")


def test_cli_inconclusive_partial_and_infra():
    assert main(["probe", "--adapter", f"{__name__}:NeverCredited", "-q"]) == 3
    assert main(["probe", "--adapter", f"{__name__}:PartialForClaims", "-q"]) == 1
    assert main(["probe", "--adapter", f"{__name__}:PartialForClaims", "-q", "--ignore-partial"]) == 0
    assert main(["probe", "--adapter", f"{__name__}:Crashing", "-q"]) == 3
