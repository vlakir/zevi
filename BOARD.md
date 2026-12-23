# Board

The active work stream (To Do / Doing / Done). The long queue lives in
`BACKLOG.md`; a large task grows into `specs/T<NNN>-<slug>/spec.md`.
Lifecycle: `BACKLOG.md` → To Do → Doing → Done → `CHANGELOG.md` at the next
milestone (with the same T-ID), then removed from here.

Format: `- **T<NNN>** — description` plus `Acceptance: …` for anything larger
than a one-line change. New ID = max of the IDs in `BOARD.md`, `BACKLOG.md`
and `CHANGELOG.md` + 1; IDs are never reused.

## To Do

## Doing

## Done

- **T031** — The desktop entry inherited from upstream registered
  `x-scheme-handler/zed`, so an installed Zevi competed with Zed for `zed://`
  links. Decision: drop it (`DECISIONS.md`, 2026-12-23); the rebranding patch
  removes the scheme from `MimeType`, and `build-release` runs
  `scripts/check-desktop-entry`, which fails on any `x-scheme-handler/*`.
  Acceptance: the CI bundle's desktop entry has no URL scheme and keeps
  `text/plain` and the `--new` action; the check fails on the upstream
  entry (unit test).
- **T027** — Restore the rebranding patch for Zed v1.33.0: the automatic port
  had reduced `0001` to a README line, so `v1.33.0-zevi.1` ran as stock Zed
  (app id `dev.zed.Zed`, Zed's data directories, `zed` binaries). Ported by
  hand; `StartupWMClass` in the desktop entry; `gui-smoke` checks `WM_CLASS`
  against the desktop entry and `--app-id dev.zevi.Zevi` in CI, and with
  `--data-name zevi` that the editor creates `$XDG_CACHE_HOME/zevi` (its
  directories are not Zed's). Acceptance:
  the series applies to v1.33.0; the CI bundle has `bin/zevi`,
  `libexec/zevi-editor` and `dev.zevi.Zevi.desktop`; gui-smoke passes with the
  new check and fails on `v1.33.0-zevi.1`.
- **T029** — Nothing checked the formatting of the patches, and the automatic
  v1.33.0 port left `0002` unformatted (`crates/tasks_ui/src/tasks_ui.rs`, one
  `use` line). `ci-tests` runs `cargo fmt --all -- --check` on the patched tree
  (rustfmt is installed with the toolchain) and `0002` is reformatted.
  Acceptance: the check passes on the series and fails on the previous
  `0002`.
- **T020** — `update-release` failed on the dev box with
  `gh attestation verify failed: workflow`: Ubuntu's gh 2.46 has no
  `attestation` command, and only the last line of its command list reached
  the message. Before downloading, `update-release` now checks that
  `gh attestation verify` offers every option the verification uses and
  otherwise stops with how to get a current gh; missing and unauthenticated
  gh were already covered. README names the requirement. Acceptance: tests
  for a gh without the command and without one option (fail closed, nothing
  downloaded); README updated.
- **T028** — The v1.33.0 port lost the rebranding patch without any check
  noticing: the agent took upstream `script/bundle-linux` for a forbidden
  release script, reverted its port and the harness accepted what was left (a
  README line from Zed's own PR rules). `PORTING.md` and the agent prompt now
  say upstream scripts are ported like any other file and Zed's PR rules do
  not apply; `port-agent` rejects a port that leaves a file of the original
  patch untouched (a file upstream deleted is exempt). Acceptance: tests for
  a reverted and a partial port (both rejected, red without the check) and
  for a file deleted upstream (accepted).
- **T030** — `test_does_not_replace_regular_current_or_follow_a_symlink_lock`
  failed under umask 0002: its data directory was group-writable, so
  `update-release` stopped at the unsafe-path check before the check the test
  asserts. The test creates the directory private, like `update-release`.
  Acceptance: the suite passes under umask 0002 and 0022.
- **T024** — Every v1.33.0 port build died in the `port-build / unit` job:
  shellcheck 0.12, which CI installs at run time, rejects `gh api … | grep -q .`
  (SC2337). The check also raced: with `pipefail`, `grep -q` exiting after the
  first match can make the pipeline fail on SIGPIPE in the writer. The
  "revision already released" check now captures the list and tests `-n`.
- **T023** — The port agent could not use the Rust toolchain: rustup read
  `1.100.0` from upstream's `rust-toolchain.toml`, tried to add its IDE
  components and wasm targets, and failed writing to the read-only
  `RUSTUP_HOME` (`could not create temp file …/rustup/tmp/…: Permission
  denied`) in the agent session and in the validation cargo alike.
  `port-agent` now selects the pinned channel with `RUSTUP_TOOLCHAIN`, like
  `build-release` and `ci-tests`, and the port-agent tests cover it.
- **T022** — The port job died in `ci-setup-linux` on the runner's own CMake:
  `/usr/local/bin/cmake` (3.31.6 from the runner image) precedes `/usr/bin`,
  so the pinned 3.31.10 installed by the script was not the active one and its
  exact-version check failed before the port agent ran. The script now points
  `/usr/local/bin/{cmake,ctest,cpack}` at the pinned build as well (a fresh
  container has none of them there and is unaffected).
- **T021** — Automatic updates failed on an expected exit status: the
  workflow shell's `errexit` aborted `resolve` when `apply-patches` returned 3
  (a patch needs porting) so the port never started, and `port` would have
  died the same way on `port-agent`'s 4/1; both steps capture the status now,
  covered by a test that runs the real step scripts.
- **T001** — Initial Zevi: rebranding and run configurations patches, CI,
  installer and updater, methodology files; first publication.
- **T004** — First real CI run: `v1.32.0-zevi.1` published with a verified
  attestation (bundle ~40 min on a GitHub-hosted runner); fixed the
  compiler/linker, CMake and `stop-user` on Ubuntu 20.04.
- **T012** — Harden port builds against cache poisoning (P1–P3 of the T001 review).
- **T003** — Research long-open popular Zed requests: ranked candidates
  in `docs/candidates.md`; features became T006–T011.

