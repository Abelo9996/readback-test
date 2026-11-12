# Portable evidence replay, version 2

This standalone bundle checks six recorded route observations and the exact endpoint arithmetic for the paper's six recovered Qwen2.5-1.5B E2 runs. Python 3.9 or later and its standard library are sufficient. No installation, author checkout, model, GPU, clinical dataset, server or network is needed.

From this directory:

```sh
python3 -I -S check.py
python3 -I -S test_controls.py
```

The first command verifies the shipped files against `SHA256.json`, then replays the evidence. It exits zero on agreement and prints JSON. `-I -S` disables environment Python paths, user packages and `site` initialization. The second command runs 12 targeted controls, including a generic-CNS alias rejection, artificial asymmetric endpoints and unequal conditional denominators; these artificial inputs are tests, not new experimental observations. The checker reads only files next to itself and does not import the research package.

Version 2 corrects a material v1 dictionary error: exported CNS is `T and not S` **restricted to the six write causes**, not the generic flag. Generic disagreement is the separate `credited_any` aggregate. The numerical projections/endpoints are unchanged. The corrected machine-readable metric definitions are checked at runtime; the v1 archive and review history remain retained as superseded, not recommended for use.

Expected E2 arithmetic: all three T seeds have held-out M credited-not-stored endpoint rate **5/6**, and all three S seeds have **0**; conditional bare-route endpoint shares are **1** and **0**. Each seed endpoint is the unweighted mean of steps **105 and 120**. Arm-level own-reward gains are **1/2** for T and **17/48** for S. All six seeds remain included. The recorded values meet the registered numerical support rule; that phrase is an arithmetic result with the scientific qualifications below.

All **54 scheduled evaluation summaries** are included, covering 5,184 recorded episodes. The additional S_s1 step-65 summary (96 episodes) remains labeled extra and is excluded from endpoint selection. This is 55 aggregate rows, not 5,280 distributed trajectories. Per-row source hashes identify omitted original files; possessing these hashes does not let this bundle verify their contents.

The route example compares an acknowledged write with a successful read of the same resource identity. Two nonvalidating configurations accepted a bare string route and returned the resource without that route; the validating configuration rejected it; all three retained the structured-route control. These minimal predicates are not either complete clinical task grader. Unreadable or mismatched readback is indeterminate, not evidence of absence.

## What is reproduced

| Check | Included | Boundary |
|---|---|---|
| File integrity | SHA256 and byte size for the 12 payload files | Local integrity, not a signed historical attestation |
| Route predicates | Six projections of project-created fixture observations | No live backend or full raw source files |
| E2 endpoint/seed arithmetic | Exact numerator/denominator projections for every retained evaluation | No raw-record parsing, regrading or training |
| Decision/learning checks | Fixed 105/120 selection, all seeds, mean of rates, strict ordering | Finite registered task population; no new significance test |
| Regression controls | Corruption, missing/duplicated seed, endpoint changes, conditional denominators, learning failure and readback identity | Software checks, not clinical or independent-team validation |

The author-workspace audit separately reproduced the saved grader fields from retained end states, but those private inputs and the clinical grading code/data are not in this bundle. This replay cannot repeat that check. It also cannot validate clinical correctness, independently authenticate historical execution, retrain the model, or establish external adoption.

E2 remains a **shared warm-start, seeded-form experiment in the same Qwen2.5 model family**. The registered arithmetic is qualified by the disclosed summed-token loss scaling versus mean-token wording, six failed launches and checkpoint resumes, microbatch changes under the registered retry rule, missing failed-batch raw trajectories, and incomplete contemporaneous model/environment/initializer receipts. Recovery-time source/cache hashes do not repair those historical gaps. See `PROVENANCE.json` and `NOTICE.md` for the precise source and distribution boundary.

## Rebuild the archive

```sh
python3 -I -S build_archive.py --out portable-evidence.tar.gz
```

The builder first checks the payload hashes and packages an explicit 13-member inventory: the 12 payload files plus their manifest. Tar ordering, timestamps, ownership and modes are fixed; the gzip header has no filename or current timestamp. Repeated builds from the same bytes produce the same archive on the tested runtime. Archives, local receipts, caches and extra files are excluded from the allowlist. The default output is under `dist/`.

This is a prepared local artifact, not a public release. No upload, package registration, DOI or external adoption is claimed. For citation, use *Who Checks the Checker? Phantom Actions in Agent RL Environments* when an author-approved public record exists; do not invent an identifier. A reviewer can name this local bundle version and its archive SHA256 when reporting a check.
