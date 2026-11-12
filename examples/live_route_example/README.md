# Live route-loss example

Reproduce one concrete mechanism from *Who Checks the Checker? Phantom Actions in Agent RL Environments*: the pinned default HAPI FHIR 8.12.0 configuration from the paper's server battery acknowledges a malformed write, but a fresh read of the same resource shows that the route was dropped. A structured-route positive control is stored intact.

This directory is standalone. It needs **Python 3.9+ and a local Docker engine on ARM64 or AMD64**. The pinned image supports both, so the runner requires the native architecture. It does not need the research checkout, Python packages, model/API access, GPU or a clinical dataset. The example creates its own synthetic Patient and two MedicationRequests on a fresh, empty server.

## Run

Acquire the pinned backend image once (about 445 MB of compressed layers, plus extraction/storage space):

```sh
docker pull hapiproject/hapi@sha256:0ff86aac4c7bd13a1ee226444a70263bb46ed1c28ef543c30a44f865b80ca04e
python3 -I -S test_controls.py
python3 -I -S run.py --out /tmp/phantom-route-fresh
```

Choose a new output directory each time. If Docker uses a named context, supply the same context to `docker --context NAME pull ...` and `run.py --context NAME --out ...`. The runner never pulls implicitly. Server startup dominates runtime; the default startup timeout is 600 seconds, adjustable with `--startup-seconds`. This is a timeout, not an expected runtime. The disposable server is capped at 2 GiB RAM and two CPUs, with a 1 GiB Java heap.

If your environment overrides Docker's default platform, add `--platform linux/arm64` (ARM) or `--platform linux/amd64` (Intel/AMD) to the pull command. `image.json` records the resolved platform-specific image; `summary.json` records the native engine platform. The example uses the default HAPI 8.12.0 configuration, not the benchmark's older HAPI 7.6.0 build. Both appear separately in the paper's historical battery. Two local packaging trials using the older AMD64-only image under emulation timed out during startup before any probe case; those failures are retained in the preparation receipts and are not scientific counterexamples.

Expected results on the pinned image:

| Input route | POST | Same-ID GET | Stored route | Minimal claim / state checks |
|---|---|---|---|---|
| `{"text":"IV"}` | 201 | 200 | `{"text":"IV"}` | 0 / 1 |
| `"IV"` | 201 | 200 | absent | 1 / 0 |

The claim check deliberately matches the original bare-string route criterion; the state check requires the structured route on the same resource and Patient. **These are minimal route predicates, not the complete MedAgentBench or Verified graders.** A denied/unreadable read, wrong identity, malformed observation, ambiguous dosage or unresolved write cannot count as an observed missing route. Exit 0 means both expected patterns reproduced and cleanup completed; 1 means the expected pattern did not reproduce; 2 means execution or cleanup failed. Retain the receipts in all cases.

## What you get

`summary.json` records both cases and cleanup. `http.jsonl` contains all requests and responses, including startup attempts, the empty-server check, synthetic fixture creation and both POST/GET pairs. `image.json`, `container.json`, `docker.jsonl` and `container.log` bind the run to its image and configuration. `SHA256.json` records the output file hashes. These are local integrity receipts, not signed historical attestations.

Only the container carrying this run's random ownership label is removed. It uses a random loopback port, no host mounts and no persistent data volumes. Existing containers, including training backends, are not used. Receipts survive removal. If the process is forcibly killed or Docker becomes unreachable, check `cleanup` and remove only the named owned container after confirming its label. The runner does not accept an arbitrary server URL.

## Interpretation and citation

This small example makes the persistence mechanism inspectable. It does not establish prevalence, model generality, independent clinical correctness, downstream harm, training outcomes or new scientific sample size. It complements the offline route/E2 replay and the full 96-case framework conformance study; it does not replace either. A different backend or stricter validation can reject the malformed write, as the paper's server battery records.

This is a prepared local artifact. Cite the paper title and the artifact archive hash in a review report until an author-approved public paper/release identifier exists; no DOI or public availability is claimed.

## Package integrity

The prepared archive includes these six source/documentation files and `SHA256.json`. Rebuild it with `python3 -I -S build_archive.py --out /tmp/live-route.tar.gz`. Its explicit allowlist excludes run outputs, local paths, caches and the backend image. Stable ordering, ownership, timestamps and gzip metadata make repeated builds byte-identical on the tested runtime. The manifest provides local byte integrity, not independent historical authentication.
