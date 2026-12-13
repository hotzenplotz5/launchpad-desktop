"""Native dependency graph: immutable nodes and exact selection, no network."""
import os
from dataclasses import replace
from unittest import TestCase, skipIf

try:
    from PySide6.QtWidgets import QApplication
except ImportError:
    QApplication = None


@skipIf(QApplication is None, "PySide6 unavailable")
class DependencyGraphWidgetTests(TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        cls.app = QApplication.instance() or QApplication([])

    def test_graph_preserves_target_identity_and_navigation(self):
        from launchpad_desktop.package_refresh import RefreshTarget
        from launchpad_desktop.preflight import PreflightReport, project_dependency_graph
        from launchpad_desktop.ui_dependency_graph import DependencyGraphWidget
        target = RefreshTarget("owner/lib", "repo", "recipe-lib", "lib",
            "", "import", "main", "a"*40, "a"*40, "archive", "noble",
            "build_available", recipe_check="base_target_confirmed")
        reports = (
            PreflightReport(target, (), "lib", "1", ("libdev",), (), True),
            PreflightReport(replace(target, github="owner/app", recipe="recipe-app", name="app"),
                            (), "app", "1", ("app-bin",), ("libdev",), True),
            PreflightReport(replace(target, recipe="recipe-other", series="resolute"),
                            (), "lib", "1", ("libdev",), (), True),
            PreflightReport(replace(target, recipe="unknown", recipe_check="stale"), ()),
        )
        graph = project_dependency_graph(reports)
        widget = DependencyGraphWidget(reports, graph)
        self.addCleanup(widget.close)
        self.assertEqual(set(widget.nodes), {0, 1, 2, 3})
        self.assertEqual(graph.edges, ((0, 1, "libdev"),))
        self.assertGreater(widget.nodes[1].x(), widget.nodes[0].x())
        self.assertTrue(any(item.toolTip() == "libdev" for item in widget.scene.items()))
        self.assertFalse(widget.buttons["package"].isEnabled())
        selected = []
        widget.navigate.connect(lambda action, target: selected.append((action, target)))
        widget.nodes[2].setSelected(True)
        self.assertIs(widget.selected_target(), reports[2].target)
        self.assertIn("resolute", widget.selection.text())
        widget.buttons["recipe"].click()
        widget.buttons["builds"].click()
        widget.buttons["package"].click()
        self.assertEqual(selected, [(action, reports[2].target) for action in ("recipe", "builds", "package")])
        widget.scene.clearSelection()
        self.assertFalse(widget.buttons["builds"].isEnabled())

    def test_cycle_and_blocked_nodes_remain_visible(self):
        from launchpad_desktop.package_refresh import RefreshTarget
        from launchpad_desktop.preflight import PreflightReport, project_dependency_graph
        from launchpad_desktop.ui_dependency_graph import DependencyGraphWidget
        target = RefreshTarget("owner/lib", "repo", "recipe", "lib", "", "import", "main",
                               "a"*40, "a"*40, "archive", "noble", "unknown",
                               recipe_check="base_target_confirmed")
        reports = tuple(PreflightReport(replace(target, recipe=name), (), name, "1",
            (name,), (dependency,), True) for name, dependency in
            (("aa", "bb"), ("bb", "aa"), ("cc", "aa")))
        graph = project_dependency_graph(reports)
        widget = DependencyGraphWidget(reports, graph)
        self.addCleanup(widget.close)
        self.assertEqual(graph.cycles, (0, 1))
        self.assertEqual(graph.blocked, (2,))
        self.assertEqual(widget.nodes[0].x(), widget.nodes[1].x())
        self.assertGreater(widget.nodes[2].x(), widget.nodes[1].x())


    def test_saved_chain_graph_displays_real_order_and_observations(self):
        from launchpad_desktop.ui_dependency_graph import DependencyGraphWidget
        steps = (dict(name="lib", github="owner/lib", recipe="r1", archive="archive",
                      series="noble", layer=1, needs=[], unresolved=0),
                 dict(name="app", github="owner/app", recipe="r2", archive="archive",
                      series="noble", layer=2, needs=[0], unresolved=1))
        graph = DependencyGraphWidget.from_saved_plan(steps)
        self.addCleanup(graph.close)
        self.assertGreater(graph.nodes[1].x(), graph.nodes[0].x())
        self.assertEqual(graph.buttons, {})
        graph.update_statuses({0: ("Veröffentlicht", "published"), 1: ("Wartet", "dependency_wait")})
        self.assertEqual(graph.status_labels[0].text(), "Veröffentlicht")
        self.assertEqual(graph.status_labels[1].text(), "Wartet")
        chosen = []
        graph.indexSelected.connect(chosen.append)
        graph.select_index(1)
        self.assertEqual(chosen, [1])
        self.assertEqual(graph.selected_target().name, "app")
