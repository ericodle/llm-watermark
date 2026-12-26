"""Fast tests: python -m unittest discover tests"""
import os
import pty
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import hidden
import keyed


def found(text):
    return [m for level, m in hidden.scan(text) if level == "found"]


class Hidden(unittest.TestCase):
    def test_clean_text_is_clean(self):
        for t in ("Plain text, with “quotes” — and dashes.", "👨‍👩‍👧 ❤️ 1️⃣ ©️ 🏴󠁧󠁢󠁳󠁣󠁴󠁿 🏳️‍🌈 👍🏽", "می‌خواهم", "क्‍ष", "\ufeffStart",
                  "Москва and London and Αθήνα", "naïve café", "שלום\u200f!", "台灣的茶"):
            self.assertEqual(found(t), [], t)

    def test_messages_are_decoded(self):
        tags = "".join(chr(0xE0000 + ord(c)) for c in "made by bot")
        self.assertIn("made by bot", found("Hi" + tags)[0])
        vs = "".join(chr(0xFE00 + b if b < 16 else 0xE0100 + b - 16) for b in b"secret")
        for carrier in ("a", "😀"):
            self.assertIn("secret", found(carrier + vs)[0])
        bits = "".join(f"{b:08b}" for b in b"gpt").replace("0", "\u200b").replace("1", "\u200c")
        self.assertIn("gpt", found("Hello" + bits + " there")[0])

    def test_windows_ai(self):
        hits = found("Some\u200b\u034f\u2060\u200b text.\u200b\u034f\u2060\u200b")
        self.assertEqual(len(hits), 1)
        self.assertIn("Windows AI watermark, 2 time", hits[0])

    def test_other_marks(self):
        self.assertTrue(found("zero\u200bwidth"))
        self.assertTrue(found("p\u0430ypal"))
        self.assertTrue(found("abc\u202edef"))
        self.assertEqual([lv for lv, _ in hidden.scan("a\u202fb\u00a0c")], ["note"])


class Keyed(unittest.TestCase):
    def test_gumbel_matches_vllm(self):
        # A fixture from vLLM's own test suite.
        ids = GOLDEN["generation"]
        n, p = keyed.gumbel(ids, 0, "cpu", key=GOLDEN["key"], context_width=GOLDEN["context_width"])
        self.assertEqual(n, GOLDEN["scored"])
        self.assertAlmostEqual(p / GOLDEN["p"], 1, places=5)

    def test_green_lists_match_transformers(self):
        import torch
        from transformers.generation.logits_process import WatermarkLogitsProcessor
        ids = [(i * i * 7 + i) % 5000 for i in range(60)]
        grams = tuple(dict.fromkeys(zip(ids, ids[1:])))
        for device in keyed.devices("greenlist"):
            ranks = keyed._green_ranks(grams, 5000, device, 15485863)
            order = {}
            for g in grams:
                order.setdefault(g[0], []).append(g)
            flat = [g for gs in order.values() for g in gs]
            for ratio in (0.25, 0.5):
                proc = WatermarkLogitsProcessor(5000, device, greenlist_ratio=ratio)
                want = [bool((proc._get_greenlist_ids(torch.tensor([a], device=device)) == b).any()) for a, b in flat]
                self.assertEqual((ranks < int(5000 * ratio)).tolist(), want)

    def test_tiny_inputs(self):
        for ids in ([], [5], [5, 6, 7]):
            for name, f in keyed.SCHEMES.items():
                args = {"synthid": {"keys": [1, 2]}, "greenlist": {}, "gumbel": {"key": 1}}[name]
                n, p = f(ids, 1000, "cpu", **args)
                self.assertTrue(0 <= p <= 1)


class Paste(unittest.TestCase):
    def test_long_line_survives_the_terminal(self):
        code = ("import sys; sys.path.insert(0, sys.argv[1]); import check; d = check.read_paste();"
                "open(sys.argv[2], 'wb').write(d)")
        out = f"/tmp/paste-{os.getpid()}"
        master, slave = pty.openpty()
        p = subprocess.Popen([sys.executable, "-c", code, str(ROOT), out], stdin=slave, stdout=subprocess.DEVNULL,
                             stderr=subprocess.PIPE)
        p.stderr.readline()
        import threading
        import time
        def drain():
            try:
                while os.read(master, 65536):
                    pass
            except OSError:
                pass
        threading.Thread(target=drain, daemon=True).start()
        time.sleep(0.5)
        want = ("word " * 4000 + "\n\nsecond paragraph é\u200b end").encode()
        rest = want + b"\x04"
        while rest:
            rest = rest[os.write(master, rest[:1000]):]
        p.wait(20)
        p.stderr.close()
        with open(out, "rb") as f:
            self.assertEqual(f.read(), want)
        os.remove(out)


GOLDEN = __import__("json").loads((Path(__file__).with_name("vllm_golden.json")).read_text())

if __name__ == "__main__":
    unittest.main()
