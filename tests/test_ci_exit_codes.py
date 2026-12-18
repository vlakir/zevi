"""Workflow steps must classify expected non-zero exits instead of dying.

A GitHub Actions `run:` block is executed as `bash -e`, so a step that wants
to look at the status of a command must capture it (`cmd || status=$?`). A
plain call aborts the step on the first non-zero status — exactly what broke
`resolve` when `apply-patches` returned 3 ("this patch does not apply, port
it") and what would have broken `port` when `port-agent` returned 4 ("no
model succeeded").

Each test extracts the real `run:` block from the workflow and runs it with a
stub script, so the shell semantics are tested, not a copy of them.
"""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"

FAKE_APPLY = """#!/bin/sh
report=
while [ "$#" -gt 0 ]; do
    case $1 in
        --report) report=$2; shift 2 ;;
        *) shift ;;
    esac
done
case $FAKE_MODE in
    ok) printf 'status=ok\\n' > "$report"; exit 0 ;;
    conflict)
        printf 'status=patch-failed\\nfailed_patch=0001-rebrand.patch\\n' > "$report"
        exit 3 ;;
    *) exit 1 ;;
esac
"""

FAKE_PORT = """#!/bin/sh
case $FAKE_MODE in
    ported) printf 'ok=true\\nmodel=test/model\\n' >> "$GITHUB_OUTPUT"; exit 0 ;;
    no-model) printf 'ok=false\\nmodel=\\n' >> "$GITHUB_OUTPUT"; exit 4 ;;
    *) exit 1 ;;
esac
"""


def step_script(workflow, name):
    """The dedented `run:` block of the workflow step with this name."""
    lines = (WORKFLOWS / workflow).read_text(encoding="utf-8").splitlines()
    try:
        start = lines.index(f"      - name: {name}")
    except ValueError:
        raise AssertionError(f"{workflow}: no step named {name!r}") from None
    for index in range(start + 1, len(lines)):
        if lines[index] == "        run: |":
            break
    else:
        raise AssertionError(f"{workflow}: no run block for the step {name!r}")
    body = []
    for line in lines[index + 1:]:
        if line.strip() and not line.startswith("          "):
            break
        body.append(line[10:])
    return "\n".join(body) + "\n"


class StepTest(unittest.TestCase):
    workflow = ""
    name = ""
    stub = ""
    body = ""

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.work = Path(directory.name)
        (self.work / "tmp").mkdir()
        scripts = self.work / "scripts"
        scripts.mkdir()
        stub = scripts / self.stub
        stub.write_text(self.body, encoding="utf-8")
        stub.chmod(0o755)
        self.output = self.work / "github-output"
        self.output.write_text("", encoding="utf-8")
        self.summary = self.work / "github-summary"
        self.summary.write_text("", encoding="utf-8")
        self.step = self.work / "step.sh"
        self.step.write_text(step_script(self.workflow, self.name), encoding="utf-8")

    def env(self, mode):
        return {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": str(self.work),
            "RUNNER_TEMP": str(self.work / "tmp"),
            "GITHUB_OUTPUT": str(self.output),
            "GITHUB_STEP_SUMMARY": str(self.summary),
            "FAKE_MODE": mode,
        }

    def run_step(self, mode):
        # The runner's shell for a `run:` block: bash with errexit.
        return subprocess.run(
            ["bash", "-e", "-o", "pipefail", str(self.step)],
            cwd=self.work, env=self.env(mode), capture_output=True, text=True)

    def outputs(self):
        result = {}
        for line in self.output.read_text(encoding="utf-8").splitlines():
            key, _, value = line.partition("=")
            result[key] = value
        return result


class ApplyStepTest(StepTest):
    workflow = "update.yml"
    name = "Apply the patch series"
    stub = "apply-patches"
    body = FAKE_APPLY

    def env(self, mode):
        env = super().env(mode)
        env["TAG"] = "v1.33.0"
        return env

    def test_applied_series_needs_no_port(self):
        result = self.run_step("ok")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.outputs(), {"ok": "true"})
        self.assertEqual(self.summary.read_text(encoding="utf-8"), "")

    def test_patch_that_does_not_apply_is_sent_to_port(self):
        result = self.run_step("conflict")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            self.outputs(), {"ok": "false", "failed_patch": "0001-rebrand.patch"})
        self.assertIn(
            "Patch 0001-rebrand.patch does not apply to v1.33.0; porting.",
            self.summary.read_text(encoding="utf-8"))

    def test_unexpected_status_fails_the_step(self):
        result = self.run_step("broken")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(self.outputs(), {})


class PortStepTest(StepTest):
    workflow = "port.yml"
    name = "Port with the configured models"
    stub = "port-agent"
    body = FAKE_PORT

    def env(self, mode):
        env = super().env(mode)
        env.update({
            "ZED_TAG": "v1.33.0",
            "AGENT_USER": "zeviagent",
            "OPENCODE_PREFIX": "/opt/zevi-opencode",
            "OPENCODE_CLAUDE_PATH": "/opt/zevi-opencode/node_modules/.bin/claude",
            "START_AFTER": "",
            "ATTEMPT_TIMEOUT": "60",
            "PORT_AGENT_MODELS": "test/model",
            "PLUSVIBE_BASE_URL": "",
        })
        return env

    def test_ported(self):
        result = self.run_step("ported")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.outputs()["ok"], "true")

    def test_no_model_succeeded_is_reported_not_fatal(self):
        result = self.run_step("no-model")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.outputs()["ok"], "false")

    def test_crash_is_reported_not_fatal(self):
        result = self.run_step("crash")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.outputs()["ok"], "false")
        self.assertIn("port-agent exit status: 1", result.stdout)


if __name__ == "__main__":
    unittest.main()
