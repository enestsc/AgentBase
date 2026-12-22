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

    def test_everyday_requests_reach_the_catalog(self):
        for goal in ("blog için içerik üreteceğiz", "content calendar for social media", "yatırımcı sunumu lazım",
                     "sitenin SEO çalışması", "tanıtım videosunu hazırla", "kütüphanenin güncel dokümanına bak"):
            self.assertTrue(self.ask(goal)["external"], goal)

    def test_installed_pack_skills_are_reported_ready(self):
        skill = self.root / ".claude/skills/hallmark/SKILL.md"
        skill.parent.mkdir(parents=True)
        skill.write_text("x", encoding="utf-8")
        rows = {row["repo"]: row["ready"] for row in self.ask("arayüz tasarımı")["external"]}
        self.assertEqual(rows["Nutlope/hallmark"], ["hallmark"])

    def test_every_live_entry_is_reachable(self):
        unrouted = [item["repo"] for item in external()["items"]
                    if not item["routes"] and item["verdict"] != "hold" and not item["archived"]]
        self.assertEqual(unrouted, [])

    def test_provider_and_delegation_limits_filter_entries(self):
        self.assertIn("wshobson/agents", json.dumps(self.ask("parallel")))
        self.assertNotIn("wshobson/agents", json.dumps(self.ask("parallel", "codex")))
        self.assertIn("zetbrush/multiagents", json.dumps(self.ask("parallel")["external"]))
        (self.root / "AGENTS.md").write_text("Do not use subagents.", encoding="utf-8")
        self.assertNotIn("zetbrush/multiagents", json.dumps(self.ask("parallel")["external"]))


if __name__ == "__main__":
    unittest.main()
