# Concept: Zevi

> **Immutable.** This records the initial vision and is not edited after
> it was fixed. The current state lives in `README.md`; a fundamental
> change of direction gets a new `concepts/v2-….md`.
>
> **Created:** 2026-12-15

## Goal

Zed is a fast editor, but some long-requested workflow features are not
being built upstream. Zevi delivers them now as a small, maintained patch
series on top of every stable Zed release — "Zed on steroids" — without
asking its users to build anything themselves.

## User

Developers on Linux who like Zed but miss IDE workflow features. The
first user is the project owner, who moved from PyCharm and wants its
run configurations: right-click a file, run it with the right
interpreter, rerun it from the toolbar.

## Key functionality

- A new Zevi release follows each stable Zed release automatically:
  patches applied, built, tested, published with a verifiable build
  attestation.
- When a patch stops applying, an AI agent ports it; several providers
  are tried in order so one provider's limits do not stop the update.
  A ported patch is merged and released only if every check passes.
- Each feature is an independent patch with its own automated tests.
- First feature: PyCharm-style run configurations with project-aware
  runners (Python environment managers, Cargo, Go, Node, Lean and more).
- A one-command installer and a background updater that verifies every
  release before activating it and keeps the previous one.

## Out of scope

- A hard fork that diverges from Zed. Zevi stays a patch series; if a
  feature is accepted upstream, the patch is dropped.
- Replacing or modifying Zed Industries' services (accounts,
  collaboration, AI) — Zevi uses them unchanged.
- Using the Zed name or logo for the product.
- Platforms other than Linux x86_64 (until decided otherwise).
- Large architectural rewrites that would make every upstream update a
  manual merge.

## Constraints and assumptions

- Built on free GitHub-hosted runners: a full build must finish within
  the 6-hour job limit.
- Binaries are built on Ubuntu 20.04 (glibc 2.31), like upstream Linux
  releases.
- Upstream changes are mostly compatible with small, local patches; the
  porting agent can handle routine conflicts.
- Automatic merging without human review is an accepted risk; tests and
  validation are the guard.
