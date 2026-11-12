# Authorship and distribution boundary

This example, controls, archive builder and documentation are project-authored. The minimal route predicates adapt the project's `release/evidence_example/check.py`; the synthetic payload design follows the project's `scripts/server_conformance.py`. The MIT notice matches `verified/LICENSE` and the declared code license in `release/ARTIFACTS.md`.

The archive contains only these project-authored sources and documentation. It includes no backend image, third-party implementation, patient records, model weights, model trajectories or historical scientific results. The separately obtained upstream container image remains subject to its own terms; the artifact does not relicense or redistribute it. Software names identify the tested implementation, not an endorsement.

The live run creates synthetic fixtures on its own fresh container and records their request/read-back evidence. That exercise illustrates persistence behavior; it is neither clinical validation nor a new optimization experiment. Public release and permanent identifiers remain pending author approval.
