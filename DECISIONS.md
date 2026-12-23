# Architecture decisions

ADR-Lite: a compact log of decisions and their reasons. Decisions are not
edited after they are recorded; a revised decision gets a new entry that
links to the old one, which is marked "Superseded by <date>". Newest first.

## Decisions

### 2026-12-23 — zed:// links stay with Zed

- **Context:** upstream's desktop entry registers `x-scheme-handler/zed`, so
  an installed Zevi competed with Zed for `zed://` links (T031). On Linux this
  entry is the only registration: gpui's `register_url_scheme` is not
  implemented there.
- **Decision:** Zevi registers no URL scheme; `zed://` links open in Zed.
  `zevi zed://…` on the command line still works.
- **Alternatives:** keep the handler as Zed-compatible — rejected by the
  owner: Zevi must not take over Zed's links or imply it is Zed.
- **Consequences:** the rebranding patch drops `x-scheme-handler/zed` from
  `MimeType`; `build-release` fails a bundle whose desktop entry claims any
  URL scheme (`scripts/check-desktop-entry`).

### 2026-12-15 — Features must be generally useful

- **Context:** Zevi started from one user's needs (PyCharm-style run
  configurations, OpenCode, a remote dev host). It is a public project.
- **Decision:** every feature is designed for many users: environment
  details are discovered or configured, tool-specific integrations are
  opt-in, and specs name the audience.
- **Alternatives:** shipping the owner's setup and generalising later —
  rejected: hard-coded assumptions leak into patches and are expensive to
  remove once released.
- **Consequences:** slightly more design work per feature (settings,
  discovery, behaviour without the tool); reviews reject owner-specific
  assumptions.

### 2026-12-15 — Name "Zevi", own icon and data directories

- **Context:** public binaries of a modified Zed must not look like
  official Zed (https://zed.dev/brand).
- **Alternatives:** Zest (taken by developer tools, including a `zest`
  CLI), Zepp (Zepp Health has a developer IDE), Zep (getzep.com, and one
  letter from "Zed"); several others were taken in package registries.
- **Consequences:** binary `zevi`, app id `dev.zevi.Zevi`, directories
  `~/.config/zevi` and `~/.local/share/zevi`; Zevi installs next to Zed.
  Built-in Zed auto-update is disabled.

### 2026-12-15 — Patch series on top of stable Zed (VSCodium model)

- **Context:** features must survive every upstream release with minimal
  maintenance and stay reviewable.
- **Alternatives:** a long-lived fork branch — rejected: every upstream
  release becomes a large merge, and the repository carries all of Zed.
  An extension — rejected: Zed's extension API cannot add UI such as
  toolbar widgets or context-menu entries.
- **Consequences:** one patch per feature in `patches/series`, binary
  branding files outside the patches. A failing patch is ported in
  isolation.

### 2026-12-15 — Build and release in GitHub Actions; clients only download

- **Context:** a local Zed build takes ~25 minutes and ~7.5 GB RAM.
- **Consequences:** releases carry SHA256SUMS and a build provenance
  attestation; `scripts/update-release` verifies both before activating
  (fail closed). Builds run in an `ubuntu:20.04` container for glibc
  compatibility. A local build stays available as `--build-local`.

### 2026-12-15 — Automatic patch porting with provider failover, auto-merge

- **Context:** the owner wants releases without manual work; AI providers
  have temporary limits.
- **Alternatives:** open an issue only — rejected as the default (kept as
  the fallback); human review of every port — rejected by the owner.
- **Consequences:** one harness (OpenCode CLI) tries the models in
  `PORT_AGENT_MODELS`; a model without a secret is skipped. The agent runs
  as an unprivileged user with only its own provider key; a port is merged
  only after the full build and tests pass. Accepted risk: a malicious but
  test-passing change could be merged.
