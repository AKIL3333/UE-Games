import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SKILL = Path(__file__).resolve().parents[1]
PROFILE = (SKILL / "templates/example_plan.md").read_text(encoding="utf-8").split("## Assets")[0]
TABLE = "| # | Asset | Kind | Role | Source | Modification | Skill | Licence | Notes | Status |\n"


class CompletedOutputs(unittest.TestCase):
    def test_plan(self):
        cases = [
            # Source, modification, notes, status, expected exit
            ("Poly Haven", "as-is", "", "done RawAssets/missing.glb", 1),
            ("Art department", "paint", "", "done RawAssets/missing.glb", 1),
            ("Art department", "paint", "reference photo.jpg", "done RawAssets/crate.glb", 0),
            ("Poly Haven", "as-is", "", "done RawAssets/crate.glb", 0),
            ("Poly Haven", "as-is", "", "planned RawAssets/missing.glb", 0),
            ("Poly Haven", "paint", "outputs RawAssets/missing.glb", "done", 1),
            ("Poly Haven", "paint", "outputs RawAssets/crate.glb", "done", 0),
        ]
        with tempfile.TemporaryDirectory() as folder:
            project = Path(folder)
            (project / "RawAssets").mkdir()
            (project / "RawAssets/crate.glb").touch()
            (project / "Docs").mkdir()
            plan = project / "Docs/asset_plan.md"
            for source, mod, notes, status, expected in cases:
                with self.subTest(source=source, mod=mod, notes=notes, status=status):
                    row = f"| 1 | Crate | prop | mid | {source} | {mod} | ue-asset-modifier | CC0 | {notes} | {status} |\n"
                    plan.write_text(PROFILE + TABLE + row, encoding="utf-8")
                    result = subprocess.run([sys.executable, str(SKILL / "scripts/check_asset_plan.py"), str(plan)],
                                            capture_output=True, text=True)
                    self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
                    if expected:
                        self.assertIn("output RawAssets/missing.glb is not on disk", result.stdout)
                    if source == "Art department":
                        self.assertIn("WARN [unknown-source]", result.stdout)


if __name__ == "__main__":
    unittest.main()
