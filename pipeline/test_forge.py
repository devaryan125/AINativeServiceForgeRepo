import contextlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pipeline import controls
from pipeline.forge import ForgeOrchestrator


class ForgePreflightTest(unittest.TestCase):
    def test_preflight_result_field_controls_handoff(self):
        with tempfile.TemporaryDirectory() as temporary:
            state_path = Path(temporary) / "state.json"
            controls.initialize_state(
                state_path,
                controls.ROOT / "pipeline" / "features" / "fixture.md",
                controls.ROOT / "pipeline" / "planning" / "fixture.md",
            )
            forge = ForgeOrchestrator()
            for status, expected in (("passed", True), ("blocked", False)):
                with self.subTest(status=status), \
                        patch("pipeline.preflight.run", return_value={"preflight": status, "report": "report.json"}) as run, \
                        contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(expected, forge.run_preflight(state_path))
                    run.assert_called_once_with(unittest.mock.ANY, str(state_path), None)

    def test_missing_config_still_stops_preflight(self):
        with tempfile.TemporaryDirectory() as temporary:
            state_path = Path(temporary) / "state.json"
            controls.initialize_state(
                state_path,
                controls.ROOT / "pipeline" / "features" / "fixture.md",
                controls.ROOT / "pipeline" / "planning" / "fixture.md",
            )
            with self.assertRaises(TypeError):
                ForgeOrchestrator().run_preflight(state_path)


if __name__ == "__main__":
    unittest.main()
