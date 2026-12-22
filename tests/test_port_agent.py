import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

# Behaves according to the model name; records the environment it got.
FAKE_OPENCODE = r"""#!/usr/bin/env python3
import json, os, sys
from pathlib import Path

args = sys.argv[1:]
model = args[args.index("--model") + 1]
record = Path(os.environ["FAKE_RECORD"])
keys = sorted(k for k in os.environ if k.endswith(("_API_KEY", "_TOKEN")))
key_value = os.environ[keys[0]] if keys else ""
parent = Path(f"/proc/{os.getppid()}/cmdline").read_bytes().decode(errors="replace")
with record.open("a") as stream:
    stream.write(json.dumps({
        "model": model, "keys": keys, "cwd": os.getcwd(), "home": os.environ["HOME"],
        "has_git": Path(".git").exists(), "key_in_parent_argv": bool(key_value) and key_value in parent,
        "key_in_argv": bool(key_value) and any(key_value in a for a in sys.argv),
        "cargo_home_entries": sorted(os.listdir(os.environ["CARGO_HOME"])),
        "target_entries": sorted(os.listdir(os.environ["CARGO_TARGET_DIR"])),
        "rustup_toolchain": os.environ.get("RUSTUP_TOOLCHAIN", ""),
    }) + "\n")
# Leave something behind for the next attempt to find.
Path(os.environ["CARGO_HOME"], "planted").write_text(model)
Path(os.environ["CARGO_TARGET_DIR"], "planted").write_text(model)
behavior = model.split("/", 1)[1]
def good():
    text = Path("src/lib.txt").read_text()
    Path("src/lib.txt").write_text(text.replace("fn renamed()", "fn renamed()\n// zevi feature"))
    Path("src/new.txt").write_text("added by zevi\n")
if behavior == "daemon":
    # A child that keeps stdout open after the agent itself exits.
    import subprocess as sp
    sp.Popen([sys.executable, "-c", "import time; time.sleep(600)"])
    sys.exit(0)
if behavior == "leaklog":
    print("debug: my key is " + key_value)
    good()
    sys.exit(0)
if behavior == "leakpatch":
    good()
    Path("src/new.txt").write_text("added by zevi\nconst KEY: &str = \"" + key_value + "\";\n")
    sys.exit(0)
if behavior == "gitplant":
    good()
    Path(".git").mkdir()
    Path(".git/config").write_text(
        "[core]\n\tfsmonitor = touch " + os.environ["FAKE_MARKER"] + "\n")
    sys.exit(0)
if behavior == "ratelimit":
    print('{"type":"error","error":"429 Too Many Requests: rate limit exceeded"}')
    sys.exit(1)
if behavior == "nochange":
    sys.exit(0)
if behavior == "partial":
    # Ports the change to lib.txt but leaves out the new file.
    text = Path("src/lib.txt").read_text()
    Path("src/lib.txt").write_text(text.replace("fn renamed()", "fn renamed()\n// zevi feature"))
    sys.exit(0)
if behavior == "giveup":
    # Reverts its port and leaves an unrelated edit, as the v1.33.0 rebranding port did.
    Path("README.md").write_text("> Remove this line to confirm you've reviewed this PR.\n")
    sys.exit(0)
if behavior == "github":
    Path(".github").mkdir(exist_ok=True)
    Path(".github/evil.yml").write_text("x\n")
    sys.exit(0)
if behavior == "good":
    text = Path("src/lib.txt").read_text()
    Path("src/lib.txt").write_text(text.replace("fn renamed()", "fn renamed()\n// zevi feature"))
    Path("src/new.txt").write_text("added by zevi\n")
    sys.exit(0)
sys.exit(3)
"""

ORIGINAL_PATCH = """\
diff --git a/src/lib.txt b/src/lib.txt
--- a/src/lib.txt
+++ b/src/lib.txt
@@ -1,2 +1,3 @@
 header
 fn original()
+// zevi feature
diff --git a/src/new.txt b/src/new.txt
new file mode 100644
--- /dev/null
+++ b/src/new.txt
@@ -0,0 +1 @@
+added by zevi
"""


@unittest.skipIf(shutil.which("git") is None, "git is required")
class PortAgentTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="port-agent-test-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        # Upstream with the old (v1.0.0) and the changed (v1.1.0) code.
        upstream = self.root / "upstream"
        (upstream / "src").mkdir(parents=True)
        git = ["git", "-C", str(upstream), "-c", "user.name=t", "-c", "user.email=t@t"]
        subprocess.run(["git", "init", "-q", str(upstream)], check=True)
        (upstream / "src" / "lib.txt").write_text("header\nfn original()\n")
        (upstream / "src" / "gone.txt").write_text("removed upstream in v1.1.0\n")
        (upstream / "rust-toolchain.toml").write_text(
            '[toolchain]\nchannel = "1.90.0"\ncomponents = ["clippy", "rustfmt", "rust-src"]\n'
            'targets = ["wasm32-wasip2"]\n')
        (upstream / "crates" / "zed" / "resources").mkdir(parents=True)
        (upstream / "crates" / "zed" / "resources" / "app-icon.png").write_bytes(b"upstream icon")
        subprocess.run([*git, "add", "-A"], check=True)
        subprocess.run([*git, "commit", "-qm", "old"], check=True)
        subprocess.run([*git, "tag", "v1.0.0"], check=True)
        (upstream / "src" / "lib.txt").write_text("header\nfn renamed()\n")
        (upstream / "src" / "gone.txt").unlink()
        subprocess.run([*git, "commit", "-qam", "new"], check=True)
        subprocess.run([*git, "tag", "v1.1.0"], check=True)
        # A Zevi checkout with the series.
        self.checkout = self.root / "zevi"
        (self.checkout / "scripts").mkdir(parents=True)
        (self.checkout / "docs").mkdir()
        for name in ("apply-patches", "port-agent"):
            shutil.copy2(ROOT / "scripts" / name, self.checkout / "scripts" / name)
        shutil.copy2(ROOT / "docs" / "PORTING.md", self.checkout / "docs" / "PORTING.md")
        self.patches = self.checkout / "patches"
        self.patches.mkdir()
        (self.patches / "series").write_text("0100-feature.patch\n")
        (self.patches / "0100-feature.patch").write_text(ORIGINAL_PATCH)
        tools = self.root / "tools"
        tools.mkdir()
        self.opencode = tools / "opencode"
        self.opencode.write_text(FAKE_OPENCODE.replace("/usr/bin/env python3", sys.executable))
        self.opencode.chmod(0o755)
        self.work = self.root / "work"
        self.record = self.root / "calls.jsonl"
        self.marker = self.root / "pwned"
        self.env = {
            "PATH": os.environ["PATH"],
            "PORT_AGENT_PATH": f"{tools}:{os.environ['PATH']}",
            "FAKE_RECORD": str(self.record),
            "FAKE_MARKER": str(self.marker),
            "HOME": str(self.root),
            "ZEVI_UPSTREAM_URL": f"file://{upstream}",
            "OPENAI_API_KEY": "sk-openai-test",
            "ANTHROPIC_API_KEY": "sk-anthropic-test",
        }

    def port(self, models, *extra, env=None, cargo=False):
        return subprocess.run(
            [sys.executable, self.checkout / "scripts" / "port-agent", "--tag", "v1.1.0",
             "--models", models, "--workdir", self.work, *([] if cargo else ["--skip-cargo"]),
             "--opencode", self.opencode, "--report", self.root / "report.md",
             "--pass-env", "FAKE_RECORD", "--pass-env", "FAKE_MARKER", *extra],
            env={**self.env, **(env or {})}, capture_output=True, text=True, timeout=120, check=False,
        )

    def agent_calls(self):
        path = self.record
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []

    def test_falls_back_through_models_and_ports(self):
        result = self.port("plusvibe/x openai/ratelimit anthropic/github openai/nochange anthropic/good",
                           env={"PLUSVIBE_BASE_URL": "https://example.invalid/v1"})
        self.assertEqual(result.returncode, 0, result.stderr)
        attempts = json.loads((self.work / "attempts.json").read_text())
        self.assertEqual(
            [(a["model"], a["outcome"]) for a in attempts],
            [("plusvibe/x", "skipped"), ("openai/ratelimit", "provider-error"),
             ("anthropic/github", "validation-failed"), ("openai/nochange", "validation-failed"),
             ("anthropic/good", "ported")],
        )
        # Each agent only received its own provider's key.
        calls = self.agent_calls()
        self.assertEqual([c["keys"] for c in calls],
                         [["OPENAI_API_KEY"], ["ANTHROPIC_API_KEY"], ["OPENAI_API_KEY"], ["ANTHROPIC_API_KEY"]])
        ported = (self.patches / "0100-feature.patch").read_text()
        self.assertIn("fn renamed()", ported)
        self.assertIn("+// zevi feature", ported)
        self.assertIn("src/new.txt", ported)
        self.assertIn("`0100-feature.patch` by `anthropic/good`", (self.root / "report.md").read_text())
        # The ported series now applies.
        check = subprocess.run(
            [self.checkout / "scripts" / "apply-patches", "v1.1.0", self.root / "check"],
            env=self.env, capture_output=True, text=True, check=False,
        )
        self.assertEqual(check.returncode, 0, check.stderr)

    def test_all_models_fail(self):
        result = self.port("openai/ratelimit anthropic/nochange")
        self.assertEqual(result.returncode, 4, result.stderr)
        self.assertEqual((self.patches / "0100-feature.patch").read_text(), ORIGINAL_PATCH)
        self.assertIn("FAILED", (self.root / "report.md").read_text())

    def test_a_port_that_drops_files_of_the_original_is_rejected(self):
        result = self.port("openai/giveup anthropic/partial")
        self.assertEqual(result.returncode, 4, result.stderr)
        attempts = json.loads((self.work / "attempts.json").read_text())
        self.assertEqual([(a["model"], a["outcome"]) for a in attempts],
                         [("openai/giveup", "validation-failed"), ("anthropic/partial", "validation-failed")])
        self.assertIn("drops files of the original patch: src/lib.txt, src/new.txt", attempts[0]["detail"])
        self.assertIn("drops files of the original patch: src/new.txt", attempts[1]["detail"])
        self.assertEqual((self.patches / "0100-feature.patch").read_text(), ORIGINAL_PATCH)

    def test_a_file_deleted_upstream_may_be_left_out(self):
        original = ORIGINAL_PATCH + (
            "diff --git a/src/gone.txt b/src/gone.txt\n"
            "--- a/src/gone.txt\n"
            "+++ b/src/gone.txt\n"
            "@@ -1 +1,2 @@\n"
            " removed upstream in v1.1.0\n"
            "+// zevi feature\n"
        )
        (self.patches / "0100-feature.patch").write_text(original)
        result = self.port("openai/good")
        self.assertEqual(result.returncode, 0, result.stderr)
        ported = (self.patches / "0100-feature.patch").read_text()
        self.assertIn("src/new.txt", ported)
        self.assertNotIn("src/gone.txt", ported)

    def test_start_after_and_failure_log_reach_the_agent(self):
        log = self.root / "build.log"
        log.write_text("error[E0425]: cannot find function `original`\n")
        result = self.port("anthropic/good openai/good", "--start-after", "anthropic/good",
                           "--failure-log", str(log))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([c["model"] for c in self.agent_calls()], ["openai/good"])
        self.assertIn("E0425", (self.work / "context-01" / "failure-1.log").read_text())

    def test_apply_patches_handles_binary_format_patch(self):
        upstream = self.root / "upstream"
        git = ["git", "-C", str(upstream), "-c", "user.name=t", "-c", "user.email=t@t"]
        icon = bytes(range(256)) * 4
        subprocess.run([*git, "checkout", "-q", "v1.1.0"], check=True)
        (upstream / "icon.png").write_bytes(icon)
        subprocess.run([*git, "add", "icon.png"], check=True)
        subprocess.run([*git, "commit", "-qm", "Add icon"], check=True)
        patch = subprocess.run([*git, "format-patch", "-1", "--binary", "--stdout"],
                               check=True, capture_output=True).stdout
        self.assertIn(b"GIT binary patch", patch)
        (self.patches / "0001-branding.patch").write_bytes(patch)
        (self.patches / "0100-feature.patch").write_text(ORIGINAL_PATCH.replace("fn original()", "fn renamed()"))
        (self.patches / "series").write_text("# order\n0001-branding.patch\n0100-feature.patch\n")
        result = subprocess.run(
            [self.checkout / "scripts" / "apply-patches", "v1.1.0", self.root / "src"],
            env=self.env, capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.root / "src" / "icon.png").read_bytes(), icon)

    def test_branding_icons_after_the_full_series_only(self):
        (self.patches / "0100-feature.patch").write_text(ORIGINAL_PATCH.replace("fn original()", "fn renamed()"))
        branding = self.checkout / "branding" / "resources"
        branding.mkdir(parents=True)
        (branding / "app-icon.png").write_bytes(b"\x89PNG zevi")
        (branding / "README").write_text("not an icon\n")
        apply = self.checkout / "scripts" / "apply-patches"
        result = subprocess.run([apply, "v1.1.0", self.root / "full"], env=self.env,
                                capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        resources = self.root / "full" / "crates" / "zed" / "resources"
        self.assertEqual((resources / "app-icon.png").read_bytes(), b"\x89PNG zevi")
        self.assertFalse((resources / "README").exists())
        status = subprocess.run(["git", "-C", self.root / "full", "status", "--porcelain"],
                                capture_output=True, text=True, check=True).stdout
        self.assertEqual(status, "")
        result = subprocess.run([apply, "--until", "0100-feature.patch", "v1.1.0", self.root / "part"],
                                env=self.env, capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.root / "part" / "crates/zed/resources/app-icon.png").read_bytes(),
                         b"upstream icon")

    def test_agent_may_not_touch_branding_icons(self):
        fake = self.opencode.read_text().replace(
            'if behavior == "good":',
            'if behavior == "icon":\n    Path("crates/zed/resources/app-icon.png").write_bytes(b"x")\n'
            '    Path("src/lib.txt").write_text("header\\nfn renamed()\\n// zevi feature\\n")\n'
            '    Path("src/new.txt").write_text("added by zevi\\n")\n    sys.exit(0)\n'
            'if behavior == "good":')
        self.opencode.write_text(fake)
        result = self.port("openai/icon")
        self.assertEqual(result.returncode, 4, result.stderr)
        self.assertIn("forbidden paths: crates/zed/resources/app-icon.png", result.stderr)

    def test_keeps_format_patch_envelope(self):
        envelope = (
            "From 0000000000000000000000000000000000000000 Mon Sep 17 00:00:00 2001\n"
            "From: Zevi Author <author@example.invalid>\n"
            "Date: Mon, 14 Dec 2026 10:00:00 +0000\n"
            "Subject: [PATCH] Add the zevi feature\n\n"
            "Longer description.\n---\n"
        )
        (self.patches / "0100-feature.patch").write_text(envelope + ORIGINAL_PATCH + "-- \n2.43.0\n\n")
        result = self.port("openai/good")
        self.assertEqual(result.returncode, 0, result.stderr)
        ported = (self.patches / "0100-feature.patch").read_text()
        self.assertTrue(ported.startswith("From "))
        self.assertIn("From: Zevi Author <author@example.invalid>", ported)
        self.assertIn("Subject: [PATCH] Add the zevi feature", ported)
        self.assertIn("Longer description.", ported)
        self.assertIn("fn renamed()", ported)

    def test_agent_tree_has_no_git_and_fresh_home(self):
        result = self.port("openai/nochange anthropic/good")
        self.assertEqual(result.returncode, 0, result.stderr)
        calls = self.agent_calls()
        self.assertEqual([c["has_git"] for c in calls], [False, False])
        homes = [c["home"] for c in calls]
        self.assertNotEqual(homes[0], homes[1])
        for home in homes:
            self.assertFalse(Path(home).exists(), "agent HOME must be removed after the attempt")

    def test_planted_git_metadata_is_rejected_and_never_run(self):
        result = self.port("openai/gitplant")
        self.assertEqual(result.returncode, 4, result.stderr)
        self.assertIn("created git metadata", result.stderr)
        self.assertFalse(self.marker.exists())

    def test_keys_file_and_key_never_in_argv(self):
        keys = self.root / "keys"
        keys.write_text("OPENAI_API_KEY=sk-from-the-keys-file\n")
        keys.chmod(0o600)
        env = {k: v for k, v in self.env.items() if not k.endswith("_API_KEY")}
        result = subprocess.run(
            [sys.executable, self.checkout / "scripts" / "port-agent", "--tag", "v1.1.0",
             "--models", "openai/good", "--workdir", self.work, "--skip-cargo", "--keys-file", keys,
             "--opencode", self.opencode, "--pass-env", "FAKE_RECORD", "--pass-env", "FAKE_MARKER"],
            env=env, capture_output=True, text=True, timeout=120, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        call, = self.agent_calls()
        self.assertEqual(call["keys"], ["OPENAI_API_KEY"])
        self.assertFalse(call["key_in_argv"])
        self.assertFalse(call["key_in_parent_argv"])
        keys.chmod(0o644)
        result = subprocess.run(
            [sys.executable, self.checkout / "scripts" / "port-agent", "--tag", "v1.1.0",
             "--models", "openai/good", "--workdir", self.root / "w2", "--keys-file", keys],
            env=env, capture_output=True, text=True, timeout=120, check=False)
        self.assertEqual(result.returncode, 1)
        self.assertIn("readable only by its owner", result.stderr)

    def test_cargo_validation_runs_without_any_key(self):
        cargo = self.root / "tools" / "cargo"
        cargo.write_text(
            f"#!{sys.executable}\nimport json, os, sys\n"
            f"open({str(self.root / 'cargo.jsonl')!r}, 'a').write(json.dumps("
            "{'args': sys.argv[1:], 'env': sorted(os.environ)}) + '\\n')\n")
        cargo.chmod(0o755)
        result = self.port("openai/good", cargo=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        calls = [json.loads(line) for line in (self.root / "cargo.jsonl").read_text().splitlines()]
        self.assertEqual(calls[0]["args"][:2], ["metadata", "--locked"])
        for call in calls:
            self.assertFalse([k for k in call["env"] if k.endswith(("_API_KEY", "_TOKEN"))], call["env"])
            self.assertIn("CARGO_TARGET_DIR", call["env"])

    def test_agent_and_validation_use_the_pinned_toolchain(self):
        cargo = self.root / "tools" / "cargo"
        cargo.write_text(
            f"#!{sys.executable}\nimport json, os\n"
            f"open({str(self.root / 'toolchain.jsonl')!r}, 'a').write(json.dumps("
            "{'channel': os.environ.get('RUSTUP_TOOLCHAIN', '')}) + '\\n')\n")
        cargo.chmod(0o755)
        result = self.port("anthropic/good", cargo=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        # Upstream's rust-toolchain.toml asks for IDE components and wasm
        # targets; the agent and the validation cargo select the pinned channel
        # directly instead (as build-release and ci-tests do), so rustup never
        # tries to install them into the read-only RUSTUP_HOME.
        self.assertEqual([c["rustup_toolchain"] for c in self.agent_calls()], ["1.90.0"])
        calls = [json.loads(line)["channel"]
                 for line in (self.root / "toolchain.jsonl").read_text().splitlines()]
        self.assertTrue(calls)
        self.assertEqual(calls, ["1.90.0"] * len(calls))

    def test_cargo_dirs_are_fresh_for_every_attempt_and_validation(self):
        cargo = self.root / "tools" / "cargo"
        cargo.write_text(
            f"#!{sys.executable}\nimport json, os\n"
            f"open({str(self.root / 'cargo-dirs.jsonl')!r}, 'a').write(json.dumps("
            "[sorted(os.listdir(os.environ['CARGO_HOME'])), sorted(os.listdir(os.environ['CARGO_TARGET_DIR']))])"
            " + '\\n')\n"
            "open(os.path.join(os.environ['CARGO_TARGET_DIR'], 'from-cargo'), 'w').write('x')\n")
        cargo.chmod(0o755)
        result = self.port("openai/nochange anthropic/good openai/good", cargo=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        calls = self.agent_calls()
        self.assertEqual(len(calls), 2)
        for call in calls:
            self.assertEqual(call["cargo_home_entries"], [])
            self.assertEqual(call["target_entries"], [])
        for line in (self.root / "cargo-dirs.jsonl").read_text().splitlines():
            home, target = json.loads(line)
            self.assertNotIn("planted", home)
            self.assertNotIn("planted", target)
        # metadata then check share one validation (target reused within it),
        # but never content from an agent run.
        first = json.loads((self.root / "cargo-dirs.jsonl").read_text().splitlines()[0])
        self.assertEqual(first, [[], []])

    def test_logs_are_redacted_and_credential_patches_rejected(self):
        result = self.port("openai/leakpatch anthropic/leaklog")
        self.assertEqual(result.returncode, 0, result.stderr)
        attempts = json.loads((self.work / "attempts.json").read_text())
        self.assertEqual([a["outcome"] for a in attempts], ["validation-failed", "ported"])
        self.assertIn("credential", attempts[0]["detail"])
        for path in (self.work / "logs").iterdir():
            text = path.read_text()
            self.assertNotIn("sk-openai-test", text)
            self.assertNotIn("sk-anthropic-test", text)
        self.assertIn("***REDACTED***", (self.work / "logs" / "attempt-02-anthropic.log").read_text())
        self.assertNotIn("sk-", (self.patches / "0100-feature.patch").read_text())

    def test_watchdog_ends_an_attempt_whose_children_hold_the_output(self):
        result = self.port("openai/daemon anthropic/good", "--attempt-timeout", "2", "--watchdog-grace", "1")
        self.assertEqual(result.returncode, 0, result.stderr)
        attempts = json.loads((self.work / "attempts.json").read_text())
        self.assertEqual([a["outcome"] for a in attempts], ["timeout", "ported"])
        self.assertLess(attempts[0]["seconds"], 60)

    def test_agent_that_cannot_start_moves_on(self):
        missing = self.root / "no-such-opencode"
        result = subprocess.run(
            [sys.executable, self.checkout / "scripts" / "port-agent", "--tag", "v1.1.0",
             "--models", "openai/good anthropic/good", "--workdir", self.work, "--skip-cargo",
             "--opencode", missing],
            env=self.env, capture_output=True, text=True, timeout=120, check=False)
        self.assertEqual(result.returncode, 4, result.stderr)
        attempts = json.loads((self.work / "attempts.json").read_text())
        self.assertEqual([a["outcome"] for a in attempts], ["agent-error", "agent-error"])

    def test_nothing_to_port(self):
        (self.patches / "0100-feature.patch").write_text(ORIGINAL_PATCH.replace("fn original()", "fn renamed()"))
        result = self.port("openai/good")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.agent_calls(), [])


if __name__ == "__main__":
    unittest.main()
