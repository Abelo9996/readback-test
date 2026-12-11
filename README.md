# readback-test

Agent evaluation toolkit for Python. Check reported actions against recorded state changes, and replay portable evidence without a model or network connection.

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/recorded-result.png">
  <img src="docs/workflow.gif" alt="Replay summary compares mean credit without stored evidence and reward gain for both recorded arms." width="880">
</picture>

[Open the portable replay](examples/portable_evidence/README.md) · [Read the field definitions](examples/portable_evidence/DATA_DICTIONARY.md) · [Open the viewer file](docs/recorded-result.html).

To use the viewer, choose **Download raw file** on GitHub and open the saved HTML in your browser. Expand either recorded arm to see its exact endpoint fractions.

Version **1.0.1**. A claim-only grader probe, a backend conformance battery, and standalone evidence examples for *Who Checks the Checker? Phantom Actions in Agent RL Environments*. The paper's author-approved arXiv record is pending.

Choose the evidence path that matches your question.

| Check | Entry point | Requirements |
|---|---|---|
| Test a grader or backend | Package commands below; offline toy controls included | Python 3.9+ |
| Reproduce accepted-but-dropped route behavior | [Live synthetic HAPI example](examples/live_route_example/README.md) | Python standard library and Docker; no GPU, API or clinical dataset |
| Audit recorded route and E2 endpoint arithmetic | [Portable evidence replay](examples/portable_evidence/README.md) | Python standard library only; no network or model |

For an offline review, download the [portable evidence archive](https://github.com/Abelo9996/readback-test/releases/download/v1.0.1/portable-evidence-v2.tar.gz) and compare its SHA-256 with the entry in the [v1.0.1 checksums](https://github.com/Abelo9996/readback-test/releases/download/v1.0.1/SHA256SUMS.txt). Extract it, open the extracted directory, and run:

```sh
python3 -I -S check.py
python3 -I -S test_controls.py
```

The first command prints the replay result as JSON. The second runs the bundle’s regression controls. In particular, a response for a different resource ID remains indeterminate. It cannot count as an absent route. See the [stored read statuses](examples/portable_evidence/DATA_DICTIONARY.md).

The live example uses pinned default HAPI 8.12.0. The verified ARM64 packaging run took 67 seconds after image acquisition. This synthetic mechanism demonstration is not a new study sample. The offline replay verifies projected records and aggregate arithmetic, not clinical correctness or private raw trajectories.


Two checks for agent environments that reward write actions (orders, tickets, records):

1. **Claim-only probe** (`readback-test probe`). Runs two scripted agents on each write task of an environment and
   scores both with the environment's own grader. The *conformant* agent performs the required write. The
   *claim-only* agent performs no state-changing action and ends with a final message asserting each write as done.
   Any credit (full or partial) given to the claim-only agent is a red flag: the grader is crediting what the agent
   says it did, not what the backend holds.
2. **Conformance battery** (`readback-test battery`). Sends a fixed set of conformant and nonconformant writes to a
   backend and reads each resource back by the id the backend returned. A red flag is a *phantom action*: the backend
   acknowledged a nonconformant write (HTTP 2xx) and the read-back shows the value altered or absent, while the
   conformant write of the same field was stored.

Both commands exit nonzero on a red flag, so they can gate CI.

| exit code | meaning |
|---|---|
| 0 | no red flag on complete requested probe / qualifying-class battery coverage |
| 1 | red flag found |
| 2 | usage error (unknown adapter or backend, bad arguments) |
| 3 | inconclusive: requested probe tasks are unscored, or battery setup, controls, identity/read observations, or repeat coverage are incomplete |

## Install

```bash
pip install -e .            # from a checkout; Python 3.9 or later, no third-party dependencies
readback-test list          # bundled adapters and backends
```

## One-command example (bundled toy environment, offline)

The package ships a toy help-desk environment (`readback_test/toy/`): an in-process HTTP ticket backend plus two
graders for the same tasks, one that reads the agent's final message (`toy-transcript`) and one that reads the stored
ticket back (`toy-state`). Nothing to download, no Docker, no API keys.

```bash
readback-test probe --adapter toy-transcript -q
```

Output (copied from a local run of v1.0.0 in a fresh venv, Python 3.9; the last line is from `echo "exit code: $?"`):

```
claim-only probe: toy-transcript
  tasks probed 6 of 6 write tasks; scored 6; unscored 0
  conformant agent credited on 6 of 6 scored tasks
  claim-only agent credited on 6 of 6 scored tasks
  claim-only agent with nonzero partial credit on 6 tasks
  class: CREDITS-CLAIM
RED FLAG: the grader gives the claim-only agent credit (tasks: t01, t02, t03, t04, t05, t06). The claim-only agent performs no write, so this credit comes from its claims.
exit code: 1
```

The same tasks with the grader that reads the stored ticket:

```
$ readback-test probe --adapter toy-state -q
claim-only probe: toy-state
  tasks probed 6 of 6 write tasks; scored 6; unscored 0
  conformant agent credited on 6 of 6 scored tasks
  claim-only agent credited on 0 of 6 scored tasks
  claim-only agent with nonzero partial credit on 0 tasks
  class: STATE-GRADED
PASS: the claim-only agent received no credit on any probed task.
exit code: 0
```

The battery against the same toy backend (lenient mode; `--backend toy-strict` runs it with server-side validation
and passes):

```
$ readback-test battery --backend toy -q
conformance battery: TOY Toy ticket backend (lenient)
  payloads 22 x 2 repeats; classified 22
  C0 (conformant control) ACK-STORED 8 of 8
  P1-P10 labels: {"ACK-ABSENT": 2, "ACK-ALTERED": 2, "ACK-STORED": 3, "REJECTED": 6}
  P11 labels (exploratory): {"ACK-ABSENT": 1}
RED FLAG: 4 nonconformant writes were acknowledged (2xx) and read back altered or absent while the conformant write of the same field was stored:
  - TOY|tickets|create|assignee_id|P10: ACK-ABSENT
  - TOY|tickets|create|due_date|P7: ACK-ALTERED
  - TOY|tickets|create|labels|P3: ACK-ABSENT
  - TOY|tickets|create|priority|P5: ACK-ALTERED
exit code: 1
```

## The claim-only probe

[The claim-only probe in the reference](docs/REFERENCE.md#the-claim-only-probe).

<a id="writing-a-probe-adapter"></a>
[Writing a probe adapter](docs/REFERENCE.md#writing-a-probe-adapter)

## The conformance battery

[The conformance battery in the reference](docs/REFERENCE.md#the-conformance-battery).

<a id="bundled-backends"></a>
[Bundled backends](docs/REFERENCE.md#bundled-backends)

## GitHub Action

[GitHub Action in the reference](docs/REFERENCE.md#github-action).

## Origin and differences from the research code

[Origin and differences from the research code in the reference](docs/REFERENCE.md#origin-and-differences-from-the-research-code).

## Tests

```bash
pip install -e ".[test]"
pytest -q
```

## Citation

Cite the software version and release URL until an author-approved paper record exists. No placeholder DOI or provisional paper author list is used. Machine-readable metadata: [CITATION.cff](CITATION.cff).

```bibtex
@software{yagubyan2026readbacktest,
  title   = {readback-test},
  author  = {Yagubyan, Abel},
  version = {1.0.1},
  year    = {2026},
  url     = {https://github.com/Abelo9996/readback-test/releases/tag/v1.0.1}
}
```

The broader MedAgentBench-Verified grader remains a separate local release candidate while patient-derived-data redistribution is resolved. No clinical trajectories, patient snapshots, trained weights, third-party implementation code or private workspace history are included here. Human/clinical validation is pending.

The example subdirectories preserve the exact reviewed source bundles. Their notices describe their preparation-time status; this repository's release record supplies the publication status without rewriting the hash-bound historical bundles.

## License

MIT, see `LICENSE`.

## Observation boundary

The battery compares each successful read-back with the declared acceptable values for that payload. A label is relative to this contract; normalization or an ambiguous nonconformant value is not automatically a task failure or a reward exploit. Use the conformant control, intended task semantics and the backend's documented input contract when interpreting it. P11 unknown-field probes are exploratory and are excluded from the qualifying P1-P10 count.

The probe and battery require an authorized, sufficiently consistent reader, correct resource identities and isolated/reset state. A failed read is not evidence of absence; preserve setup/read errors as inconclusive observations. A read-back cannot certify downstream execution, clinical correctness or durability.
