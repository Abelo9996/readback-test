# Changelog

## 1.0.1 (2026-11-12)

- An acknowledged write with no usable resource ID, a denied/unavailable read, malformed response, or mismatched
  identity is INDETERMINATE. A failed read no longer establishes a phantom action. Successful reads of genuinely
  absent fields and altered values remain detectable.
- Bundled JSON adapters check the returned resource identity; Rocket.Chat and Odoo protocol errors remain unreadable.
  ownCloud WebDAV multistatus parsing checks the requested resource and property status. A failed secondary Zammad
  article read no longer becomes an empty article list.
- Battery summaries expose unresolved cases, missing controls, expected repeats and coverage completeness. No clean
  PASS is returned for missing/inconsistent qualifying-class repeats, failed controls, or zero qualifying-class
  coverage. Confirmed red flags still exit 1, with any concurrent incomplete coverage reported explicitly.
- The claim-only probe similarly returns inconclusive when requested tasks remain unscored and no red flag is found.
- Added regression cases using an actual loopback HTTP server and protocol-response fixtures. No new live run of the
  nine pinned backend deployments is claimed. Historical study data and preregistered analysis are unchanged.
- Added standalone synthetic live HAPI 8.12.0 route/control example and portable recorded-evidence replay. The live ARM64 packaging run reproduced both cases in 67 seconds; it is not a new scientific sample or nine-backend revalidation.
- Software citation records Abel Yagubyan, version 1.0.1 and the public release URL. The paper's final approved author list/arXiv identifier remain pending and are not asserted here. No placeholder DOI is used.
- Corrected a copied license appendix that incorrectly described this code-only package as redistributing MedAgentBench tasks and a patient snapshot. Those materials are absent; the existing project MIT license is retained.
- Historical local v1.0.0 evidence/tags remain unchanged in the research workspace. This release is staged from a reviewed explicit inventory with no private repository history.
