# Backlog

The queue of ideas and side findings. Anything noticed while working on
another task lands here with its own T-ID instead of growing the current
change. Order matters: the top is next. When an item is taken, it moves to
`BOARD.md` (and to a spec for a feature) and is removed from here.

Format: `- **T<NNN>** — [<date found>] description`, optionally followed by
`— context` (where it came from).

## Items

- **T031** — [2026-12-22] The desktop entry inherited from upstream registers
  `x-scheme-handler/zed`, so an installed Zevi competes with Zed for `zed://`
  links. Product decision: drop the handler, or keep it as Zed-compatible.
  — found in T027.
- **T025** — [2026-12-18] Pin the lint tools in CI: `build.yml` runs
  `pipx install shellcheck-py` / `actionlint-py` unpinned, so a new shellcheck
  release can turn a release run red at the worst moment (0.12.0 added SC2337
  and stopped every v1.33.0 build). Pin both versions in the workflow and let
  `scripts/lint` say which version CI uses when the local one is older.
  Acceptance: CI installs the pinned versions; a local run with an older tool
  reports the expected version; no new lint exceptions.
- **T026** — [2026-12-18] Run the release step's shell as a test: extract the
  `Check the build matches this commit`/`Publish the release` `run:` blocks
  from `update.yml` (as `tests/test_ci_exit_codes.py` already does) and drive
  them under `bash -e -o pipefail` with a stub `gh` and `scripts/*`, covering
  "already released", "gh fails" and "empty list"; the T024 race and the old
  swallowed `gh` failure would have been caught without CI. Acceptance: the
  new test fails on the pre-T024 block and on any future regression of those
  checks; no network or real `gh`.
- **T002** — [2026-12-15] Static checks for the Python scripts without
  adding dependencies: `ruff` and `mypy` run through `uvx` from
  `scripts/lint`; scripts stay standard-library only; `unittest` stays, no
  coverage threshold. Acceptance: `scripts/lint` runs both with zero
  errors locally and in CI; no new lint exceptions without discussion.
- **T019** — [2026-12-15] First-run import from Zed: when Zevi starts
  with no settings of its own and a Zed configuration exists, offer to
  copy settings, keymap, themes and installed extensions (never move or
  modify Zed's files). Acceptance: spec; one prompt, remembered answer;
  also available as a command; tests with a fake home.
- **T020** — [2026-12-15] Installer prerequisites: `install` and
  `update-release` check that `gh` supports `gh attestation verify`
  (2.49+; some distributions ship older packages) and that it is logged
  in, and print how to get a current `gh` instead of a raw usage error.
  Acceptance: tests for old/missing/unauthenticated `gh`; README updated.
- **T005** — [2026-12-15] Milestone 0.1.0 with retrospective after the
  first automated release has been installed and used.
- **T006** — [2026-12-15] Save with sudo: saving a file without write
  permission asks for the administrator password and writes it through a
  privileged helper (zed#13259). Acceptance: spec; works for existing and
  new files, keeps ownership and mode, cancel leaves the buffer dirty;
  tests with `FakeFs` and a mocked askpass.
- **T007** — [2026-12-15] Before launch and task dependencies for run
  configurations (zed#28517, #14777, #8325): a configuration can run other
  tasks first and stops if they fail. Acceptance: spec; editable in the run
  configuration editor and in `tasks.json`; cycles rejected; GPUI tests.
- **T008** — [2026-12-15] Local History: PyCharm-style per-file history
  with diff and revert (zed D#24004, D#23793). Acceptance: spec; separate
  crate with a minimal save hook; bounded storage with retention settings;
  survives restart; tests.
- **T009** — [2026-12-15] Indentation auto-detection and per-file tab
  settings (zed#4681, #4867). Acceptance: spec; detection from buffer
  content, explicit settings and editorconfig win; status bar shows and
  changes it; unit tests on buffers.
- **T010** — [2026-12-15] Test coverage in the gutter from lcov/cobertura
  and "Run with coverage" for run configurations (zed D#24002). Acceptance:
  spec; coverage reloads when the report changes; parser and gutter tests.
- **T011** — [2026-12-15] Small patches: remember project search
  include/exclude (#17060, #19333), `#region` folding (#12518, #19957),
  scratch files (D#32441), multiple keymap files (#16294), confirm closing
  a terminal with a running process (#20051), hungry backspace (#5056),
  clickable breadcrumbs (#5272, #9996). Each becomes its own task and patch
  when taken. Acceptance per item: spec, tests, upstream status re-checked.
- **T013** — [2026-12-15] OpenCode integration (T013–T018 are opt-in and
  must stay small, local patches per `CONCEPT.md`; each spec explains how
  it avoids becoming an upstream-merge burden): "Send to OpenCode" — selection, file,
  diagnostic or a failed run configuration ("Fix with OpenCode") is sent
  to the current session of a running OpenCode server over its HTTP API.
  Acceptance: spec; server URL and session choice in settings; off by
  default; works without OpenCode installed (action hidden); tests with a
  fake server.
- **T014** — [2026-12-15] OpenCode: Zevi as an MCP server — open files,
  selection, LSP diagnostics, definitions/references, run configurations
  (list, run, output), open file at line. Acceptance: spec; local-only
  transport, opt-in; OpenCode connects with a documented config; tests.
- **T015** — [2026-12-15] OpenCode: status bar indicator (session busy/idle,
  model, pending permission requests) with approving permissions from a
  Zevi notification and an "agent finished" toast. Acceptance: spec; off by
  default and hidden when no OpenCode server is configured; no polling
  storm (event stream); tests with a fake server.
- **T016** — [2026-12-15] Review an external agent's changes as a
  multibuffer diff since the start of the turn/session, accept or reject
  hunks. Acceptance: spec; agent-agnostic (any tool that edits files, not
  only OpenCode); off by default; works for edits made outside Zevi; tests.
- **T017** — [2026-12-15] Markdown task board: a panel for projects that
  keep tasks in Markdown files (the dreamteam `BOARD.md` / `BACKLOG.md`
  format first), "Start task" creates a worktree and branch from the task
  and opens Zevi on it, optionally starting an agent session (OpenCode
  first) with the task as prompt; task switcher. Acceptance: spec; opt-in
  setting; file names, task ID pattern and worktree location configurable
  with dreamteam defaults; full functionality without any agent installed;
  tests.
- **T018** — [2026-12-15] Remote development hosts: "Open on Remote
  Host…" opens a project on any SSH host (picked from `~/.ssh/config` or
  Zed's saved connections, no host names hard-coded) over Zed's remote
  development; run configurations, OpenCode (T013–T016) and the MCP tools
  (T014) run on the remote host while the UI stays local. Acceptance: spec;
  works with any reachable Linux x86_64 SSH host including jump hosts; run
  configurations resolve interpreters and project managers on the remote;
  tested against a container SSH host.
