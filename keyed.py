"""Statistical watermarks whose keys are known.

SynthID-Text is scored by the Transformers code that applies it. Each check returns (tokens scored, p-value); the p-value is the chance of
text without that watermark scoring this high. Its .evidence() gives the score of every token behind that number.
"""
import bisect
import functools
import json
import math
import os
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Callable, NamedTuple

import torch
from huggingface_hub import hf_hub_download
from tokenizers import Tokenizer
from transformers.generation.logits_process import SynthIDTextWatermarkLogitsProcessor, WatermarkLogitsProcessor

MAX_GREEN = 800         # green lists cost one vocabulary shuffle per token
LCG = 6364136223846793005
torch.set_num_threads(1)       # green lists bring their own threads; nesting them is far slower


@functools.lru_cache
def load_model(repo):
    tok = Tokenizer.from_file(hf_hub_download(repo, "tokenizer.json"))
    tok.no_truncation()
    tok.no_padding()
    cfg = json.loads(Path(hf_hub_download(repo, "config.json")).read_text())
    return tok, cfg.get("vocab_size") or cfg["text_config"]["vocab_size"]


class Evidence(NamedTuple):
    at: list            # which tokens were scored, in order
    scores: list        # one per scored token
    mean: float         # what a token of unmarked text scores on average
    sd: float           # and its spread
    tail: Callable      # (total score, tokens scored) -> p-value


def _scheme(evidence):
    @functools.wraps(evidence)
    def check(*args, **kw):
        e = evidence(*args, **kw)
        return len(e.scores), e.tail(math.fsum(e.scores), len(e.scores)) if e.scores else 1.0
    check.evidence = evidence
    return check


NOTHING = Evidence([], [], 0.0, 1.0, lambda total, n: 1.0)


def _unique_ngrams(ids, n):
    """The first token after each distinct context, as (start, ngram). Repeats aren't independent evidence."""
    seen, out = set(), []
    for i in range(len(ids) - n + 1):
        ctx = tuple(ids[i:i + n - 1])
        if ctx not in seen:
            seen.add(ctx)
            out.append((i, ids[i:i + n]))
    return out


def _normal_tail(z):
    return 0.5 * math.erfc(z / math.sqrt(2))


@_scheme
def synthid(ids, vocab, device, keys, ngram_len=5, sampling_table_size=2**16, sampling_table_seed=0):
    proc = SynthIDTextWatermarkLogitsProcessor(
        ngram_len=ngram_len, keys=keys, sampling_table_size=sampling_table_size,
        sampling_table_seed=sampling_table_seed, context_history_size=1024, device=torch.device(device))
    grams = _unique_ngrams(ids, ngram_len)
    if not grams:
        return NOTHING
    g = proc.sample_g_values(proc.compute_ngram_keys(torch.tensor([[g for _, g in grams]], device=device)))
    # Every layer reads the table at one public index plus a fixed offset, so
    # the exact mean and spread for unmarked text can be read off the table.
    q = sampling_table_size
    base = torch.arange(q, device=device)
    by_index = sum(proc.sampling_table[(base + (k * LCG + 1) % q) % q].double() for k in keys) / len(keys)
    mean, sd = by_index.mean().item(), by_index.std().item()
    return Evidence([i + ngram_len - 1 for i, _ in grams], g[0].double().mean(-1).tolist(), mean, sd,
                    lambda total, n: _normal_tail((total / n - mean) / (sd / math.sqrt(n))))


@functools.lru_cache(maxsize=4)
def _green_ranks(grams, vocab, device, key):
    """Where each token falls in the vocabulary shuffle seeded by the token before it.

    A token is green if it lands in the first part, so one shuffle serves every ratio.
    """
    after = {}
    for prev, tok in grams:
        after.setdefault(prev, []).append(tok)

    def ranks(prev):
        rng = torch.Generator(device=device).manual_seed(key * prev % (2**64 - 1))
        order = torch.randperm(vocab, device=device, generator=rng)
        return [(order == tok).nonzero()[0, 0] for tok in after[prev]]

    with ThreadPoolExecutor(1 if device == "cuda" else os.cpu_count() or 1) as pool:
        return torch.stack([r for rs in pool.map(ranks, after) for r in rs]).cpu()


def _binomial_tail(hits, n, p):
    logs = [math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1) + i * math.log(p)
            + (n - i) * math.log(1 - p) for i in range(int(hits), n + 1)]
    return min(1.0, math.fsum(math.exp(x) for x in logs))


@_scheme
def greenlist(ids, vocab, device, hashing_key=15485863, greenlist_ratio=0.25, seeding_scheme="lefthash",
              context_width=1):
    size, p = int(vocab * greenlist_ratio), greenlist_ratio
    width = 2 if seeding_scheme == "lefthash" else context_width
    first = {}                                  # each distinct run of tokens counts once, where it first appears
    for i in range(len(ids) - width + 1):
        first.setdefault(tuple(ids[i:i + width]), i + width - 1)
    grams = tuple(first)[:MAX_GREEN]
    if not grams:
        return NOTHING
    if seeding_scheme == "lefthash":            # only the last token seeds the list, whatever the width
        grouped = {}                            # _green_ranks answers in this order
        for g in grams:
            grouped.setdefault(g[0], []).append(g)
        ranks = _green_ranks(grams, vocab, device, hashing_key).tolist()
        green = dict(zip((g for gs in grouped.values() for g in gs), (r < size for r in ranks)))
    else:                                       # the token being judged is part of its own seed
        proc = WatermarkLogitsProcessor(vocab, device, greenlist_ratio=greenlist_ratio, hashing_key=hashing_key,
                                        seeding_scheme=seeding_scheme, context_width=context_width)
        green = {g: bool((proc._get_greenlist_ids(torch.tensor(g, device=device)) == g[-1]).any()) for g in grams}
    return Evidence([first[g] for g in grams], [float(green[g]) for g in grams], p, math.sqrt(p * (1 - p)),
                    lambda total, n: _binomial_tail(total, n, p))


# vLLM's detector, rewritten without the vLLM dependency. vLLM is copyright its
# contributors, under Apache-2.0 (licenses/Apache-2.0.txt).
M32 = 0xFFFFFFFF


def _philox(c, k):
    c0, c1, c2, c3 = c
    k0, k1 = k
    for _ in range(10):
        a, b = 0xD2511F53 * c0, 0xCD9E8D57 * c2
        c0, c1, c2, c3 = (b >> 32) ^ c1 ^ k0, b & M32, (a >> 32) ^ c3 ^ k1, a & M32
        k0, k1 = (k0 + 0x9E3779B9) & M32, (k1 + 0xBB67AE85) & M32
    return c0, c1, c2, c3


def _philox_uniform(key, context, token):
    k0, k1 = key & M32, key >> 32
    state = (0x574D4358, len(context), 0, 0)
    for off in range(0, len(context), 4):
        block = [context[off + i] & M32 if off + i < len(context) else M32 - i for i in range(4)]
        state = _philox([s ^ b for s, b in zip(state, block)], (k0 ^ off, k1))
    out = _philox((token >> 2, state[0], state[1], state[2]), (k0 ^ state[3], k1 ^ 0x574D544B))
    return ((out[token & 3] >> 8) + 1) / (2**24 + 1)


def _gamma_tail(total, n):
    return torch.special.gammaincc(torch.tensor(float(n), dtype=torch.float64),
                                   torch.tensor(total, dtype=torch.float64)).item()


@_scheme
def gumbel(ids, vocab, device, key, context_width=4):
    at, scores = [], []
    for i, g in _unique_ngrams([-1] * context_width + list(ids), context_width + 1):
        u = torch.tensor(_philox_uniform(key, g[:-1], g[-1]), dtype=torch.float32).item()     # vLLM rounds to 32 bits
        at.append(i)
        scores.append(-math.log1p(-u) if u < 1 else 40.0)
    return Evidence(at, scores, 1.0, 1.0, _gamma_tail)


SCHEMES = {"synthid": synthid, "greenlist": greenlist, "gumbel": gumbel}


def devices(scheme):
    """PyTorch's random numbers differ between CPU and GPU, so the marks do too."""
    if scheme == "gumbel":
        return ["cpu"]
    return ["cuda", "cpu"] if torch.cuda.is_available() else ["cpu"]


def _mark_args(mark):
    return {k: v for k, v in mark.items() if k not in ("name", "scheme")}


def run(text, config, progress=lambda name: None):
    """Returns (results, problems). Each result is a dict; p is not yet corrected."""
    results, problems = [], []
    for model in config["models"]:
        progress(model["name"])
        try:
            tok, vocab = load_model(model["repo"])
        except Exception as e:
            problems.append(f"{model['name']}: couldn't load its tokenizer ({type(e).__name__})")
            continue
        ids = tok.encode(text, add_special_tokens=False).ids
        for mark in config["watermarks"]:
            for device in devices(mark["scheme"]):
                n, p = SCHEMES[mark["scheme"]](ids, vocab, device, **_mark_args(mark))
                results.append({"model": model["name"], "mark": mark["name"], "scheme": mark["scheme"],
                                "device": device, "tokens": n, "p": p})
    return results, problems


# Chinese and Japanese don't put spaces between words, so there each character stands alone.
_CJK = "\u3040-\u30ff\u3400-\u9fff\uf900-\ufaff"
WORDS = re.compile(rf"[{_CJK}]|[^\s{_CJK}]+")


def explain(text, repo, mark, device):
    """The evidence for one check, word by word.

    Each word has the text before it, its scored tokens, z (how far they lean toward the
    watermark, in standard deviations), and p for the text up to and including that word.
    """
    tok, vocab = load_model(repo)
    enc = tok.encode(text, add_special_tokens=False)
    e = SCHEMES[mark["scheme"]].evidence(enc.ids, vocab, device, **_mark_args(mark))
    words, starts, end = [], [], 0
    for m in WORDS.finditer(text):
        words.append({"before": text[end:m.start()], "text": m.group(), "tokens": []})
        starts.append(m.start())
        end = m.end()
    for i, score in zip(e.at, e.scores):
        a, b = enc.offsets[i]
        a += len(text[a:b]) - len(text[a:b].lstrip()) if text[a:b].strip() else 0
        if words:                               # line breaks go with the word before them
            words[max(0, bisect.bisect_right(starts, a) - 1)]["tokens"].append(
                {"text": text[slice(*enc.offsets[i])], "score": score})
    total, n, p = 0.0, 0, 1.0
    for w in words:
        k = len(w["tokens"])
        if k:
            here = math.fsum(t["score"] for t in w["tokens"])
            total, n = total + here, n + k
            p = e.tail(total, n)
        w["z"] = (here - k * e.mean) / (e.sd * math.sqrt(k)) if k else None
        w["p"] = p
    return {"words": words, "after": text[end:], "mean": e.mean, "tokens": len(enc.ids), "scored": n, "p": p}
