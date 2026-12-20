import unittest
from unittest.mock import patch

import astra


class LauncherTest(unittest.TestCase):
    def test_session_model(self):
        for flags, model in [
            ([], []),
            (["--terra"], ["-m", "gpt-6.1-terra"]),
            (["--terra", "--full"], ["-m", "gpt-6.1-terra"]),
        ]:
            with (
                self.subTest(flags=flags),
                patch.object(astra, "CLI", "codex"),
                patch("sys.argv", ["astra.py", *flags]),
                patch.object(astra, "options", return_value=["-c", "test"]) as opts,
                patch("subprocess.call", return_value=0) as launch,
                self.assertRaises(SystemExit),
            ):
                astra.main()
            launch.assert_called_once_with(["codex", *model, "-c", "test"])
            opts.assert_called_once_with("--full" in flags)
