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

- **T019** — Automatic updates failed on an expected exit status: the
  workflow shell's `errexit` aborted `resolve` when `apply-patches` returned 3
  (a patch needs porting) so the port never started, and `port` would have
  died the same way on `port-agent`'s 4/1; both steps capture the status now,
  covered by a test that runs the real step scripts.
- **T012** — Harden port builds against cache poisoning (P1–P3 of the T001 review).
- **T003** — Research long-open popular Zed requests: ranked candidates
  in `docs/candidates.md`; features became T006–T011.

