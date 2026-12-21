import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from agentbase import recommend
from agentbase.catalog import external


def inventory(_home):
    empty = {"issues": [], "auto": "manual"}
    return {"providers": {"codex": empty, "claude": empty}}


class SkillCatalogTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.enterContext(patch.object(recommend, "inventory", inventory))

    def ask(self, goal, provider="claude"):
        return recommend.recommend(self.root, self.root, goal, provider)

    def test_every_entry_is_pinned_described_and_routable(self):
        items = external()["items"]
        self.assertEqual(len({item["repo"].casefold() for item in items}), len(items))
        routes = {route[0] for route in recommend.ROUTES}
        for item in items:
            self.assertRegex(item["revision"], re.compile("^[0-9a-f]{40}$"))
            self.assertIn(item["verdict"], ("core", "suggest", "hold"))
            self.assertIn(item["compat"], ("both", "claude", "codex", "tool"))
            self.assertLessEqual(set(item["routes"]), routes)

    def test_matching_goal_gets_advisory_entries_and_unrelated_goal_gets_none(self):
        result = self.ask("tanıtım videosu hazırla")
        self.assertIn("petergpt/cpp-3d-styles", [row["repo"] for row in result["external"]])
        self.assertFalse(result["installed"])
        self.assertEqual(self.ask("zzz")["external"], [])
        self.assertEqual(list(self.root.iterdir()), [])

    def test_provider_and_delegation_limits_filter_entries(self):
        self.assertIn("wshobson/agents", json.dumps(self.ask("parallel")))
        self.assertNotIn("wshobson/agents", json.dumps(self.ask("parallel", "codex")))
        self.assertIn("zetbrush/multiagents", json.dumps(self.ask("parallel")["external"]))
        (self.root / "AGENTS.md").write_text("Do not use subagents.", encoding="utf-8")
        self.assertNotIn("zetbrush/multiagents", json.dumps(self.ask("parallel")["external"]))


if __name__ == "__main__":
    unittest.main()
