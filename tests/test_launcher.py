"""Exercise the portable launcher without importing audio or desktop packages."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class LauncherTests(unittest.TestCase):
    def run_launcher(self, local_config=None, arguments=()):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            bin_dir = directory / "bin"
            bin_dir.mkdir()
            # A stand-in executable reports arguments instead of starting audio.
            python = bin_dir / "python3"
            python.write_text(
                "#!/bin/bash\n"
                "printf '%s\\0' \"$@\"\n"
                "printf '%s\\0' \"${SOTTO_LAUNCHER_TEST:-}\"\n"
            )
            python.chmod(0o755)
            config_home = directory / "config with spaces"
            if local_config:
                config = config_home / "sotto-scribe/env.sh"
                config.parent.mkdir(parents=True)
                config.write_text(local_config)
            environment = {
                "HOME": str(directory),
                "XDG_CONFIG_HOME": str(config_home),
                "PATH": str(bin_dir) + os.pathsep + os.defpath,
            }
            result = subprocess.run(
                ["bash", str(ROOT / "dictate-handsfree.sh"), *arguments],
                env=environment, check=True, capture_output=True, timeout=5,
            )
            return result.stdout.decode().removesuffix("\0").split("\0")

    def test_default_microphone_and_paused_argument_are_portable(self):
        self.assertEqual(
            self.run_launcher(arguments=["--paused"]),
            ["hands_free.py", "--paused", ""],
        )

    def test_local_config_and_quoted_device_are_forwarded(self):
        result = self.run_launcher(
            'export SOTTO_AUDIO_DEVICE="Example USB Microphone"\n'
            'export SOTTO_LAUNCHER_TEST="local settings loaded"\n',
            ["--paused"],
        )
        self.assertEqual(result, [
            "hands_free.py", "--device", "Example USB Microphone", "--paused",
            "local settings loaded",
        ])


if __name__ == "__main__":
    unittest.main()
