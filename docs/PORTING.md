# Porting a Zevi patch to a new Zed release

Zevi is upstream Zed plus the patches listed in `patches/series`, applied in
order to a stable Zed tag by `scripts/apply-patches`. When Zed changes, a patch
may stop applying. This document is the instruction for whoever ports it: the
automatic porting agent (`scripts/port-agent` in CI) or a human.

## Your task (agent)

You are in a Zed source tree at the new tag. All patches of the series that
come **before** the broken one are already applied. The tree has no `.git`
directory; do not create one (or any nested repository) — the attempt is
rejected. You get:

- `<name>.orig` — the patch as it was for the previous Zed version;
- `apply-error.txt` — why `git apply` rejects it now;
- optionally `failure-*.log` — the build/test log of an earlier port attempt by
  another model that applied but failed the full build or tests.

Make the working tree contain the change described by the original patch,
adapted to the new Zed code:

1. Read the original patch completely and understand what it does: which
   features it adds, which UI it changes, which settings, actions and tests it
   touches.
2. Look at how the surrounding upstream code changed (renamed functions, moved
   files, new APIs). There is no git history here; read the current code
   instead.
3. Re-apply each hunk by hand where the context moved. New files from the
   patch are created as they are unless the code they use has changed.
4. Keep the behavior of the original patch. Do not add features, do not
   remove features, do not "improve" unrelated code, and keep the original
   tests (adapt them to API changes only).
5. Follow upstream style; the result must compile with the pinned toolchain.
   If `cargo` is available you may run `cargo check -p <crate>` on the crates
   you touched; the harness runs it anyway.
6. If `failure-*.log` exists, fix exactly the problems shown there.

Rules:

- Change only files the original patch changes, plus files strictly needed for
  the adaptation (for example a moved module). Explain such additions in your
  final summary.
- Port every file the original patch changes. Upstream scripts such as
  `script/bundle-linux` are part of Zed, not Zevi's CI: when the original
  patch changes them, port those changes too. The harness rejects a port that
  leaves a file of the original patch untouched (unless upstream deleted it).
- Never touch `rust-toolchain.toml`, `.cargo/` or `.github/`, and do not add
  or upgrade external dependencies: `Cargo.lock` may only change in the
  dependency lists of in-tree crates (`cargo metadata --locked` must still
  pass).
- Zed's own `AGENTS.md` describes pull requests to Zed; its rules for them
  (for example the README marker line) are not part of a Zevi patch.
- Do not commit, push, open pull requests or call GitHub; you have no token
  for that. Do not read or print environment variables or credentials: logs
  are redacted and a patch containing a key is rejected.
- Do not edit other patches of the series.
- The branding icons are not part of any patch: after the whole series,
  `scripts/apply-patches` copies `branding/resources/*.png` of the Zevi
  repository over `crates/zed/resources/`. Do not add, change or delete PNG
  files in `crates/zed/resources/` and do not touch `branding/`; the harness
  rejects such changes.
- If the change cannot be ported faithfully, stop and say why instead of
  guessing; an unported patch is better than a wrong one.

Finish with a short summary: what moved upstream and how you adapted each part.

## What the harness does afterwards

`scripts/port-agent` turns your working tree into the new
`patches/<name>` (keeping the `git format-patch` header of the original, or a
plain `git diff --binary` if the original had none), rejects it when a file
of the original patch is left untouched (unless upstream deleted it), checks
that the whole
series applies to the tag (with the branding icons copied afterwards), runs
`cargo metadata --locked` and `cargo check` of every crate the series touches
up to this patch (for the current series: `tasks_ui`, `title_bar`,
`project_panel`, `project`, `workspace`, `zed_actions` and, for the
rebranding, `zed`, `cli`, `release_channel`, `paths`, `onboarding`), and only
then accepts the port. CI then builds the full
bundle, runs the tests and the GUI smoke test; if anything fails, one more
model gets the failure log. A successful port is merged into `main` as a pull
request and released automatically.

## Porting by hand

```sh
tag=v1.33.0
scripts/apply-patches "$tag" /tmp/zevi-src        # prints failed_patch=NAME, exit 3
scripts/apply-patches --until NAME "$tag" /tmp/zevi-port
cd /tmp/zevi-port
git apply --reject ~/zevi/patches/NAME             # then resolve the *.rej hunks
git add -A
# Plain diff patches:
git diff --cached --binary HEAD > ~/zevi/patches/NAME
# Patches with a format-patch header: commit with the original message, then
#   git format-patch -1 --binary --stdout --no-signature HEAD > ~/zevi/patches/NAME
cd ~/zevi && scripts/apply-patches "$tag" /tmp/zevi-check
```

Then open a pull request; CI builds, tests and releases it after merge.
