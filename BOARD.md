# Board

The active work stream (To Do / Doing / Done). The long queue lives in
`BACKLOG.md`; a large task grows into `specs/T<NNN>-<slug>/spec.md`.
Lifecycle: `BACKLOG.md` → To Do → Doing → Done → `CHANGELOG.md` at the next
milestone (with the same T-ID), then removed from here.

Format: `- **T<NNN>** — description` plus `Acceptance: …` for anything larger
than a one-line change. New ID = max of the IDs in `BOARD.md`, `BACKLOG.md`
and `CHANGELOG.md` + 1; IDs are never reused.

## To Do

- **T004** — First real CI run on GitHub.
  Acceptance: `update.yml` publishes a `v1.32.0-zevi.1` release with a
  verified attestation within the 6-hour job limit; if the build does not
  fit, the pipeline is reduced and the decision recorded.

## Doing

- **T001** — Initial Zevi: rebranding and run configurations patches, CI,
  installer and updater, methodology files; first publication.
  Acceptance: repository public on GitHub; series applies to v1.32.0;
  unit tests and lint pass; review findings for the CI addressed before
  provider secrets are added.

## Done

- **T012** — Harden port builds against cache poisoning (P1–P3 of the T001 review).
- **T003** — Research long-open popular Zed requests: ranked candidates
  in `docs/candidates.md`; features became T006–T011.

