import json
import unittest
from pathlib import Path
from l1_source import load_projection, source_order
from validate_l1 import CURRENT
from validate_links import validate_links
from framework.formation.system import System, ModelError
from framework.formation.document import read as read_document


class FormationIntegration(unittest.TestCase):
    def test_shared_source_graph(self):
        graph = {"Base": [], "A": ["Base"], "B": ["Base"], "C": ["A", "B"]}
        self.assertEqual(source_order(graph, ["C"]), ["Base", "A", "B", "C"])
        graph["C"].reverse()
        order = source_order(graph, ["C"])
        self.assertEqual(len(order), len(set(order)))
        self.assertLess(order.index("Base"), order.index("A"))
        self.assertLess(order.index("Base"), order.index("B"))
        self.assertEqual(order[-1], "C")

    def test_invalid_sources(self):
        for graph in ({"A": ["A"]}, {"A": ["missing"]}, {"A": ["B", "B"], "B": []}):
            with self.assertRaises(ValueError):
                source_order(graph, ["A"])

    def test_current_binding_uses_same_graph(self):
        l1 = load_projection(CURRENT)
        modules = [json.loads((CURRENT / path).read_text()) for path in l1["modules"]]
        graph = {m["module"]: m["parents"] for m in modules}
        order = source_order(graph, ["Outcome"])
        self.assertEqual(set(order), set(graph))
        self.assertEqual(validate_links(l1, modules), [])
        graph["Project"] = ["Outcome"]
        with self.assertRaises(ValueError):
            source_order(graph, ["Outcome"])

    def test_core_rejects_same_graph_errors(self):
        with self.assertRaisesRegex(ModelError, "cycle"):
            System({"A": {"extends": ["A"], "components": {}}}, "A")

    def test_reader_link_and_self_model(self):
        root = Path(__file__).resolve().parents[1]
        self.assertIn('href="./formation.html"', (root / "docs/index.html").read_text())
        self.assertIn("<svg", (root / "docs/formation.html").read_text())
        model = read_document(root / "framework/formation/self.yaml")
        self.assertTrue(System(model["modules"], "L1").call("Meta.check", {"model": model}))


if __name__ == "__main__":
    unittest.main()
