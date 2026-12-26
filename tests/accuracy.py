"""Slow end-to-end test: marks real model output, then tries to detect it.

python tests/accuracy.py                      detection rate for each watermark
python tests/accuracy.py --unmarked FILE...   false alarms on text with no watermark
Generates with Qwen3-0.6B, on the GPU if there is one. The two can run at once.
"""
import json
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer, SynthIDTextWatermarkingConfig, WatermarkingConfig

import check
import keyed

REPO = "Qwen/Qwen3-0.6B"
TOPICS = ["the history of tea", "how bridges stay up", "a storm at sea", "why cities grow", "learning the violin",
          "the life of a honeybee", "a train journey", "how bread rises", "a lost letter", "the night sky",
          "repairing a bicycle", "a village market", "volcanoes", "the first snow of winter", "chess", "lighthouses"]
CONFIG = json.loads((ROOT / "watermarks.json").read_text())
DEV = "cuda" if torch.cuda.is_available() else "cpu"


class Gumbel:
    """What vLLM's sampler does, for the scheme Transformers doesn't have."""
    def __init__(self, key, width, prompt_len):
        self.key, self.width, self.n, self.seen = key, width, prompt_len, {}

    def __call__(self, ids, scores):
        for row in range(len(ids)):
            ctx = tuple(([-1] * self.width + ids[row, self.n:].tolist())[-self.width:])
            if ctx in self.seen.setdefault(row, set()):
                continue
            self.seen[row].add(ctx)
            top = scores[row].topk(50)          # this runs before generate() applies its own top_k
            best = max(zip(top.values.tolist(), top.indices.tolist()),
                       key=lambda s: s[0] - _loglog(keyed._philox_uniform(self.key, ctx, s[1])))[1]
            scores[row] = float("-inf")
            scores[row, best] = 0.0
        return scores


def _loglog(u):
    return math.log(-math.log(u))


def generate(model, tok, mark, device, count, tokens):
    prompts = [tok.apply_chat_template([{"role": "user", "content": f"Write a long essay about {t}."}], tokenize=False,
                                       add_generation_prompt=True, enable_thinking=False) for t in TOPICS[:count]]
    enc = tok(prompts, return_tensors="pt", padding=True).to(device)
    n = enc.input_ids.shape[1]
    kw = {}
    if mark:
        a = {k: v for k, v in mark.items() if k not in ("name", "scheme")}
        if mark["scheme"] == "synthid":
            kw["watermarking_config"] = SynthIDTextWatermarkingConfig(**a)
        elif mark["scheme"] == "greenlist":
            kw["watermarking_config"] = WatermarkingConfig(bias=2.0, **a)
        else:
            kw["logits_processor"] = [Gumbel(a["key"], a["context_width"], n)]
    torch.manual_seed(1)
    out = model.generate(**enc, do_sample=True, temperature=1.0, top_k=50, top_p=1.0, max_new_tokens=tokens, **kw)
    return tok.batch_decode(out[:, n:], skip_special_tokens=True)


def verdict(text, config=CONFIG):
    res, bad = keyed.run(text, config)
    assert not bad, bad
    total = len(res) * len(CONFIG["models"]) / len(config["models"])      # hold every test to the real threshold
    return [r for r in res if r["p"] * total < check.FOUND], res


def detection():
    tok = AutoTokenizer.from_pretrained(REPO, padding_side="left")
    model = AutoModelForCausalLM.from_pretrained(REPO, dtype=torch.float32 if DEV == "cpu" else torch.bfloat16).to(DEV)
    fails = 0
    qwen = dict(CONFIG, models=CONFIG["models"][:1])
    for mark in CONFIG["watermarks"]:
        t0 = time.time()
        texts = generate(model, tok, mark, DEV, 16, 400)
        for words in (75, 150, 300):
            hits = [verdict(" ".join(t.split()[:words]), qwen)[0] for t in texts]
            right = sum(any(h["mark"] == mark["name"] and h["model"] == "Qwen 3" for h in hh) for hh in hits)
            print(f"{mark['name'][:46]:<46} first {words:>3} words: {right}/16 found", flush=True)
        fails += right < 12
        print(f"  ({time.time() - t0:.0f} s)")
    plain = generate(model, tok, None, DEV, 16, 400)
    false = sum(bool(verdict(t, qwen)[0]) for t in plain)
    print(f"Same model, no watermark: {false}/16 falsely flagged")
    return fails > 0 or false > 0


def false_alarms(paths):
    plain = []
    for path in paths:
        words = Path(path).read_text(errors="ignore").split()
        plain += [" ".join(words[i:i + 400]) for i in range(0, min(len(words) - 399, 4000), 400)]
    ps, false = [], 0
    for t in plain:
        hits, res = verdict(t)
        false += bool(hits)
        ps += res
        for h in hits:
            print("  FALSE ALARM", h, repr(t[:80]))
    print(f"Unmarked: {false}/{len(plain)} texts falsely flagged, {len(ps)} checks")
    for s in keyed.SCHEMES:
        x = [r["p"] for r in ps if r["scheme"] == s]
        print(f"  {s:<10} share of p-values under 0.01: {sum(v < 0.01 for v in x) / len(x):.4f}, "
              f"under 0.001: {sum(v < 0.001 for v in x) / len(x):.4f}, smallest: {min(x):.1e}")
    return false > 0


if __name__ == "__main__":
    sys.exit(false_alarms(sys.argv[2:]) if sys.argv[1:2] == ["--unmarked"] else detection())
