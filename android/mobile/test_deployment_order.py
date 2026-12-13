"""Regression for the PySide6 Android deployment JNI load-order patch."""
import itertools
import logging
from pathlib import Path
import runpy
import types
import unittest


patch_qt_load_order = runpy.run_path(
    str(Path(__file__).resolve().parents[1] / "probe" / "configure_deployment.py")
)["patch_qt_load_order"]


class DeploymentOrderTests(unittest.TestCase):
    def test_all_permutations_preserve_modules_with_core_first(self):
        # Actual module inventory from the successful and failing CI APKs.
        expected = "Core,Gui,Network,OpenGL,Qml,Quick,QuickControls2"
        source = 'def build(pysidedeploy_config):\n        modules = ",".join(pysidedeploy_config.modules)\n        return modules\n'
        namespace = {"logging": logging}
        exec(compile(patch_qt_load_order(source), "<deployment fixture>", "exec"), namespace)
        for modules in itertools.permutations(expected.split(",")):
            config = types.SimpleNamespace(modules=modules)
            self.assertEqual(namespace["build"](config), expected)

    def test_missing_or_changed_upstream_anchor_is_explicit(self):
        with self.assertRaises(RuntimeError):
            patch_qt_load_order("unexpected upstream implementation")

    def test_mobile_stages_quilt_dependencies(self):
        script = (Path(__file__).resolve().parents[1] / "build_apk.sh").read_text(encoding="utf-8")
        line = next(line for line in script.splitlines() if line.strip().startswith("mobile)"))
        modules = line.split('modules="', 1)[1].split('"', 1)[0].split()
        for name in ("packaging_draft", "source_patches", "quilt_series", "quilt_review"):
            self.assertIn(name, modules)
