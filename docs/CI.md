# Zevi CI: build, port and release

Zevi = stable Zed tag + `patches/series`. Everything is automated in GitHub
Actions; a laptop only downloads and verifies releases.

## Scripts

| Script | Purpose |
|---|---|
| `scripts/apply-patches TAG DIR` | Fetch `refs/tags/TAG` from upstream, apply the series with `git apply --index` (binary hunks included), one commit per patch, then copy `branding/resources/*.png` over `crates/zed/resources/` (own commit). Exit 3 + `failed_patch=NAME` when a patch does not apply; `--until NAME` stops before a patch (no icons); `--report FILE` writes key=value results. |
| `scripts/revision-id TAG` | sha256 over the tag and every bundle input (series, patches, branding icons, `apply-patches`, `build-release`, `check-desktop-entry`, `ci-setup-linux`, `build.yml`, the `zed-env` action). A release with the same revision is never built twice. |
| `scripts/build-release TAG OUT` | Apply the series, check toolchain/Cargo.lock invariants, run upstream `script/bundle-linux --skip-sentry`, check the bundle (names are read from the bundle, not hardcoded) and its desktop entry with `check-desktop-entry`. |
| `scripts/check-desktop-entry FILE` | Fails when the desktop entry registers a URL scheme (`x-scheme-handler/*` in `MimeType`): `zed://` links belong to Zed, Zevi must not take them over. |
| `scripts/ci-setup-linux TAG` | Root-only, for the `ubuntu:20.04` build container and directly on the port runner: apt.llvm.org clang-18, upstream `script/linux` of the tag and a pinned CMake 3.31 over the distro/image one. |
| `scripts/ci-tests SRC` | `cargo fmt --all -- --check` of the patched tree (upstream is rustfmt-clean, so a difference comes from a patch), debug-profile `cargo test` of `tasks_ui title_bar project_panel project` (Run Configurations filters, one cargo call), `cargo test -p tasks_ui --lib`, upstream `script/clippy` for the same crates; `uv` on PATH via `astral-sh/setup-uv`. |
| `scripts/run-isolated USER -- CMD` | Runs patch code as an unprivileged account with an allow-listed environment (no tokens or keys). |
| `scripts/stop-user USER` | Kills all processes of such an account (bounded `kill -KILL -1` loop). |
| `scripts/gui-smoke APP` | Xvfb + lavapipe, isolated HOME/XDG and `--user-data-dir`: the window must appear, its X11 `WM_CLASS` must name the bundle's desktop entry (and equal `--app-id`; CI passes `dev.zevi.Zevi`, so docks show the window as Zevi, not Zed), with `--data-name` (CI: `zevi`) the editor must have created `$XDG_CACHE_HOME/<name>` (Zed derives it, like its config/data directories and single-instance socket, from its app name; `--user-data-dir` does not move it), and the editor must stay alive; `--run-file` runs a script through the project panel's "Run 'file'" menu (keyboard only, waits on window content, no sleeps). |
| `scripts/port-agent --tag TAG` | Port failing patches with OpenCode and a list of models (see below). |
| `scripts/update-release` | Laptop updater: checks that `gh attestation verify` supports `--signer-workflow`, `--source-ref` and `--deny-self-hosted-runners` (old distribution gh fails closed with a readable message), latest release, `SHA256SUMS`, `gh attestation verify`, smoke check, atomic switch; refuses an older release than the active one unless `--tag`/`--allow-downgrade`; keeps the active, the previous and the 3 newest other releases (pruning only warns on errors and skips a release a process still runs from); `--build-local` builds from source instead. |
| `scripts/install` | Laptop install/uninstall; generates the systemd user units with the actual paths (see below). |
| `scripts/release-tag TAG` | Next `TAG-zevi.N` and whether it may become "latest" (only if ≥ every existing release by Zed version, then N). |
| `scripts/install-rustup` | Pinned, sha256-verified rustup-init (1.29.3) for CI. |
| `scripts/lint` | shellcheck + actionlint. |

## Workflows

`update.yml` (daily cron, `workflow_dispatch` with optional `tag`, push to
`main` touching `patches/`, `scripts/` or `.github/`):

1. **resolve** (`contents: read`, `issues: read`): latest stable Zed release
   (not draft/prerelease) or the given tag; `revision-id`; skip if a release
   body contains `zevi-revision: <revision>`, or — on the cron only — if an
   open issue recorded this tag+revision as failed less than ~20 h ago (so a
   known failure is retried at most once a day); try `apply-patches`.
2. **build** (`build.yml`, `contents: read`) when the series applies:
   `unit` (unittest, shellcheck, actionlint), `bundle` (container
   `ubuntu:20.04`, glibc 2.31 like upstream's own Linux release, target and
   caches on `/mnt`), `cargo-tests`, `gui-smoke` (needs `bundle`).
3. **port** (`port.yml`, `contents: read`) when it does not: `port-agent`;
   then **port-build** (`build.yml` with the ported patches artifact). If that
   build fails, **port-retry** runs once more starting with the next model and
   the failure logs, then **port-retry-build**.
4. **merge** (`contents: write`, `pull-requests: write`, main only): copies
   only `patches/series` and `patches/*.patch` from the tested artifact,
   checks the revision equals the tested one, pushes `port/<tag>`, opens a PR
   and squash-merges it with `GITHUB_TOKEN`.
5. **release** (`contents: write`, `id-token: write`, `attestations: write`,
   main only): rechecks revision and checksums, picks `<tag>-zevi.N`
   (N = previous N for this Zed tag + 1; `--latest=true` only if it sorts at
   or above every existing release), creates the provenance attestation
   and the release with `zevi-linux-x86_64.tar.gz`, `zevi-build-info.json`,
   `SHA256SUMS` and notes (Zed version, commit, patch list, revision marker).
6. **report-failure** (`issues: write`): one open issue per Zed tag
   ("Automatic update to Zed vX failed"); later failures update its body and
   add a comment instead of opening duplicates.

Events created with `GITHUB_TOKEN` (the port push, PR, merge, release) do not
start new workflow runs, so everything above happens inside one run.

**Revision vs. build settings.** The revision covers the sources and build
scripts, not the repository variables `ZEVI_RELEASE_LTO`,
`ZEVI_RELEASE_DEBUG` or `ZEVI_TARGET_CACHE_MAX_MB`: changing them does not
produce a new release by itself. Run the workflow manually after pushing a
change, or change an input file, to rebuild with new settings.

**Caches.** Only trusted builds (series from `main`, no port artifact)
restore and save caches, under the `zevi-main-*` keys, and only the Cargo
registry (`/mnt/zevi/build-cargo`) and the release `target/`. No executables
come from a cache: the pinned rustup (sha256-checked) and the Zed toolchain
are installed on every run. `port.yml` and port builds neither restore nor
save any cache.

**Patch code runs unprivileged.** Everything that executes code from the
patches — `build-release`, `ci-tests` (build scripts, proc macros, tests) and
the built editor in `gui-smoke` — runs through `scripts/run-isolated` as a
separate account (`zevibuild` in the build containers, `zevismoke` on the
smoke-test host, `zeviagent` for the port agent) with an allow-listed
environment (never a variable named like a token, secret, password or key):
no `GITHUB_TOKEN`, `ACTIONS_RUNTIME_TOKEN`/`ACTIONS_CACHE_URL` or provider
keys, no sudo, no access to the runner's home or to the memory of root's or
the runner's processes.

- Tools stay root-owned and read-only for these accounts: rustup,
  `$CARGO_HOME/bin` and the toolchain are installed by root before any patch
  code runs (`ci-setup-linux --toolchain`, then `ZEVI_TOOLCHAIN_PREINSTALLED=1`)
  and `$CARGO_HOME/bin` is not added to `GITHUB_PATH`. `zevibuild` owns only
  `build-cargo`, `target`, `target-tests`, `cache`, `src` and `out` under
  `/mnt/zevi`. Root steps after patch code use
  `PATH=/usr/sbin:/usr/bin:/sbin:/bin`; `run-isolated` and `stop-user`
  resolve their own tools from fixed paths.
- Logs are written by root into root-owned directories. `gui-smoke`
  results are copied after `scripts/stop-user` with
  `rsync --no-links --no-specials --no-devices` into a runner directory, and
  only that copy is uploaded (upload-artifact follows symlinks). In
  `gui-smoke`, `$SMOKE` and `$SMOKE/bin` belong to root; `zevismoke` owns only
  `app/` (which it unpacks itself) and the screenshot directories.
- `scripts/stop-user` kills the account's leftover processes before root
  reads its output, saves caches or uploads artifacts.

**Residual risk.**

- Escaping one of these accounts (a kernel, container or runner
  vulnerability) would give access to the job's tokens; in a port run on
  `main` such code could then write `zevi-main-*` cache entries with
  predictable keys, and a poisoned `target/` holds compiled build scripts a
  later trusted build would run. Clear the Actions caches after a suspicious
  port.
- Once a port is merged, its code is trusted by definition: later builds
  run it with cache write access. A harmful change that passes every check
  is released automatically (the project's decision); the tests are the
  only safeguard, and clearing caches does not undo the merged patch.
- `script/bundle-linux` calls `rustup target add` for the musl target as
  the build account; this relies on rustup treating an already installed
  target as a no-op on a read-only `RUSTUP_HOME`.

**Pinning.** Third-party actions are pinned by commit SHA (version in a
comment), the build container by image digest, OpenCode (`2.5.1`), Claude
Code (`2.1.347`), uv (`0.13.15`) and rustup-init (sha256) by version.

## Porting agent

OpenCode CLI is the single harness for every provider
(`opencode run --standalone --auto --format json --model provider/model`,
configuration via `OPENCODE_CONFIG_CONTENT`; PlusVibe is a custom
`@opencode/ai/providers/openai-compatible` provider with
`PLUSVIBE_BASE_URL`). For each failing patch, models from
`PORT_AGENT_MODELS` are tried in order:

- a model whose provider has no secret is skipped (notice in the log);
- each attempt starts from a fresh copy of "upstream + earlier patches"
  **without `.git`** and a fresh HOME/XDG/TMPDIR; afterwards the agent's
  processes are killed and its files in `/tmp`, `/var/tmp`, `/dev/shm` and
  its HOME are deleted;
- the agent runs as the unprivileged account `zeviagent` (no sudo, runner home
  not readable) with `env -i` and only its own provider's key, handed over on
  stdin (never in argv or a parent environment). The keys are written by a
  separate step to a runner-only file; the port step has no secrets in its
  environment. The job's `GITHUB_TOKEN` is read-only and the checkout keeps
  no credentials;
- the patch is regenerated in a clean runner-owned copy of the base (rsync of
  the agent's tree without `.git`; any `.git` the agent created rejects the
  attempt; git runs with `core.fsmonitor`/`core.hooksPath` disabled and
  without external diff/textconv). `cargo metadata`/`cargo check` execute
  agent-written build scripts, so they also run as `zeviagent` with `env -i`
  and no keys (agent-owned `CARGO_HOME` and target dir, deleted and
  recreated empty for every agent run and every validation); both select the
  channel pinned by `rust-toolchain.toml` with `RUSTUP_TOOLCHAIN`, so rustup
  never installs the file's IDE components or wasm targets into the
  read-only toolchain;
- after each attempt all processes of `zeviagent` are killed
  (`kill -KILL -1` as that account, repeated until `pgrep` finds none);
  `zeviagent` is listed in `/etc/cron.deny` and `/etc/at.deny`;
- port logs are redacted as they are written and are not uploaded when the
  run is cancelled;
- logs, the report and `attempts.json` are redacted (exact key values); a
  patch containing a key value is rejected;
- per-attempt timeout (`PORT_AGENT_ATTEMPT_TIMEOUT`, default 2700 s);
- errors (429/5xx/quota/timeout) or a failed validation move on to the next
  model; validation = regenerated patch applies in series, no forbidden paths
  (`rust-toolchain*`, `.cargo/`, `.github/`), every file of the original patch
  is still changed (unless upstream deleted it), `cargo metadata --locked`,
  `cargo check` of the touched crates;
- the Markdown report (which model did what) goes to the job summary, the PR
  and, on failure, the issue.

## GitHub setup (repository owner)

1. Secrets (Settings → Secrets and variables → Actions → Secrets), any subset:
   `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `CLAUDE_CODE_OAUTH_TOKEN`
   (only for `claude-agent/...` models, from `claude setup-token`; untested in
   CI), `PLUSVIBE_API_KEY`.
2. Variables: `PORT_AGENT_MODELS` (e.g.
   `openai/<model> anthropic/<model> plusvibe/<model>`), `PLUSVIBE_BASE_URL`
   (https, OpenAI-compatible). Optional: `OPENCODE_VERSION` (default 2.5.1),
   `CLAUDE_CODE_VERSION` (default 2.1.347),
   `PORT_AGENT_ATTEMPT_TIMEOUT`, `ZEVI_RELEASE_LTO` (default `false`; upstream
   uses `thin`), `ZEVI_RELEASE_DEBUG` (default `0`), `ZEVI_TARGET_CACHE_MAX_MB`,
   `ZEVI_SMOKE_RUN_FILE=required` to make the Run File GUI check blocking.
3. Settings → Actions → General: allow GitHub Actions to **create and approve
   pull requests**; keep "Read repository contents" as the default token
   permission (jobs request what they need).
4. Branch protection for `main`, if any, must allow the bot's squash merge
   without required reviews or status checks (checks never run on PRs made
   by `GITHUB_TOKEN`); otherwise the merge step fails and an issue is opened.
5. Laptop: `gh auth login` (attestation checks use the GitHub API), then
   `scripts/install --enable-timer`.

## Laptop layout

| Path | Owner |
|---|---|
| `~/.local/share/zevi-releases/{releases/,current,bin/}` | `install` / `update-release` |
| `~/.config/zevi-releases/update.conf` | `install` (`repo = vlakir/zevi` by default) |
| `~/.local/share/applications/dev.zevi.Zevi.desktop` | `install` (marked `X-Zevi-Managed=true`) |
| `~/.local/bin/zevi` | `install` (symlink to `bin/launch`) |
| `~/.config/systemd/user/zevi-update.{service,timer}` | `install` (generated with the actual paths; no `network-online.target`, which a user manager cannot wait for — an offline run just fails and keeps the active release) |
| `~/.config/zevi`, `~/.local/share/zevi` | the editor itself; never touched |
