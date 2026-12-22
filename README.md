# Zevi

**Zevi is Zed with extra features.** It is a set of patches applied on top of
each stable release of the [Zed](https://github.com/zed-industries/zed) code
editor, built and published automatically for Linux.

> Zevi is an independent community project. It is not affiliated with,
> endorsed by, or supported by Zed Industries. "Zed" and the Zed logo are
> trademarks of Zed Industries, Inc. Zevi uses its own name and icon.

## Features

### Run configurations (PyCharm-style)

- **Run 'file'** in the project panel context menu runs the clicked file.
  The first run creates a run configuration in `.zed/tasks.json` and selects
  it in the title bar; **▶** reruns the selected configuration.
- **Edit Run Configurations…** opens a form: name, script path, interpreter,
  working directory, arguments (one per line), environment variables.
  Edits keep comments and unknown fields in `tasks.json`.
- Project-aware runners:
  - **Python**: the interpreter selected in the editor, otherwise the project
    manager and its existing environment: uv, Poetry, PDM, Pipenv, Conda, Pixi,
    Hatch, `.python-version`, `.tool-versions`, `requires-python`. Zevi never
    installs packages or silently falls back to the system Python.
  - **Rust** (Cargo), **Go** (modules), **JavaScript/TypeScript** (package
    manager, pinned Node version), **Lean** (Lake), and other runnable files.

More features are welcome: each one is a separate patch (see
[Contributing](#contributing)).

## Install (Linux x86_64)

Requires the [GitHub CLI](https://cli.github.com/) (`gh auth login`), which is
used to verify each release's build attestation. Distribution packages can be
too old for that (Ubuntu ships gh 2.46, which has no `gh attestation`): install
gh from GitHub's own [package repositories](https://github.com/cli/cli#installation).
`update-release` refuses to install anything with a gh that cannot verify.

```sh
git clone https://github.com/vlakir/zevi.git
zevi/scripts/install --enable-timer
```

Zevi keeps its own settings and data directories, so it can be installed
next to Zed. With `--enable-timer`, a user systemd timer installs new
releases after verifying their checksums and GitHub build attestation.
Releases are built from source in GitHub Actions; see the release notes
for the exact Zed version and patch list.

Accounts, collaboration and AI features are services of Zed Industries and
are subject to their terms.

## How releases are made

1. Once a day, CI checks for a new stable Zed release.
2. It applies `patches/series` in order, builds the bundle and runs unit,
   integration and GUI smoke tests.
3. If every check passes, a GitHub Release is published.
4. If a patch no longer applies, an AI agent ports that patch to the new
   Zed version (see [docs/PORTING.md](docs/PORTING.md)). Several providers
   are tried in order, so a rate limit on one does not stop the update. The
   ported patch goes through the same checks before it is merged and
   released; otherwise CI opens an issue.

## Contributing

Read [AGENTS.md](AGENTS.md) first: it describes the workflow (numbered
tasks, specs, one PR per task, review, quality gates). Plans live in
[BOARD.md](BOARD.md) and [BACKLOG.md](BACKLOG.md), decisions in
[DECISIONS.md](DECISIONS.md).

- One feature = one patch in `patches/`, listed in `patches/series`.
- Patches are generated with `git format-patch` from a Zed checkout of the
  matching tag; see [docs/PORTING.md](docs/PORTING.md).
- Every feature needs tests that CI can run without a human.

## License

Zevi patches and scripts are licensed under the GNU General Public License
v3.0 or later, like the Zed source code they modify. See [LICENSE](LICENSE).
