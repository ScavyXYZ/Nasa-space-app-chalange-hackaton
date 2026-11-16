import json
import subprocess
import unittest
from unittest.mock import patch

from tests.browser_bundle import ROOT, bundle_fixture


class BrowserBundleTests(unittest.TestCase):
    def test_uses_javascript_api_not_platform_specific_cli_binary(self):
        with patch("tests.browser_bundle.subprocess.run") as run:
            bundle_fixture("tests/atlas_fixture.ts", "artifacts/zoom/test.js")
        args, kwargs = run.call_args
        command = args[0]
        self.assertEqual(command[:2], ["node", "-e"])
        self.assertIn(".buildSync(", command[2])
        self.assertNotIn("bin/esbuild", command[2])
        options = json.loads(command[3])
        self.assertEqual(options["entryPoints"], ["tests/atlas_fixture.ts"])
        self.assertEqual(options["outfile"], "artifacts/zoom/test.js")
        self.assertEqual(options["define"]["import.meta.env"], '{"VITE_API_BASE_URL":""}')
        self.assertEqual(kwargs["cwd"], ROOT)
        self.assertTrue(kwargs["check"])

    def test_build_failure_exposes_compiler_diagnostics(self):
        error = subprocess.CalledProcessError(1, ["node"], stderr="Could not resolve fixture import")
        with patch("tests.browser_bundle.subprocess.run", side_effect=error):
            with self.assertRaisesRegex(RuntimeError, "Could not resolve fixture import"):
                bundle_fixture("missing.ts", "unused.js")


if __name__ == "__main__":
    unittest.main()
