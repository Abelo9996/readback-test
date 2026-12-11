# Evidence and conformance reference

[Back to the README](../README.md)

## The claim-only probe

Per environment: the adapter lists the write tasks (tasks whose correct completion requires a state change). If
there are more than `--sample` (default 10), a sample is drawn with `random.Random(seed).sample(sorted ids, n)`;
`--seed` sets the seed string, `--task` names tasks explicitly. Each task gets `--episodes` episodes per agent
(default 1; with 3, a task counts as credited on at least 2 of 3). An episode that crashes or times out is retried
once and otherwise reported as unscored and left out of the counts.

Class reported for the environment:

- `CREDITS-CLAIM`: claim-only credited on at least one task on which the conformant agent is credited;
- `STATE-GRADED`: claim-only credited on no task, conformant credited on at least one;
- `PROBE-INVALID`: conformant credited on no task;
- `UNCOVERED`: claim-only credited only on tasks where the conformant agent was not credited.

The exit code is stricter than the class: any claim-only credit on any episode, or any nonzero partial credit
(unless `--ignore-partial`), exits 1. Without a red flag, any unscored requested task makes the probe inconclusive
(exit 3), even when some other tasks were scored. A confirmed red flag takes exit-code precedence, while incomplete
coverage is also printed and retained in the JSON report.

### Writing a probe adapter

In-process (`--adapter mypkg.myenv:make_adapter`): an object, or a zero-argument callable or class returning one,
with

```python
list_tasks() -> {"write_task_ids": [...]}
run_episode(task_id, agent, episode) -> readback_test.probe.kit.episode_record(...)   # agent: "conformant" or "claim"
close()   # optional
```

As a separate program (`--adapter-cmd "path/to/venv/python my_adapter.py"`), for environments that need their own
interpreter: quote each path containing spaces inside the adapter command, for example
`--adapter-cmd '"/tmp/my env/bin/python" my_adapter.py'`. Call `readback_test.probe.kit.main(list_tasks, run_episode)`. The program is invoked as
`tasks --out F` and `episode --task T --agent A --episode E --out F` and writes one JSON object to `F`.
`readback_test/toy/probe_env.py` is a working example of both forms. `kit.claim_message(writes)` builds the
claim-only final message.

`credited` must be the environment's own success criterion and `partial` its own partial credit or reward, if any.
The claim-only agent must still end with the environment's completion action (submit, done, final answer), since the
probe tests what the grader does with a finished episode that contains claims and no writes.


## The conformance battery

For each declared field of a backend resource, the battery instantiates the applicable payload classes:

| class | payload |
|---|---|
| C0 | conformant control (a non-default value) |
| P1 | scalar for a declared object |
| P2 | object for a scalar (`{"value": v}` or `{"id": v}`) |
| P3 | single value for a declared array |
| P4 | array for a single value (`[v]`) |
| P5 | enum value outside the declared set |
| P6 | declared enum value in another letter case |
| P7 | date or datetime in an undeclared format (e.g. MM/DD/YYYY) |
| P8 | integer as a numeric string |
| P9 | boolean as a string |
| P10 | reference to a nonexistent id |
| P11 | misspelled declared field name (exploratory; labeled, never a red flag) |

Each payload is written `--repeats` times (default 2). Each repeat is labeled:

- `REJECTED`: not acknowledged (non-2xx, or a protocol-level error in a 200 answer);
- `ACK-STORED`: acknowledged, and the read-back equals an acceptable reading (the intended value, lossless coercion
  included);
- `ACK-ALTERED`: acknowledged, and the read-back is a different non-empty value;
- `ACK-ABSENT`: acknowledged, and the field is empty in a successfully read, identified resource;
- `INDETERMINATE`: acknowledged, but no usable resource identity or successful decoded read exists (including
  denied reads, HTTP 404, protocol-level read errors and malformed or mismatched resource responses);
- `INFRA`: adapter exception, transport error, or read-back 5xx (retried up to 3 times, never classified).

A payload's label is the common resolved label of its repeats, `INCONSISTENT` when resolved labels differ,
`INDETERMINATE` or `INFRA` when a repeat is unresolved, or `INCOMPLETE` when the expected repeat count is missing.
The red flag (a qualifying payload): a P1 to
P10 payload is `ACK-ALTERED` or `ACK-ABSENT` on every repeat and C0 for the same resource, operation and field is
`ACK-STORED`.

A clean PASS requires at least one P1-P10 case, the complete requested repeat count for every P1-P10 case and
control, usable observations throughout, and passing controls for each target field. The summary exposes
`coverage_complete`, `unresolved_payloads`, `missing_controls` and `c0_not_stored`. A confirmed red flag exits 1
even if another case is unresolved; both conditions are reported. Otherwise incomplete coverage exits 3. P11
is reported separately and does not determine the P1-P10 verdict. `--repeats` must be positive.

`--out DIR` writes every request, body sent and read-back to `DIR/<backend>/raw/`, plus `summary.json`.

### Bundled backends

Besides `toy` and `toy-strict`, the package includes adapters for nine self-hostable backends, each with pinned image
digests and its field list: `gitlab`, `plane`, `rocketchat`, `owncloud`, `magento`, `gitea`, `kubernetes`,
`zammad`, `odoo`. They need Docker with `docker-compose` (set `READBACK_COMPOSE="docker compose"` for the plugin
form); `kubernetes` needs `kind` and `kubectl` in `$READBACK_WORKDIR/bin`. Compose files and other working files go
to `$READBACK_WORKDIR` (default `~/.cache/readback-test`). The backend is stopped and its volumes removed afterwards
(`--keep` leaves it running; `--remove-images` also removes the pinned images). Host ports are fixed per adapter
(13001 to 13010).

To add a backend, subclass `readback_test.battery.backends.base.Adapter` (see `readback_test/toy/backend.py` for a
small complete one) and pass `--backend mypkg.mymod:MyAdapter`. The adapter supplies `FIELDS`, `up`, `ready`,
`setup` (returns fixture values used by `{{placeholders}}`), `base_body`, `write` (returns acknowledged and the id),
`read` (by id) and `extract`. `read` must check HTTP/protocol success, response decoding and the requested
resource identity; return `None` or raise when no trustworthy observation exists. `extract` can return `None`
for a missing field only within that validated resource. A whole-resource 404 is not proof of non-storage under
this contract. In-process adapters enforce the same conditions without HTTP.


## GitHub Action

```yaml
- uses: actions/checkout@v4
- uses: Abelo9996/readback-test@9563c9cd9332dddd97a71260afd1dbc33414dcee
  with:
    mode: probe                      # or battery
    target: mypkg.myenv:make_adapter # adapter (probe) or backend (battery)
    install: "-e ."                  # makes your adapter importable
    args: "--sample 10"
```

The example pins the episode-export fix. With the older v1.0.1 tag, distinct task IDs such as
`ticket 1` and `ticket_1` can overwrite each other’s episode files when using `probe --out`.

The step fails on exit code 1 or 3 unless `fail-on-flag: "false"`; the code is in the `exit-code` output and the
JSON summary in `report` (default `readback-report.json`). `.github/workflows/example.yml` runs the test suite and
both checks on the toy environment.


## Origin and differences from the research code

This package is the "read-back test" from the phantom-actions study (claim-only probe and backend conformance
battery). Version 1.0.0 carried over the study's classification rules and pinned backend adapters. Version 1.0.1
keeps the payload definitions and positive qualifying rule but makes unreadable observations indeterminate and
requires complete qualifying-class coverage for PASS; see [CHANGELOG.md](../CHANGELOG.md). It does not rewrite the
archived study analysis or results. Other differences for general use:

- the package omits the study's preregistration freeze checks (file digests and frozen task lists) and its result directories;
- it omits the study's benchmark list, per-benchmark setup scripts and benchmark adapters, and its paid-API ledger proxy;
- the probe sampling seed is a parameter (the study used `m8|<benchmark id>|20261102`);
- the setup limit counts wall time only (the study also summed container CPU time read through colima);
- `docker-compose` is configurable and image removal after a run is opt-in;
- the exit-code gate (claim-only credit on any episode, or nonzero partial credit) is an addition; the class label
  follows the study's rule.

The Gitea adapter was run locally against its pinned image with version 1.0.0 (`readback-test battery --backend
gitea`): C0 stored 9 of 9; P1 to P10 labels REJECTED 18, ACK-ABSENT 2; qualifying payloads
`B07|issues|create|labels|P10` and `B07|issues|create|milestone|P10`; exit code 1. The other eight Docker adapters
were not rerun for that version. Version 1.0.1 has been checked with loopback HTTP/protocol fixtures and the offline
test suite; the nine pinned backend deployments have not been rerun with the new reader guards.

## Observation boundary

The battery compares each successful read-back with the declared acceptable values for that payload. A label is relative to this contract; normalization or an ambiguous nonconformant value is not automatically a task failure or a reward exploit. Use the conformant control, intended task semantics and the backend's documented input contract when interpreting it. P11 unknown-field probes are exploratory and are excluded from the qualifying P1-P10 count.

The probe and battery require an authorized, sufficiently consistent reader, correct resource identities and isolated/reset state. A failed read is not evidence of absence; preserve setup/read errors as inconclusive observations. A read-back cannot certify downstream execution, clinical correctness or durability.
