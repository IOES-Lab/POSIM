"""Exercise the native installer's APT setup without host or network access."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "extras/ros-lyrical-gz-jetty-install.sh"
SNAPSHOT = ROOT / ".docker/ros-snapshot.sources"


class NativeInstall(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.sources = self.root / "etc/apt/sources.list.d"
        self.sources.mkdir(parents=True)
        self.ros = self.root / "opt/ros/lyrical/share"
        (self.root / "etc/os-release").write_text("ID=ubuntu\nVERSION_CODENAME=resolute\n")

    def run_installer(self, piped=False, download=SNAPSHOT):
        script = SCRIPT.read_text().replace("/etc/", str(self.root / "etc") + "/")
        script = script.replace("/opt/ros", str(self.root / "opt/ros"))
        mocks = r"""
sudo() {
    echo "$*" >> commands
    case "$1" in
        install)
            [[ "${!#}" == "$PWD"/etc/apt/sources.list.d/*.sources ]] || exit 45
            command "$@" ;;
        apt|apt-get)
            if [[ " $* " == *" full-upgrade "* ]]; then exit 44; fi
            if [[ " $* " == *" ros-lyrical-desktop-full "* ]]; then exit 42; fi ;;
        *) echo "Unexpected sudo $*" >&2; exit 43 ;;
    esac
}
curl() {
    while [[ $# -gt 0 ]]; do
        if [[ "$1" == -o ]]; then cp "$DOWNLOAD" "$2"; return; fi
        shift
    done
    return 1
}
"""
        extras = self.root / "extras" if piped else ROOT / "extras"
        return subprocess.run(
            ["bash"],
            input=mocks + script,
            cwd=self.root,
            env={
                "PATH": os.environ["PATH"],
                "POSIM_EXTRAS_DIR": str(extras),
                "DOWNLOAD": str(download),
                "TMPDIR": str(self.root),
            },
            capture_output=True,
            text=True,
            timeout=10,
        )

    def test_checkout_and_pipe_keep_snapshot_for_rosdep(self):
        for piped in (False, True):
            with self.subTest(piped=piped):
                result = self.run_installer(piped, download=SNAPSHOT if piped else SCRIPT)
                self.assertEqual(result.returncode, 42, result.stderr)
                (source,) = self.sources.iterdir()
                self.assertEqual(source.read_bytes(), SNAPSHOT.read_bytes())
                source.unlink()

    def test_docker_reuses_configured_snapshot(self):
        source = self.sources / "ros2.sources"
        source.write_bytes(SNAPSHOT.read_bytes())
        result = self.run_installer(piped=True, download=SCRIPT)
        self.assertEqual(result.returncode, 42, result.stderr)
        self.assertEqual(list(self.sources.iterdir()), [source])
        self.assertEqual(source.read_bytes(), SNAPSHOT.read_bytes())

    def test_corrupt_download_is_rejected(self):
        result = self.run_installer(piped=True, download=SCRIPT)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(list(self.sources.iterdir()), [])

    def test_unrelated_source_is_not_overwritten(self):
        source = self.sources / "posim-lyrical.sources"
        original = "Types: deb\nURIs: https://mirror.example.org/ubuntu\n"
        source.write_text(original)
        result = self.run_installer()
        self.assertEqual(result.returncode, 1)
        self.assertEqual(source.read_text(), original)

    def test_rolling_source_is_preserved(self):
        source = self.sources / "ros2.sources"
        original = "Types: deb\nURIs: http://packages.ros.org/ros2/ubuntu\n"
        source.write_text(original)
        result = self.run_installer()
        self.assertEqual(result.returncode, 1)
        self.assertFalse((self.root / "commands").exists())
        self.assertEqual(source.read_text(), original)

    def test_incompatible_install_stops_before_apt(self):
        for package, version in (("mavros", "2.17.0"), ("rviz_common", "15.3.1")):
            with self.subTest(package=package):
                manifest = self.ros / package / "package.xml"
                manifest.parent.mkdir(parents=True)
                manifest.write_text(f"<package><version>{version}</version></package>")
                result = self.run_installer()
                self.assertEqual(result.returncode, 1)
                self.assertIn(version, result.stderr)
                self.assertFalse((self.root / "commands").exists())
                manifest.unlink()
