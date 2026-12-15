# Backlog

The queue of ideas and side findings. Anything noticed while working on
another task lands here with its own T-ID instead of growing the current
change. Order matters: the top is next. When an item is taken, it moves to
`BOARD.md` (and to a spec for a feature) and is removed from here.

Format: `- **T<NNN>** — [<date found>] description — context`

## Items

- **T002** — [2026-12-15] Static checks for the Python scripts without
  adding dependencies: `ruff` and `mypy` run through `uvx` from
  `scripts/lint`; scripts stay standard-library only; `unittest` stays, no
  coverage threshold. Acceptance: `scripts/lint` runs both with zero
  errors locally and in CI; no new lint exceptions without discussion.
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
- **T005** — [2026-12-15] Milestone 0.1.0 with retrospective after the
  first automated release has been installed and used.
