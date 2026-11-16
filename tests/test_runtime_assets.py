import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from scripts.prepare_atlas import write_legend

ROOT = Path(__file__).resolve().parents[1]


class RuntimeAssetTests(unittest.TestCase):
    def test_atlas_legend_has_checkout_stable_checksum(self):
        folder = ROOT / "data/processed/atlas"
        data = (folder / "geology_legend.json").read_bytes()
        manifest = json.loads((folder / "metadata.json").read_text(encoding="utf-8"))
        self.assertNotIn(b"\r", data, "Checksummed legend must remain LF on Windows and Linux")
        self.assertEqual(hashlib.sha256(data).hexdigest(), manifest["sha256"]["geology_legend.json"])

    def test_legend_generator_writes_canonical_utf8_lf_bytes(self):
        legend = [{"unit": "AHi", "description": "Amazonian and Hesperian impact unit", "color": "#bd8267"}]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "legend.json"
            write_legend(path, legend)
            expected = json.dumps(legend, indent=2).encode("utf-8")
            self.assertEqual(path.read_bytes(), expected)
            self.assertNotIn(b"\r", path.read_bytes())


if __name__ == "__main__":
    unittest.main()
