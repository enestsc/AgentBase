import io
import json
import os
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from agentbase import office, quota
from agentbase.catalog import PACKS
from agentbase.install import install


class CuratedTests(unittest.TestCase):
    def test_selection_and_removal(self):
        for provider, folder in (("codex", ".agents"), ("claude", ".claude")):
            with TemporaryDirectory() as directory:
                root = Path(directory)
                args = {"providers": [provider], "packs": PACKS}
                preview = install(root, dry_run=True, **args)
                self.assertEqual(list(root.iterdir()), [])
                self.assertEqual(install(root, **args)["changes"], preview["changes"])
                self.assertFalse(install(root, update=True)["changes"])
                for name in PACKS:
                    path = root / folder / "skills" / ("agentbase-" + name) / "SKILL.md"
                    self.assertIn("name: agentbase-" + name, path.read_text())
                install(root, update=True, packs=["sbom"])
                self.assertFalse((root / ".agentbase/roles/explainer-video.md").exists())
                self.assertFalse(path.exists())
                install(root, update=True, packs=[])
                self.assertFalse(install(root, update=True)["changes"])


class QuotaTests(unittest.TestCase):
    @patch("time.time", return_value=1000)
    def test_screen_observation_ages_and_yields_to_statusline(self, clock):
        feed = quota.Feed("claude", "a")
        values = {"five_hour": [12, 1500], "seven_day": [60, 3000]}
        msg = {"state": "screen", "at": 990, "values": values}
        for at in (1001, 500, None):
            with self.assertRaises(ValueError):
                feed.receive(msg | {"at": at})
        feed.receive(msg)
        self.assertEqual(feed.snapshot(1000)["source"], "screen")
        self.assertEqual(feed.snapshot(1000)["windows"]["five_hour"]["remaining"], 88)
        self.assertEqual(feed.snapshot(1290)["state"], "stale")
        self.assertNotIn("five_hour", feed.snapshot(1500)["windows"])
        self.assertFalse(feed.snapshot(3000)["windows"])
        feed.receive({"state": "ok", "values": values})
        self.assertNotIn("source", feed.snapshot(1000))
        with self.assertRaises(ValueError):
            feed.receive(msg)

    def test_periodic_reader_clears_failure_and_stops(self):
        stop = Mock()
        stop.is_set.side_effect = [False, False, True]
        feed = quota.Feed("codex", "a")
        values = {"rateLimits": {"primary": {"windowDurationMins": 300, "usedPercent": 31, "resetsAt": 4000000000}}}
        seen = []
        stop.wait.side_effect = lambda seconds: seen.append((seconds, feed.snapshot(200)["state"]))
        with patch("agentbase.quota.codex_limits", side_effect=[values, OSError]), patch("time.time", return_value=200):
            quota.refresh_codex(feed, stop)
        self.assertEqual(seen, [(60, "partial"), (60, "offline")])
        # A failed read keeps the last good value, marked as not fresh once it ages.
        self.assertEqual(feed.snapshot(200)["windows"]["five_hour"]["remaining"], 69)
        self.assertTrue(feed.snapshot(200)["fresh"])
        self.assertFalse(feed.snapshot(600)["fresh"])

    def test_combined_feeds_have_independent_values(self):
        feeds = [quota.Feed(p, "a" * 32) for p in ("codex", "claude")]
        feeds[0].receive({"state": "ok", "values": {"five_hour": [30, 4000000000]}})
        with TemporaryDirectory() as directory, office.server(Path(directory), 0, feed=feeds) as http:
            worker = threading.Thread(target=http.serve_forever, daemon=True)
            worker.start()
            try:
                connection = HTTPConnection(*http.server_address, timeout=2)
                connection.request("GET", "/state", headers={"X-AgentBase-Office": "1"})
                first, second = json.loads(connection.getresponse().read())["quota"]
                self.assertEqual(first["windows"]["five_hour"]["remaining"], 70)
                self.assertEqual(second["state"], "missing")
                self.assertFalse(second["windows"])
                connection.close()
            finally:
                http.shutdown()
                worker.join()

    def test_stdio_requests_no_turn_or_account_profile(self):
        with patch("agentbase.quota.subprocess.Popen") as launch, patch.object(quota, "windows_store_codex", return_value=""):
            proc = launch.return_value.__enter__.return_value
            proc.stdin = io.BytesIO()
            proc.stdout = io.BytesIO(b'{"id":1,"result":{}}\n{"method":"notification"}\n'
                                     b'{"id":2,"result":{"rateLimits":{}}}\n')
            self.assertEqual(quota.codex_limits(), {"rateLimits": {}})
            self.assertEqual([json.loads(line)["method"] for line in proc.stdin.getvalue().splitlines()],
                             ["initialize", "initialized", "account/rateLimits/read"])
            proc.kill.assert_called_once()

    def test_codex_windows_not_position_or_tokens(self):
        row = {"primary": {"usedPercent": 0, "windowDurationMins": 10080, "resetsAt": 500},
               "secondary": {"usedPercent": 100, "windowDurationMins": 300, "resetsAt": 300}}
        data = {"rateLimitsByLimitId": {"codex": row, "other": {}}, "tokens": 10}
        self.assertEqual(quota.extract("codex", data), {"five_hour": [100, 300], "seven_day": [0, 500]})
        row["secondary"]["windowDurationMins"] = 15
        self.assertEqual(quota.extract("codex", {"rateLimits": row}), {"seven_day": [0, 500]})
        self.assertFalse(quota.extract("codex", {"tokens": 10}))

    def test_freshness_replays_and_clear(self):
        feed = quota.Feed("claude", "a")
        msg = {"state": "ok", "values": {"five_hour": [12.5, 200], "seven_day": [0, 800]}}
        with patch("time.time", side_effect=[100, 399]):
            feed.receive(msg)
            feed.receive(msg)
        self.assertEqual(feed.snapshot(101)["windows"]["five_hour"]["remaining"], 87.5)
        self.assertEqual(feed.snapshot(201)["state"], "partial")
        old = feed.snapshot(400)
        self.assertEqual((old["state"], old["fresh"], old["at"]), ("stale", False, 100))
        # Last reading stays visible until its own reset time passes.
        self.assertEqual(list(old["windows"]), ["seven_day"])
        self.assertFalse(feed.snapshot(900)["windows"])
        for state in ("loading", "offline", "missing"):
            feed.receive({"state": state})
            self.assertEqual(feed.snapshot(101)["state"], "ok" if state == "missing" else state)
            self.assertEqual(feed.snapshot(101)["windows"]["five_hour"]["remaining"], 87.5)
        for bad in (True, 101, -1, "private", float("nan"), None):
            self.assertFalse(quota.clean({"five_hour": [bad, 200]}))

    def test_loopback_pairing_and_browser_boundary(self):
        key = "a" * 32
        feed = quota.Feed("claude", key)
        with TemporaryDirectory() as directory, office.server(Path(directory), 0, feed=feed) as http:
            worker = threading.Thread(target=http.serve_forever, daemon=True)
            worker.start()
            try:
                def request(headers, body=None):
                    connection = HTTPConnection(*http.server_address, timeout=2)
                    try:
                        path = "/state" if body is None else "/quota/claude"
                        connection.request("GET" if body is None else "POST", path, body, headers)
                        r = connection.getresponse()
                        return r.status, r.read()
                    finally:
                        connection.close()

                data = {"rate_limits": {"five_hour": {"used_percentage": 20, "resets_at": 4000000000}},
                        "transcript_path": "private", "email": "private"}
                message = {"state": "ok", "values": quota.extract("claude", data)}
                with patch.dict(os.environ, AGENTBASE_QUOTA_CHANNEL=key), patch("sys.stdin") as stdin:
                    stdin.buffer.read.return_value = json.dumps(data).encode()
                    self.assertEqual(quota.publish("claude", http.server_port), "Quota received")
                headers = {"X-AgentBase-Office": "1"}
                status, body = request(headers)
                self.assertEqual(status, 200)
                self.assertNotIn(b"private", body)
                self.assertNotIn(key.encode(), body)
                self.assertEqual(json.loads(body)["quota"]["windows"]["five_hour"]["remaining"], 80)
                self.assertNotIn("quota", json.loads(request({})[1]))
                for bad in ({"Origin": "https://example.invalid"}, {"Host": "example.invalid"}, {"Sec-Fetch-Site": "cross-site"}):
                    self.assertEqual(request(headers | bad)[0], 403)
                    self.assertEqual(request({"X-AgentBase-Channel": key} | bad, json.dumps(message))[0], 403)
                self.assertEqual(request({"X-AgentBase-Channel": "b"*32}, json.dumps(message))[0], 403)
                self.assertFalse(quota.Feed("claude", "b"*32).snapshot(100)["windows"])
            finally:
                http.shutdown()
                worker.join()

    def test_codex_binary_falls_back_to_the_desktop_bundle(self):
        with TemporaryDirectory() as home:
            bundle = Path(home) / "codex"
            bundle.write_text("#!/bin/sh\n")
            bundle.chmod(0o755)
            with patch("agentbase.quota.shutil.which", side_effect=[None, "/usr/bin/codex"]), \
                    patch.object(quota, "BUNDLED_CODEX", (str(bundle),)):
                self.assertEqual(quota.codex_binary(), str(bundle))
                self.assertEqual(quota.codex_binary(), "/usr/bin/codex")
            with patch("agentbase.quota.shutil.which", return_value=None), patch.object(quota, "BUNDLED_CODEX", ()), \
                    patch.object(quota, "windows_store_codex", return_value=""):
                self.assertEqual(quota.codex_binary(), "codex")

    @unittest.skipIf(os.name == "nt", "POSIX permission bits")
    def test_pairing_file_is_private_and_environment_wins(self):
        with TemporaryDirectory() as home, patch.dict(os.environ, {"HOME": home, "USERPROFILE": home}), \
                patch.dict(os.environ, clear=False):
            os.environ.pop("AGENTBASE_QUOTA_CHANNEL", None)
            with self.assertRaises(quota.AgentBaseError):
                quota.channel()
            self.assertEqual(quota.pair(), "Quota pairing created")
            path = Path(home) / ".agentbase-quota-channel"
            value = path.read_text()
            self.assertEqual(oct(path.stat().st_mode & 0o777), "0o600")
            self.assertEqual(quota.channel(), value)
            self.assertEqual(quota.pair(), "Quota pairing already exists")
            self.assertEqual(path.read_text(), value)
            os.environ["AGENTBASE_QUOTA_CHANNEL"] = "b" * 32
            self.assertEqual(quota.channel(), "b" * 32)
            del os.environ["AGENTBASE_QUOTA_CHANNEL"]
            path.chmod(0o644)
            with self.assertRaises(quota.AgentBaseError):
                quota.channel()
            path.chmod(0o600)
            self.assertEqual(quota.pair(rotate=True), "Quota pairing rotated")
            self.assertNotEqual(path.read_text(), value)
            path.unlink()
            path.symlink_to(Path(home) / "elsewhere")
            with self.assertRaises(quota.AgentBaseError):
                quota.channel()


class WindowsCodexLookupTest(unittest.TestCase):
    def test_store_lookup_only_returns_existing_file(self):
        from unittest import mock

        from agentbase import quota
        with mock.patch.object(quota.os, "name", "posix"):
            self.assertEqual(quota.windows_store_codex(), "")
        with mock.patch.object(quota.os, "name", "nt"), \
                mock.patch.object(quota.subprocess, "run", side_effect=OSError):
            self.assertEqual(quota.windows_store_codex(), "")
