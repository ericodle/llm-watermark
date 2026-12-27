"""Fast tests of the graphical version: python -m unittest discover tests"""
import http.client
import json
import sys
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import check
import gui
import keyed

CONFIG = json.loads((ROOT / "watermarks.json").read_text())
CONFIG["models"] = CONFIG["models"][:1]
TEXT = (ROOT / "samples/gumbel.txt").read_text()


class Gui(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = gui.make_server("from a file", CONFIG)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def ask(self, method, path, body=None, **headers):
        c = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=60)
        c.request(method, path, None if body is None else json.dumps(body), headers)
        r = c.getresponse()
        out = r.status, r.read()
        c.close()
        return out

    def test_pages(self):
        self.assertIn(b"<title>", self.ask("GET", "/")[1])
        self.assertEqual(self.ask("GET", "/text"), (200, b"from a file"))
        self.assertEqual(self.ask("GET", "/samples/gumbel.txt")[0], 200)
        self.assertEqual(self.ask("GET", "/samples/../check.py")[0], 404)

    def test_other_websites_are_refused(self):
        self.assertEqual(self.ask("GET", "/text", Host="evil.example")[0], 403)
        self.assertEqual(self.ask("POST", "/check", {"text": "x"}, Origin="https://evil.example")[0], 403)

    def test_bad_requests(self):
        for body in ([], {}, {"text": 5}):
            self.assertEqual(self.ask("POST", "/check", body)[0], 400)
        self.assertEqual(self.ask("POST", "/explain", {"text": "x", "model": "?"})[0], 400)

    def test_check_then_explain(self):
        lines = [json.loads(x) for x in self.ask("POST", "/check", {"text": TEXT})[1].splitlines()]
        best = lines[-1]["results"][0]
        self.assertTrue(best["found"])
        self.assertEqual(best["mark"], "vLLM Gumbel, documentation key")
        status, data = self.ask("POST", "/explain", {"text": TEXT, **best})
        self.assertEqual(status, 200)
        self.assertAlmostEqual(json.loads(data)["words"][-1]["p"] / best["p"], 1, places=9)

    def test_words_add_up_to_the_verdict(self):
        awkward = "Hi 👨‍👩‍👧 naïve\r\n\r\n  東京は大きい。 the the the the \u200bend\n"
        for text in (TEXT, awkward, " ", "one"):
            for mark in CONFIG["watermarks"]:
                r = keyed.run(text, dict(CONFIG, watermarks=[mark]))[0][0]
                e = keyed.explain(text, CONFIG["models"][0]["repo"], mark, r["device"])
                self.assertEqual("".join(w["before"] + w["text"] for w in e["words"]) + e["after"], text)
                if e["words"]:
                    self.assertAlmostEqual(e["p"], r["p"], places=12)
                    self.assertEqual(sum(len(w["tokens"]) for w in e["words"]), r["tokens"])


if __name__ == "__main__":
    unittest.main()
