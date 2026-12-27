# llm-watermark

A small local program: paste text, and it looks for LLM watermarks.

```
./run.sh                 # paste, then press Ctrl+D
./run.sh essay.txt       # check a file
wl-paste | ./run.sh      # check the clipboard (Wayland)
./run.sh -v essay.txt    # show every check
./run.sh --gui           # see the evidence word by word, in your browser
```

The first run installs PyTorch and Transformers into `.venv`, which takes several
GB. It also downloads the models' tokenizers, but no models. After that it works
offline. **Your text never leaves your computer.**

Files and the clipboard are more reliable than pasting, because some terminals
drop invisible characters.

## Word by word

`./run.sh --gui` opens a page served only to your own computer. It colors each word by
how it scored: blue leans toward the watermark, red leans away. A chart below shows the
evidence adding up. Load the "Watermarked with a public key" example to see a clear find.

One word proves nothing. In unmarked text about as many words lean each way, so
what matters is the total. When nothing is found, the page shows the check that came closest,
which is still just chance.

## What it can and can't find

| Watermark | Found? |
|---|---|
| Hidden Unicode characters, including messages spelled with them | Yes |
| Windows' built-in AI (Phi Silica), which adds a fixed invisible sequence | Yes |
| SynthID-Text or green lists run on an open model with published default keys | Yes |
| vLLM's Gumbel watermark with the key from its documentation | Yes |
| Your own watermark, if you add its key to `watermarks.json` | Yes |
| **Claude, Gemini, ChatGPT, Copilot, Mistral, Grok, and other hosted services** | **No** |

The last row is most of the watermarked text in the world. Those services choose
words using a secret key, and without the key the pattern looks like chance. Any
site that claims to read them from pasted text is guessing from writing style.

So the two results mean:

- **Found:** strong evidence. The threshold allows about 1 false alarm in 1,000 texts.
- **Nothing found:** says almost nothing. It does **not** mean a person wrote it.

Don't use this to accuse anyone of anything.

To check for a hosted service's watermark, ask that service. Mistral's detection
API takes plain text from anyone with an API key. The others approve applicants.
[RESEARCH.md](RESEARCH.md) has the details and links.

## Test results

Sixteen essays per watermark, written by Qwen3-0.6B on a GPU, at the program's normal
threshold:

| Watermark | First 75 words | 150 words | 300 words |
|---|---|---|---|
| SynthID-Text, Google's example keys | 15/16 | 16/16 | 16/16 |
| SynthID-Text, Hugging Face documentation keys | 11/16 | 16/16 | 16/16 |
| Green list, Transformers default | 8/16 | 14/16 | 15/16 |
| Green list, TGI default | 5/16 | 12/16 | 16/16 |
| vLLM Gumbel, documentation key | 16/16 | 16/16 | 16/16 |

**False alarms: 0 of 76** unmarked texts (four 19th-century novels, a software license, a
research paper, and essays from the same model without a watermark).

These are unedited essays from one small model, so expect worse on edited, factual, or
code-heavy text. Watermarks made on a CPU, and models other than Qwen 3, are checked but
weren't tested this way.

The two SynthID-Text key sets overlap, so marked text often matches both.

## Adding a model or key

Edit `watermarks.json`. A model needs only its Hugging Face name. The text has to be
split into tokens exactly as the original model did, so the right model matters.
Don't commit private keys.

PyTorch's random numbers differ between CPUs and GPUs, so SynthID-Text and green
lists come out differently on each. With an NVIDIA GPU the program checks both.
Without one it can only check for text made on a CPU, which is rare.

## Files

- `check.py`: the command-line program
- `gui.py`, `gui.html`: the graphical version
- `hidden.py`: hidden characters
- `keyed.py`: watermarks with known keys
- `tests/test_check.py`, `tests/test_gui.py`: fast tests, `.venv/bin/python -m unittest discover tests`
- `tests/accuracy.py`: watermarks real model output, then tries to detect it

## License

[AGPL-3.0](LICENSE). The Gumbel detector in `keyed.py` is adapted from
[vLLM](https://github.com/vllm-project/vllm), which is under
[Apache-2.0](licenses/Apache-2.0.txt).
