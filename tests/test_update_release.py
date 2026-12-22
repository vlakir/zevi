import fcntl
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path


UPDATER = Path(__file__).resolve().parents[1] / "scripts" / "update-release"
REPO = "example/zevi"
ARCHIVE = "zevi-linux-x86_64.tar.gz"

# A stand-in for the GitHub CLI. Releases live in $FAKE_GH/releases/<tag>/
# with a release.json; $FAKE_GH/latest names the latest release.
FAKE_GH = r"""#!/usr/bin/env python3
import json, os, shutil, sys
from pathlib import Path

root = Path(os.environ["FAKE_GH"])
args = sys.argv[1:]
with open(root / "calls.log", "a", encoding="utf-8") as log:
    log.write(json.dumps(args) + "\n")
if args[:2] == ["auth", "status"]:
    sys.exit(0 if os.environ.get("FAKE_GH_AUTH", "ok") == "ok" else 1)
if args[:2] == ["release", "view"]:
    rest = args[2:]
    tag = rest[0] if rest and not rest[0].startswith("-") else (root / "latest").read_text().strip()
    assert rest[rest.index("--repo") + 1] == os.environ["EXPECT_REPO"]
    info = root / "releases" / tag / "release.json"
    if not info.exists():
        print("release not found", file=sys.stderr)
        sys.exit(1)
    print(info.read_text())
    sys.exit(0)
if args[:2] == ["release", "download"]:
    tag = args[2]
    assert args[args.index("--repo") + 1] == os.environ["EXPECT_REPO"]
    patterns = [args[i + 1] for i, a in enumerate(args) if a == "--pattern"]
    target = Path(args[args.index("--dir") + 1])
    target.mkdir(parents=True)
    for name in patterns:
        shutil.copy(root / "releases" / tag / name, target / name)
    sys.exit(0)
if args[:2] == ["attestation", "verify"] and "--help" in args:
    gh_version = os.environ.get("FAKE_GH_VERSION", "current")
    if gh_version == "no-attestation":
        print('unknown command "attestation" for "gh"\n\nAvailable commands:\n  workflow', file=sys.stderr)
        sys.exit(1)
    options = ["--repo", "--signer-workflow", "--source-ref", "--deny-self-hosted-runners"]
    if gh_version == "no-source-ref":
        options.remove("--source-ref")
    print("Verify the integrity and provenance of an artifact\n\nFLAGS\n" + "\n".join(options))
    sys.exit(0)
if args[:2] == ["attestation", "verify"]:
    if os.environ.get("FAKE_GH_ATTEST", "ok") != "ok":
        print("no matching attestations found", file=sys.stderr)
        sys.exit(1)
    sys.exit(0)
print("unexpected gh call: " + " ".join(args), file=sys.stderr)
sys.exit(2)
"""

LOCAL_BUILDER = """#!/bin/sh
set -eu
tag=$1
out=$2
printf '%s\\n' "$tag" >> "$BUILD_LOG"
case "$out" in
    "$XDG_DATA_HOME/zevi-releases/releases/.stage-"*/app) ;;
    *) exit 40 ;;
esac
test ! -e "$out"
mkdir -p "$out/bin" "$out/libexec"
test "${BUILD_RESULT:-ok}" != "fail" || exit 42
printf '#!/bin/sh\\nprintf "Zevi %%s abc – x\\\\n" "%s"\\n' "${tag#v}" > "$out/bin/zevi"
printf '#!/bin/sh\\nprintf "Usage: zevi-editor [OPTIONS]\\\\n"\\n' > "$out/libexec/zevi-editor"
chmod +x "$out/bin/zevi" "$out/libexec/zevi-editor"
patch="$(dirname "$0")/../patches/0100-test.patch"
case "${EDIT_PATCH:-}" in
    change) printf 'changed during build\\n' > "$patch" ;;
    restore)
        cp "$patch" "$out/original.patch"
        printf 'changed during build\\n' > "$patch"
        cat "$out/original.patch" > "$patch"
        rm "$out/original.patch"
        ;;
esac
"""


def script(content):
    data = content.encode()
    info = tarfile.TarInfo()
    info.size = len(data)
    info.mode = 0o755
    return info, data


def bundle(version, *, name="Zevi", editor_ok=True, extra=None):
    """Build an application archive like the CI release asset."""
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
        for directory in ("zevi.app", "zevi.app/bin", "zevi.app/libexec"):
            info = tarfile.TarInfo(directory)
            info.type = tarfile.DIRTYPE
            info.mode = 0o755
            archive.addfile(info)
        files = {
            "zevi.app/bin/zevi": f'#!/bin/sh\n[ "$1" = --version ] || exit 41\n'
            f'printf "{name} {version} abc – /x\\n"\n',
            "zevi.app/libexec/zevi-editor": '#!/bin/sh\n[ "$1" = --help ] || exit 43\n'
            + ("printf 'Usage: zevi-editor [OPTIONS]\\n'\n" if editor_ok else "exit 44\n"),
        }
        for path, content in files.items():
            info, data = script(content)
            info.name = path
            archive.addfile(info, io.BytesIO(data))
        for path, content in (extra or {}).items():
            info, data = script(content)
            info.name = path
            archive.addfile(info, io.BytesIO(data))
    return buffer.getvalue()


@unittest.skipIf(os.geteuid() == 0, "the updater intentionally refuses to run as root")
class UpdateReleaseTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="update-release-test-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        scripts = self.root / "scripts"
        scripts.mkdir()
        self.updater = scripts / UPDATER.name
        shutil.copy2(UPDATER, self.updater)
        tools = self.root / "tools"
        tools.mkdir()
        self.write_executable(tools / "gh", FAKE_GH.replace("/usr/bin/env python3", sys.executable))
        self.gh = self.root / "gh"
        (self.gh / "releases").mkdir(parents=True)
        xdg = self.root / "data with spaces"
        self.data = xdg / "zevi-releases"
        self.current = self.data / "current"
        self.releases = self.data / "releases"
        self.config = self.root / "config"
        self.env = {
            **os.environ,
            "XDG_DATA_HOME": str(xdg),
            "XDG_CONFIG_HOME": str(self.config),
            "FAKE_GH": str(self.gh),
            "EXPECT_REPO": REPO,
            "PATH": f"{tools}:/usr/bin:/bin",
        }

    @staticmethod
    def write_executable(path, content):
        path.write_text(content, encoding="utf-8")
        path.chmod(0o700)

    def publish(self, tag, archive=None, *, sums=None, draft=False, prerelease=False, latest=True):
        release = self.gh / "releases" / tag
        release.mkdir()
        version = tag[1:].split("-", 1)[0]
        archive = bundle(version) if archive is None else archive
        (release / ARCHIVE).write_bytes(archive)
        if sums is None:
            sums = f"{hashlib.sha256(archive).hexdigest()}  {ARCHIVE}\n"
        (release / "SHA256SUMS").write_text(sums, encoding="ascii")
        (release / "release.json").write_text(json.dumps({
            "tagName": tag,
            "isDraft": draft,
            "isPrerelease": prerelease,
            "assets": [{"name": ARCHIVE}, {"name": "SHA256SUMS"}],
        }))
        if latest:
            (self.gh / "latest").write_text(tag)

    def run_update(self, *args, **env):
        return subprocess.run(
            [sys.executable, self.updater, *args],
            env={**self.env, **env},
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )

    def calls(self):
        log = self.gh / "calls.log"
        if not log.exists():
            return []
        return [json.loads(line) for line in log.read_text().splitlines()]

    def downloads(self):
        return [call[2] for call in self.calls() if call[:2] == ["release", "download"]]

    def install_initial(self, tag="v1.2.3-zevi.1"):
        self.publish(tag)
        first = self.run_update("--repo", REPO)
        self.assertEqual(first.returncode, 0, first.stderr)
        return os.readlink(self.current)

    def assert_unchanged(self, previous, releases_before):
        self.assertEqual(os.readlink(self.current), previous)
        self.assertEqual(set(self.releases.iterdir()), releases_before)

    def test_installs_latest_release_after_all_checks(self):
        self.publish("v1.32.0-zevi.1")
        result = self.run_update("--repo", REPO)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertRegex(os.readlink(self.current), r"^releases/v1\.32\.0-zevi\.1-[^/]+/app$")
        self.assertTrue((self.current / "bin" / "zevi").is_file())
        attest = [call for call in self.calls() if call[:2] == ["attestation", "verify"] and "--help" not in call]
        self.assertEqual(len(attest), 1)
        self.assertIn("--repo", attest[0])
        self.assertIn(f"{REPO}/.github/workflows/update.yml", attest[0])
        self.assertIn("refs/heads/main", attest[0])
        self.assertIn("--deny-self-hosted-runners", attest[0])
        release_dir = self.current.resolve().parent
        self.assertFalse((release_dir / "download").exists())

    def test_repository_from_install_config(self):
        (self.config / "zevi-releases").mkdir(parents=True)
        (self.config / "zevi-releases" / "update.conf").write_text(f"# written by install\nrepo = {REPO}\n")
        self.publish("v1.2.3-zevi.1")
        result = self.run_update()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.downloads(), ["v1.2.3-zevi.1"])

    def test_default_repository(self):
        self.publish("v1.2.3-zevi.1")
        result = self.run_update(EXPECT_REPO="vlakir/zevi")
        self.assertEqual(result.returncode, 0, result.stderr)
        attest = [call for call in self.calls() if call[:2] == ["attestation", "verify"] and "--help" not in call]
        self.assertIn("vlakir/zevi/.github/workflows/update.yml", attest[0])

    def test_rejects_invalid_repository(self):
        for repo in ("example", "../x/y", "a/b/c", "x/y\n", "x/.."):
            with self.subTest(repo=repo):
                result = self.run_update(f"--repo={repo}")
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("invalid GitHub repository", result.stderr)
        self.assertEqual(self.calls(), [])
        (self.config / "zevi-releases").mkdir(parents=True)
        (self.config / "zevi-releases" / "update.conf").write_text("repo = not-a-repo\n")
        result = self.run_update()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("invalid GitHub repository", result.stderr)

    def test_same_release_skips_download(self):
        previous = self.install_initial()
        result = self.run_update("--repo", REPO)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("already active", result.stdout)
        self.assertEqual(os.readlink(self.current), previous)
        self.assertEqual(self.downloads(), ["v1.2.3-zevi.1"])

    def test_switches_to_new_release_and_keeps_previous(self):
        previous = self.install_initial()
        self.publish("v1.3.0-zevi.1")
        result = self.run_update("--repo", REPO)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertRegex(os.readlink(self.current), r"^releases/v1\.3\.0-zevi\.1-[^/]+/app$")
        self.assertTrue((self.data / previous / "bin" / "zevi").is_file())
        self.assertIn("Previous target preserved", result.stdout)

    def test_explicit_tag_and_patch_revision(self):
        self.install_initial("v1.2.3-zevi.1")
        self.publish("v1.2.3-zevi.2", latest=False)
        result = self.run_update("--repo", REPO, "--tag", "v1.2.3-zevi.2")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertRegex(os.readlink(self.current), r"^releases/v1\.2\.3-zevi\.2-")

    def test_checksum_problems_keep_current(self):
        previous = self.install_initial()
        before = set(self.releases.iterdir())
        cases = {
            "v1.3.0-zevi.1": "0" * 64 + f"  {ARCHIVE}\n",
            "v1.3.0-zevi.2": "0" * 64 + "  other.tar.gz\n",
            "v1.3.0-zevi.3": "",
        }
        for tag, sums in cases.items():
            with self.subTest(tag=tag):
                self.publish(tag, sums=sums)
                result = self.run_update("--repo", REPO)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("SHA256SUMS", result.stderr)
                self.assert_unchanged(previous, before)

    def test_attestation_failure_fails_closed(self):
        previous = self.install_initial()
        before = set(self.releases.iterdir())
        self.publish("v1.3.0-zevi.1")
        result = self.run_update("--repo", REPO, FAKE_GH_ATTEST="fail")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("attestation", result.stderr)
        self.assert_unchanged(previous, before)

    def test_missing_or_unauthenticated_gh_fails_closed(self):
        self.publish("v1.2.3-zevi.1")
        empty = self.root / "empty-path"
        empty.mkdir()
        result = self.run_update("--repo", REPO, PATH=str(empty))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("GitHub CLI (gh) is required", result.stderr)
        result = self.run_update("--repo", REPO, FAKE_GH_AUTH="fail")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("gh auth login", result.stderr)
        self.assertFalse(self.current.exists())

    def test_gh_without_attestation_support_fails_closed(self):
        previous = self.install_initial()
        before = set(self.releases.iterdir())
        self.publish("v1.3.0-zevi.1")
        (self.gh / "calls.log").unlink()
        result = self.run_update("--repo", REPO, FAKE_GH_VERSION="no-attestation")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("lacks the command itself", result.stderr)
        self.assertIn("install a current gh", result.stderr)
        self.assert_unchanged(previous, before)
        result = self.run_update("--repo", REPO, FAKE_GH_VERSION="no-source-ref")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("lacks --source-ref", result.stderr)
        self.assert_unchanged(previous, before)
        # Nothing was downloaded or verified with an unsuitable gh.
        self.assertEqual([call[:2] for call in self.calls() if call[0] != "auth"],
                         [["attestation", "verify"]] * 2)

    def test_smoke_check_failure_keeps_current(self):
        previous = self.install_initial()
        before = set(self.releases.iterdir())
        bad = {
            "v1.3.0-zevi.1": bundle("1.3.00"),
            "v1.3.0-zevi.2": bundle("1.3.0", editor_ok=False),
            "v1.3.0-zevi.3": bundle("1.3.0", extra={"zevi.app/bin/second": "#!/bin/sh\n"}),
        }
        for tag, archive in bad.items():
            with self.subTest(tag=tag):
                self.publish(tag, archive)
                result = self.run_update("--repo", REPO)
                self.assertNotEqual(result.returncode, 0)
                self.assert_unchanged(previous, before)

    def test_rejects_unsafe_archive(self):
        previous = self.install_initial()
        before = set(self.releases.iterdir())
        self.publish("v1.3.0-zevi.1", bundle("1.3.0", extra={"../escape": "x"}))
        result = self.run_update("--repo", REPO)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.releases / "escape").exists())
        self.assert_unchanged(previous, before)

    def test_rejects_unpublished_or_invalid_releases(self):
        for tag in ("../v1.2.3-zevi.1", "v1.2.3", "v1.2.3-zevi.0", "v1.2.3-zevi.1\n"):
            with self.subTest(tag=tag):
                self.assertNotEqual(self.run_update("--repo", REPO, "--tag", tag).returncode, 0)
        self.publish("v1.2.3-zevi.1", prerelease=True)
        self.assertNotEqual(self.run_update("--repo", REPO).returncode, 0)
        self.publish("v1.2.4-zevi.1", draft=True)
        self.assertNotEqual(self.run_update("--repo", REPO).returncode, 0)
        self.publish("v1.2.5")
        self.assertNotEqual(self.run_update("--repo", REPO).returncode, 0)
        self.assertEqual(self.downloads(), [])
        self.assertFalse(self.current.exists())

    def test_refuses_downgrade_unless_explicit(self):
        self.install_initial("v1.3.0-zevi.2")
        active = os.readlink(self.current)
        self.publish("v1.2.9-zevi.5")
        result = self.run_update("--repo", REPO)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("refusing to downgrade", result.stderr)
        self.assertEqual(os.readlink(self.current), active)
        self.publish("v1.3.0-zevi.1")
        result = self.run_update("--repo", REPO)
        self.assertIn("refusing to downgrade", result.stderr)
        result = self.run_update("--repo", REPO, "--allow-downgrade")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertRegex(os.readlink(self.current), r"v1\.3\.0-zevi\.1-")
        result = self.run_update("--repo", REPO, "--tag", "v1.2.9-zevi.5")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_keeps_active_previous_and_three_older_releases(self):
        tags = [f"v1.{minor}.0-zevi.1" for minor in range(1, 8)]
        for number, tag in enumerate(tags):
            self.publish(tag)
            result = self.run_update("--repo", REPO)
            self.assertEqual(result.returncode, 0, result.stderr)
            newest = self.current.resolve().parent
            os.utime(newest, (1000 + number, 1000 + number))
        names = sorted(path.name.rsplit("-", 1)[0] for path in self.releases.iterdir())
        self.assertEqual(names, [t for t in tags[2:]])
        self.assertRegex(os.readlink(self.current), r"v1\.7\.0-zevi\.1-")

    def test_prune_skips_running_releases_and_only_warns(self):
        tags = [f"v1.{minor}.0-zevi.1" for minor in range(1, 6)]
        for number, tag in enumerate(tags[:4]):
            self.publish(tag)
            self.assertEqual(self.run_update("--repo", REPO).returncode, 0)
            os.utime(self.current.resolve().parent, (1000 + number, 1000 + number))
        oldest, second = sorted(self.releases.iterdir(), key=lambda p: p.stat().st_mtime)[:2]
        # A fake /proc: a process runs the oldest release's editor.
        proc = self.root / "proc" / "4242"
        proc.mkdir(parents=True)
        (proc / "exe").symlink_to(oldest / "app" / "libexec" / "zevi-editor")
        # The second oldest cannot be deleted (read-only parent of its content).
        (second / "app" / "bin").chmod(0o500)
        self.addCleanup((second / "app" / "bin").chmod, 0o700)
        self.publish(tags[4])
        # Keep none of the older ones beyond active/previous to force pruning.
        result = self.run_update("--repo", REPO, ZEVI_PROC_ROOT=str(self.root / "proc"),
                                 ZEVI_KEEP_OLD_RELEASES="0")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f"keeping {oldest.name}: a process is running from it", result.stderr)
        self.assertIn(f"could not remove {second.name}", result.stderr)
        self.assertTrue(oldest.exists())
        self.assertRegex(os.readlink(self.current), r"v1\.5\.0-zevi\.1-")

    def test_invalid_keep_setting_only_warns(self):
        self.install_initial()
        self.publish("v1.3.0-zevi.1")
        result = self.run_update("--repo", REPO, ZEVI_KEEP_OLD_RELEASES="many")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("warning: not pruning", result.stderr)

    def test_lock_contention_leaves_current_alone(self):
        previous = self.install_initial()
        self.publish("v1.3.0-zevi.1")
        with (self.data / "update.lock").open("rb") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            result = self.run_update("--repo", REPO)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("already running", result.stderr)
        self.assertEqual(os.readlink(self.current), previous)

    def test_does_not_replace_regular_current_or_follow_a_symlink_lock(self):
        self.publish("v1.3.0-zevi.1")
        # Private like the directories update-release creates (umask 077), so
        # the result does not depend on the caller's umask.
        self.data.parent.mkdir(mode=0o700)
        self.data.mkdir(mode=0o700)
        self.current.write_text("keep me", encoding="utf-8")
        result = self.run_update("--repo", REPO)
        self.assertIn("non-symlink", result.stderr)
        lock = self.data / "update.lock"
        lock.unlink()
        lock.symlink_to(self.current)
        result = self.run_update("--repo", REPO)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.current.read_text(encoding="utf-8"), "keep me")
        self.assertEqual(self.downloads(), [])


class ReleaseTagTest(unittest.TestCase):
    def choose(self, tag, existing):
        result = subprocess.run(
            [sys.executable, UPDATER.with_name("release-tag"), tag], input="\n".join(existing),
            capture_output=True, text=True, check=True)
        return dict(line.split("=", 1) for line in result.stdout.split())

    def test_numbering_and_latest(self):
        self.assertEqual(self.choose("v1.32.0", []), {"release_tag": "v1.32.0-zevi.1", "latest": "true"})
        existing = ["v1.32.0-zevi.1", "v1.32.0-zevi.10", "v1.33.0-zevi.2", "garbage", "v1.32.0"]
        self.assertEqual(self.choose("v1.32.0", existing),
                         {"release_tag": "v1.32.0-zevi.11", "latest": "false"})
        self.assertEqual(self.choose("v1.33.0", existing), {"release_tag": "v1.33.0-zevi.3", "latest": "true"})
        self.assertEqual(self.choose("v1.34.0", existing)["latest"], "true")
        self.assertEqual(self.choose("v1.9.0", ["v1.10.0-zevi.1"])["latest"], "false")


@unittest.skipIf(os.geteuid() == 0, "the updater intentionally refuses to run as root")
class BuildLocalTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="update-release-local-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        scripts = self.root / "scripts"
        scripts.mkdir()
        self.updater = scripts / UPDATER.name
        shutil.copy2(UPDATER, self.updater)
        builder = scripts / "build-release"
        builder.write_text(LOCAL_BUILDER, encoding="utf-8")
        builder.chmod(0o700)
        patches = self.root / "patches"
        patches.mkdir()
        (patches / "series").write_text("# order\n0100-test.patch\n")
        self.patch = patches / "0100-test.patch"
        self.patch.write_bytes(b"patch A\n")
        xdg = self.root / "data"
        self.data = xdg / "zevi-releases"
        self.current = self.data / "current"
        self.releases = self.data / "releases"
        self.log = self.root / "build.log"
        self.env = {**os.environ, "XDG_DATA_HOME": str(xdg), "BUILD_LOG": str(self.log)}

    def run_update(self, *args, **env):
        return subprocess.run(
            [sys.executable, self.updater, "--build-local", *args],
            env={**self.env, **env}, capture_output=True, text=True, check=False, timeout=30,
        )

    def builds(self):
        return self.log.read_text().splitlines() if self.log.exists() else []

    def test_builds_activates_and_skips_same_revision(self):
        result = self.run_update("--tag", "v1.2.3")
        self.assertEqual(result.returncode, 0, result.stderr)
        previous = os.readlink(self.current)
        self.assertRegex(previous, r"^releases/local-v1\.2\.3-[^/]+/app$")
        result = self.run_update("--tag", "v1.2.3", BUILD_RESULT="fail")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("already active", result.stdout)
        self.patch.write_bytes(b"patch B\n")
        result = self.run_update("--tag", "v1.2.3")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotEqual(os.readlink(self.current), previous)
        self.assertTrue((self.data / previous).is_dir())
        self.assertEqual(self.builds(), ["v1.2.3", "v1.2.3"])

    def test_series_changed_during_build_is_not_activated(self):
        self.assertEqual(self.run_update("--tag", "v1.2.3").returncode, 0)
        previous = os.readlink(self.current)
        before = set(self.releases.iterdir())
        for edit in ("change", "restore"):
            with self.subTest(edit=edit):
                self.patch.write_bytes(b"patch B\n")
                result = self.run_update("--tag", "v1.2.3", EDIT_PATCH=edit)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("changed during the build", result.stderr)
                self.assertEqual(os.readlink(self.current), previous)
                self.assertEqual(set(self.releases.iterdir()), before)

    def test_failures_and_missing_patches_keep_current(self):
        self.assertEqual(self.run_update("--tag", "v1.2.3").returncode, 0)
        previous = os.readlink(self.current)
        result = self.run_update("--tag", "v1.3.0", BUILD_RESULT="fail")
        self.assertNotEqual(result.returncode, 0)
        self.patch.unlink()
        result = self.run_update("--tag", "v1.2.3")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("0100-test.patch", result.stderr)
        self.assertEqual(os.readlink(self.current), previous)

    def test_rejects_release_tags_and_repo(self):
        for args in (("--tag", "v1.2.3-zevi.1"), ("--tag", "v1.2.3-pre"), ("--repo", REPO)):
            with self.subTest(args=args):
                self.assertNotEqual(self.run_update(*args).returncode, 0)
        self.assertEqual(self.builds(), [])


if __name__ == "__main__":
    unittest.main()
