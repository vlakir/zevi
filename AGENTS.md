# Project rules for AI agents and contributors

These are the working rules of the Zevi repository. They follow the
[dreamteam](https://github.com/vlakir/dreamteam) methodology, adapted from
its Python template to a project whose product is a patch series for a
large Rust code base. `CLAUDE.md` points here; keep one source of truth.

## Read at the start of a session

1. `CONCEPT.md` — the original vision. Immutable.
2. `README.md` — current state, features, installation.
3. `DECISIONS.md` — architecture decisions already taken.
4. `BOARD.md` (what is in progress) and `BACKLOG.md` (the queue).
5. For a feature task — its `specs/T<NNN>-<slug>/spec.md`.
6. Before touching patches — `docs/PORTING.md`; before touching CI —
   `docs/CI.md`.

## What the repository is

- `patches/series` + `patches/*.patch` — the product. Each feature is
  one patch, generated with `git format-patch` against the Zed stable tag
  named in the newest release. Order matters; `0001` is the rebranding.
- `branding/` — icons and their SVG sources. Binary files never go into
  patches; `scripts/apply-patches` copies them after the series.
- `scripts/` — apply, build, test, port, install and update tooling
  (bash and Python 3, standard library only).
- `.github/workflows/` — the release pipeline (`update.yml`) and the
  reusable build and port workflows.

## Working on a feature patch

1. Check out the Zed tag (`scripts/apply-patches TAG DIR`) to get the tree
   with the full series applied as one commit per patch.
2. Change code in that tree. Follow Zed's own `AGENTS.md` for Rust and
   GPUI conventions (error handling, no `unwrap`, no `let _ =` on
   fallible calls, GPUI test timers). Zed's README marker rule is for PRs
   to Zed and is not part of our patches.
3. Regenerate only the patch you changed (`git format-patch`, see
   `docs/PORTING.md`). A later patch must still apply on top of it.
4. Every feature ships with automated tests that CI runs without a human:
   GPUI tests for UI behaviour, unit tests for logic, and real process
   tests for anything that runs external tools. A new test must fail when
   the behaviour it covers is broken (check this once by breaking it).

Patches must not change the Rust toolchain, `.cargo/`, or locked external
package identities in `Cargo.lock`. Keep each patch as small and as local
as possible: every touched line is a future merge conflict.

## Quality gates

Before every push, all of these must pass with zero errors:

1. `python3 -m unittest discover -s tests`
2. `scripts/lint` (shellcheck and actionlint)
3. `scripts/apply-patches <current tag> <dir>` — the series applies.
4. For a patch change: `rustfmt --check` on the changed Rust files and
   the affected crate tests from `scripts/ci-tests` (debug profile).

The full bundle build, all cargo tests, clippy and the GUI smoke test run
in CI; a release is published only when they all pass. Do not add
`#[allow]`, `noqa`, `type: ignore`, or lint exceptions without discussing
it first. Never hide an exit code behind a pipe (`cmd | tail` returns
`tail`'s status).

**Heavy runs are serialised.** A Zed build or test compile needs several
GB of RAM. On a shared machine run at most one at a time: wrap it in
`flock /tmp/zevi-cargo.lock …` (the build scripts already take their own
lock). A single quick check (`cargo check -p <crate>`) may run directly.

## Git workflow

- **Tasks are numbered.** Each entry in `BOARD.md` / `BACKLOG.md` has an
  ID `T<NNN>`: new ID = max of the IDs in `BOARD.md`, `BACKLOG.md` and
  `CHANGELOG.md` + 1; IDs are never reused. Branch `T<NNN>-<slug>`, PR
  title `T<NNN>: <title>`. Methodology-only PRs use `rules/<slug>`.
- **No direct pushes to `main`.** Every change goes through a branch and
  a PR. The only exception is the automated patch port in `update.yml`,
  which merges its own PR after the full test pipeline passed.
- **One PR — one commit** (squash on merge).
- **Close a task in its own PR:** move it to `Done` in `BOARD.md` in the
  same squashed commit.
- **Every PR is reviewed** before merge: an independent reviewer (not the
  author) checks scope, architecture, code, tests, docs, conventions and
  security. Review comments from people and bots are assessed and the
  decision is recorded (accept / reject / defer). Exception: the
  automated port PR (`port/<tag>`) is merged without human review once
  the full pipeline passes (see `DECISIONS.md`).
- **Worktrees:** `git worktree add .worktrees/T<NNN>-<slug> -b
  T<NNN>-<slug>`. One worktree = one task = one branch; do not edit,
  commit or push in someone else's worktree. Shared logs (`DECISIONS.md`,
  `CHANGELOG.md`, `BOARD.md`, `BACKLOG.md`) conflict on merge: touch only
  your own entry, rebase on fresh `main` before the PR. Remove a worktree
  only after confirming it holds nothing that is still needed.

## Planning discipline

- **Scope discipline.** Side findings do not go into the current change:
  they get a new T-ID in `BACKLOG.md` and their own PR.
- **Acceptance criteria** are required for anything larger than a
  one-line change — inline in `BOARD.md` / `BACKLOG.md`
  (`Acceptance: …`) or in the feature spec.
- **Specs for features.** A new feature patch starts with
  `specs/T<NNN>-<slug>/spec.md` (template in `specs/spec-template.md`):
  write it, clarify open questions, analyze for contradictions, then
  implement. Link the upstream Zed issue or discussion it answers.
- **WIP limit:** at most two tasks in `Doing`.
- **Milestones, not sprints.** `CHANGELOG.md` collects changes under
  `[Unreleased]`; a milestone version `[N.M.0]` is cut when a coherent
  set of features is done, with a short `### Retrospective` (what worked,
  what did not, methodology changes). Automated releases (`v<zed>-zevi.N`)
  are build tags, not milestones.

## Where project knowledge lives

All durable knowledge lives in this repository: these rules,
`DECISIONS.md`, `docs/`, `specs/`, `BOARD.md`, `BACKLOG.md`. Any external
assistant memory is only an optional copy; the project must be
understandable from a fresh clone.

## Project-specific rules

- **Features are for everyone.** Zevi is a public product, not a personal
  setup. Every feature must be useful to many users and must not assume
  the maintainers' environment: no hard-coded host names, paths, accounts,
  services, operating-system setups or personal workflows. Anything
  environment-specific is discovered (for example from `~/.ssh/config` or
  project files) or configured, with sensible defaults. Integrations with
  particular tools or methodologies (an AI agent, a task-board format) are
  opt-in and invisible when unused. A spec states who benefits and how the
  feature behaves for users who do not have the tool. Backlog items written
  earlier are checked against this rule when they are taken.
- The product name is **Zevi**. "Zed" refers only to the upstream editor
  and its services. Follow https://zed.dev/brand: never imply an official
  connection, never use the Zed logo, never add "zed" as a search keyword
  of the application.
- Zevi keeps its own data directories (`~/.config/zevi`,
  `~/.local/share/zevi`) and must never modify a Zed installation.
- User-facing strings are in English.
- Secrets never go into files, logs, artifacts, issues or patches. The
  port agent only ever sees the key of its own provider.
- Linux x86_64 only for now; other platforms are out of scope until a
  decision says otherwise.
