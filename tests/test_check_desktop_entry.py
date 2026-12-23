import subprocess
import tempfile
import unittest
from pathlib import Path


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
# The entry upstream's script/bundle-linux generates from zed.desktop.in,
# with the rebranding patch applied.
ENTRY = """[Desktop Entry]
Version=1.0
Type=Application
Name=Zevi
GenericName=Text Editor
TryExec=zevi
Exec=zevi %U
Icon=zevi
StartupWMClass=dev.zevi.Zevi
Categories=Utility;TextEditor;Development;IDE;
Keywords=zevi;
MimeType={mime}
Actions=NewWorkspace;

[Desktop Action NewWorkspace]
Exec=zevi --new %U
Name=Open a new workspace
"""


class CheckDesktopEntryTest(unittest.TestCase):
    def check(self, text):
        with tempfile.TemporaryDirectory(prefix="desktop-test-") as tmp:
            desktop = Path(tmp) / "dev.zevi.Zevi.desktop"
            desktop.write_text(text)
            return subprocess.run(
                ["bash", SCRIPTS / "check-desktop-entry", desktop],
                capture_output=True, text=True, check=False, timeout=30,
            )

    def test_accepts_the_entry_without_url_schemes(self):
        result = self.check(ENTRY.format(mime="text/plain;application/x-zerosize;"))
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_rejects_the_zed_scheme_of_upstream(self):
        result = self.check(
            ENTRY.format(mime="text/plain;application/x-zerosize;x-scheme-handler/zed;")
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("x-scheme-handler/zed", result.stderr)
        self.assertIn("must open in Zed", result.stderr)

    def test_rejects_any_url_scheme_in_any_position(self):
        result = self.check(
            ENTRY.format(mime="x-scheme-handler/zed; text/plain;X-Scheme-Handler/zevi")
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("x-scheme-handler/zed X-Scheme-Handler/zevi", result.stderr)

    def test_missing_file_is_an_error(self):
        result = subprocess.run(
            ["bash", SCRIPTS / "check-desktop-entry", "/nonexistent/zevi.desktop"],
            capture_output=True, text=True, check=False, timeout=30,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("no desktop entry", result.stderr)


if __name__ == "__main__":
    unittest.main()
