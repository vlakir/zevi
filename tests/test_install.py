import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
FAKE_SYSTEMCTL = """#!/bin/sh
printf '%s\\n' "$*" >> "$SYSTEMCTL_LOG"
"""
DESKTOP = """[Desktop Entry]
Version=1.0
Type=Application
Name=Zevi
TryExec=zevi
Exec=zevi %U
Icon=zevi
Actions=NewWorkspace;

[Desktop Action NewWorkspace]
Exec=zevi --new %U
Name=Open a new workspace
"""


@unittest.skipIf(os.geteuid() == 0, "install refuses to run as root")
class InstallTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="install-test-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        checkout = self.root / "checkout"
        shutil.copytree(SCRIPTS, checkout / "scripts")
        self.install = checkout / "scripts" / "install"
        tools = self.root / "tools"
        tools.mkdir()
        (tools / "systemctl").write_text(FAKE_SYSTEMCTL)
        (tools / "systemctl").chmod(0o700)
        self.home = self.root / "home"
        self.data = self.home / ".local" / "share" / "zevi-releases"
        self.apps = self.home / ".local" / "share" / "applications"
        self.systemctl_log = self.root / "systemctl.log"
        self.env = {
            "HOME": str(self.home),
            "PATH": f"{tools}:/usr/bin:/bin",
            "SYSTEMCTL_LOG": str(self.systemctl_log),
        }
        self.make_release("zevi")

    def make_release(self, cli):
        app = self.data / "releases" / "v1.2.3-zevi.1-abc" / "app"
        for sub in ("bin", "libexec", "share/applications", "share/icons/hicolor/512x512/apps"):
            (app / sub).mkdir(parents=True, exist_ok=True)
        (app / "bin" / cli).write_text("#!/bin/sh\n")
        (app / "bin" / cli).chmod(0o755)
        (app / "share/applications/dev.zevi.Zevi.desktop").write_text(DESKTOP.replace("zevi", cli))
        (app / "share/icons/hicolor/512x512/apps" / f"{cli}.png").write_bytes(b"png")
        current = self.data / "current"
        if not current.is_symlink():
            current.symlink_to("releases/v1.2.3-zevi.1-abc/app")
        editor_config = self.home / ".config" / "zevi"
        editor_config.mkdir(parents=True, exist_ok=True)
        (editor_config / "settings.json").write_text("{}")
        (self.home / ".local" / "share" / "zevi").mkdir(exist_ok=True)

    def run_install(self, *args):
        return subprocess.run(
            ["bash", self.install, *args], env=self.env, capture_output=True, text=True,
            check=False, timeout=30,
        )

    def test_install_and_uninstall_keep_user_data(self):
        result = self.run_install("--repo", "example/zevi", "--no-update", "--enable-timer")
        self.assertEqual(result.returncode, 0, result.stderr)
        conf = self.home / ".config" / "zevi-releases" / "update.conf"
        self.assertIn("repo = example/zevi", conf.read_text())
        desktop = (self.apps / "dev.zevi.Zevi.desktop").read_text()
        launcher = self.data / "bin" / "launch"
        self.assertIn(f"Exec={launcher} %U", desktop)
        self.assertIn(f"Exec={launcher} --new %U", desktop)
        self.assertIn(f"TryExec={launcher}", desktop)
        self.assertIn(f"Icon={self.data}/current/share/icons/hicolor/512x512/apps/zevi.png", desktop)
        self.assertIn("X-Zevi-Managed=true", desktop)
        link = self.home / ".local" / "bin" / "zevi"
        self.assertEqual(os.readlink(link), str(launcher))
        self.assertTrue((self.home / ".config/systemd/user/zevi-update.timer").is_file())
        service = (self.home / ".config/systemd/user/zevi-update.service").read_text()
        self.assertIn(f'ExecStart="{self.data}/bin/update-release"', service)
        self.assertNotIn("network-online", service)
        self.assertIn("--user enable --now zevi-update.timer", self.systemctl_log.read_text())

        result = self.run_install("--uninstall")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse((self.apps / "dev.zevi.Zevi.desktop").exists())
        self.assertFalse(link.is_symlink())
        self.assertFalse(conf.exists())
        self.assertFalse((self.home / ".config/systemd/user/zevi-update.timer").exists())
        self.assertFalse(self.data.exists())
        self.assertEqual((self.home / ".config" / "zevi" / "settings.json").read_text(), "{}")
        self.assertTrue((self.home / ".local" / "share" / "zevi").is_dir())

    def test_never_overwrites_foreign_desktop_entry_or_command(self):
        self.apps.mkdir(parents=True)
        foreign = self.apps / "dev.zevi.Zevi.desktop"
        foreign.write_text("[Desktop Entry]\nName=Other\n")
        other = self.home / ".local" / "bin" / "zevi"
        other.parent.mkdir(parents=True)
        other.write_text("#!/bin/sh\n")
        result = self.run_install("--repo", "example/zevi", "--no-update")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(foreign.read_text(), "[Desktop Entry]\nName=Other\n")
        self.assertTrue((self.apps / "zevi-dev.zevi.Zevi.desktop").is_file())
        self.assertEqual(other.read_text(), "#!/bin/sh\n")
        self.assertNotIn("enable", self.systemctl_log.read_text())
        self.run_install("--uninstall")
        self.assertTrue(foreign.exists())
        self.assertTrue(other.exists())

    def test_does_not_shadow_stock_zed_command(self):
        shutil.rmtree(self.data / "releases")
        (self.data / "current").unlink()
        self.make_release("zed")
        result = self.run_install("--repo", "example/zevi", "--no-update")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse((self.home / ".local" / "bin" / "zed").exists())

    def test_default_repository(self):
        result = self.run_install("--no-update")
        self.assertEqual(result.returncode, 0, result.stderr)
        conf = self.home / ".config" / "zevi-releases" / "update.conf"
        self.assertIn("repo = vlakir/zevi", conf.read_text())

    def test_rejects_invalid_repository(self):
        for repo in ("nope", "a/b/c", "x/..", "-a/b"):
            with self.subTest(repo=repo):
                result = self.run_install(f"--repo={repo}", "--no-update")
                self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.home / ".config" / "zevi-releases" / "update.conf").exists())


if __name__ == "__main__":
    unittest.main()
