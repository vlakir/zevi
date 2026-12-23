# Changelog

Notable changes, in a simplified [Keep a Changelog](https://keepachangelog.com/)
format (Added / Changed / Fixed / Removed / Deprecated / Security). Entries
for numbered tasks include the T-ID; this file is the permanent record of
completed task IDs. Milestone versions are `## [N.M.0]` and end with a short
`### Retrospective`. Automated build releases (`v<zed>-zevi.N`) are listed on
GitHub, not here.

## [Unreleased]

### Fixed
- Zevi no longer registers itself for `zed://` links: they open in Zed again.
  The desktop entry inherited from upstream claimed `x-scheme-handler/zed`;
  the release build now fails if the entry registers any URL scheme (T031).
- Zevi is Zevi again on Zed v1.33.0. The automatic port of the rebranding
  patch had kept only a stray README line (the agent took upstream's
  `script/bundle-linux` for a forbidden release script and reverted the port),
  so `v1.33.0-zevi.1` was stock-branded Zed: it used `~/.config/zed` and
  `~/.local/share/zed`, Zed's single-instance socket directory, the `zed`
  binary names and the app id `dev.zed.Zed`, which made GNOME show its
  windows under Zed's launcher. The patch is ported by hand; the desktop
  entry also names its window class (`StartupWMClass=dev.zevi.Zevi`), and the
  GUI smoke test now requires the window's `WM_CLASS` to be `dev.zevi.Zevi`
  and to match the bundle's desktop entry, and the editor to create its
  directories under the name `zevi` (T027).
- CI checks that the patched tree is rustfmt-clean; `0002` is reformatted
  after the automatic v1.33.0 port (T029).
- `update-release` explains an outdated gh (no `gh attestation verify` or
  missing options, e.g. Ubuntu's 2.46) instead of failing with a fragment of
  gh's usage text, before downloading anything (T020).
- The patch port rejects a port that leaves a file of the original patch
  untouched, and `PORTING.md` no longer reads as forbidding upstream
  `script/bundle-linux`: this is how the v1.33.0 port reduced the rebranding
  patch to a README line and still passed (T028).
- The update-release tests pass under a group-writable umask (0002) too (T030).
- CI lint passes again under current shellcheck: the release job no longer
  pipes into `grep -q` (SC2337; with `pipefail` the early exit could make the
  "revision already released" check fail on SIGPIPE), so the `unit` job no
  longer stops every build (T024).
- The patch port selects the pinned Rust channel (`RUSTUP_TOOLCHAIN`) for
  the agent and for the validation cargo, as `build-release` and `ci-tests`
  already did. rustup no longer tries to add upstream's IDE-only components
  and wasm targets to the read-only toolchain directory, which failed with
  "Permission denied" in both places for v1.33.0 (T023).
- The port job installs the pinned CMake on the GitHub-hosted runner too:
  the runner image's own `/usr/local/bin/cmake` comes first in `PATH`, so the
  activation check failed ("CMake 3.31.10 is not active") before the port
  agent ran (T022).
- The update workflow no longer fails when a patch has to be ported: the
  `resolve` and `port` steps capture the expected non-zero status of
  `apply-patches` (3 = port it) and `port-agent` (4 = no model succeeded)
  instead of being aborted by the shell's `errexit` (T021).
- CI builds on Ubuntu 20.04 use clang-18 / ld.lld-18 like upstream and a
  pinned CMake 3.31 (wasmtime needs 3.18+) (T004).
- `stop-user` really kills the build account's processes on Ubuntu 20.04
  (procps `kill -KILL -1` segfaults there; use bash's builtin) and CI
  containers run with `--init` (T004).

### Added
- Zevi rebranding of the Linux build: name, icon, data directories,
  disabled Zed auto-update (T001).
- PyCharm-style run configurations: Run 'file' in the project panel,
  automatic saved configurations, title bar selector with ▶, a
  configuration editor, and project-aware runners (T001).
- CI that follows stable Zed releases, builds, tests and publishes
  attested releases; automatic patch porting with provider failover;
  installer and verifying updater (T001).

### Security
- CI runs patch code only as unprivileged accounts that cannot modify the
  toolchain, the tools used by later root steps, log directories or the
  smoke-test tools; artifacts are collected without symlinks; port-agent
  attempts are bounded by a watchdog (T012).
