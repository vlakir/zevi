import getpass
import os
import subprocess
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "run-isolated"
# Stand-in for sudo: checks the arguments and runs the command as is.
FAKE_SUDO = """#!/bin/sh
[ "$1" = -n ] && [ "$2" = -u ] && [ "$4" = -- ] || exit 97
shift 4
exec "$@"
"""


@unittest.skipIf(os.geteuid() == 0, "uses the sudo code path")
class RunIsolatedTest(unittest.TestCase):
    def test_only_allow_listed_variables_reach_the_command(self):
        with tempfile.TemporaryDirectory() as tmp:
            tools = Path(tmp)
            (tools / "sudo").write_text(FAKE_SUDO)
            (tools / "sudo").chmod(0o755)
            env = {
                "PATH": f"{tools}:/usr/bin:/bin",
                "ACTIONS_RUNTIME_TOKEN": "runtime-secret",
                "ACTIONS_CACHE_URL": "https://cache.invalid",
                "GITHUB_TOKEN": "gh-secret",
                "OPENAI_API_KEY": "sk-secret",
                "CARGO_HOME": "/mnt/zevi/cargo",
                "CARGO_BUILD_JOBS": "4",
                "ZED_TAG": "v1.2.3",
                "GITHUB_ACTIONS": "true",
                "CARGO_REGISTRY_TOKEN": "cargo-secret",
                "ZEVI_SECRET_THING": "zevi-secret",
            }
            result = subprocess.run(
                [SCRIPT, getpass.getuser(), "--", "env"], env=env, capture_output=True, text=True, check=True)
            seen = dict(line.split("=", 1) for line in result.stdout.splitlines() if "=" in line)
            for name in ("ACTIONS_RUNTIME_TOKEN", "ACTIONS_CACHE_URL", "GITHUB_TOKEN", "OPENAI_API_KEY",
                         "CARGO_REGISTRY_TOKEN", "ZEVI_SECRET_THING"):
                self.assertNotIn(name, seen)
            self.assertEqual(seen["CARGO_HOME"], "/mnt/zevi/cargo")
            self.assertEqual(seen["CARGO_BUILD_JOBS"], "4")
            self.assertEqual(seen["ZED_TAG"], "v1.2.3")
            self.assertEqual(seen["USER"], getpass.getuser())
            # The caller's PATH reaches the command unchanged.
            self.assertEqual(seen["PATH"], env["PATH"])

    def test_rejects_bad_usage(self):
        for args in (["root", "env"], ["Bad User", "--", "env"]):
            with self.subTest(args=args):
                result = subprocess.run([SCRIPT, *args], capture_output=True, text=True, check=False)
                self.assertEqual(result.returncode, 2)


if __name__ == "__main__":
    unittest.main()
