# LLM text watermarks: who uses them, and who can detect them

Checked December 27, 2026. "Nothing found" means the documentation doesn't say. It
doesn't mean "no".

## Summary

1. Most big hosted chatbots now watermark text, largely because of the EU AI Act.
2. These watermarks are patterns in word choice, not hidden characters. Only
   someone with the secret key can check for them reliably.
3. Self-hosted models aren't watermarked unless whoever runs them turns it on.
4. Paraphrasing removes these watermarks, and short or factual text barely carries
   them. A missing watermark proves nothing.

## Hosted services

| Service | Is text watermarked? | Who can check it? |
|---|---|---|
| Claude | Yes, always, in every product. A version of SynthID-Text. Older models may miss it if sampling settings are changed. [1][2] | Approved organizations |
| ChatGPT, Codex | In the EU, by default. OpenAI's own textGrain. [3] | Approved applicants |
| OpenAI API | Optional, off by default [3] | Approved applicants |
| Gemini app | Yes. SynthID-Text. [4] | No public text checker found |
| Gemini API | Unclear. Official docs don't say; [forum answers](https://discuss.ai.google.dev/t/does-gemini-api-text-output-carry-synthid-watermarking-gemini-2-5-flash-lite-gemini-3-1-flash-lite-eu-ai-act-art-50-2/177241) contradict each other. | No public text checker found |
| Microsoft 365 Copilot | Yes, in chat and Office documents [5] | Verified expert users [6] |
| Azure OpenAI | Optional, off by default [7] | Verified expert users [6] |
| Windows built-in AI | Yes: the invisible characters `U+200B U+034F U+2060 U+200B`, in some responses [8] | **Anyone. This program does.** |
| Mistral Vibe | Yes, always, except Vibe CLI [9] | **Anyone with an API key** |
| Mistral API | Optional, off by default [9] | **Anyone with an API key** |
| Grok API | Optional, off by default. SynthID-Text. [10] | Approved applicants |
| Cohere | Only in EU-hosted vaults [11] | By request |
| Perplexity | Yes. It relies on the model's maker, or adds its own to open models. [12] | Approved applicants |
| Amazon Bedrock | Depends on the model: Claude always, OpenAI and Grok optional [13]. For Amazon's own text models, nothing found. | Depends on the model |
| Meta AI, Apple, IBM Granite, NVIDIA Nemotron | Nothing found for text | |

### Chinese services

China's [labeling rules](https://www.cac.gov.cn/2025-03/14/c_1743654684782215.htm)
(in force since September 1, 2025) require a visible label and a tag in the
*file's metadata*. A watermark in the content is encouraged, not required.
Metadata doesn't survive copying and pasting, so there is nothing to detect in
pasted text.

The published terms for Qwen, DeepSeek, Kimi, GLM, MiniMax, Baidu, Tencent, and
Doubao describe labels and metadata. None of the pages checked describes a
statistical watermark in text. GLM's terms mention "digital watermarks" without
saying whether that includes text.

### Why this happened

The EU's [Code of Practice](https://digital-strategy.ec.europa.eu/en/policies/code-practice-ai-generated-content)
says signatories must watermark free-form text over 200 tokens (roughly 150
words). The AI Act's marking duty began August 2, 2026, and reached older systems on
December 2. Signatories also promised to make their detectors work together
by **February 2, 2027**, so checking may get easier soon. The code lets them limit
text detection to verified experts for a time.

## Self-hosted models

**A watermark is added by the software that runs a model, not normally by the model
file.** No evidence turned up that Qwen, Llama, Gemma, Mistral, or gpt-oss weights
carry one, though researchers have shown that it's possible.

| Software | Text watermark |
|---|---|
| llama.cpp, Ollama, KoboldCpp, ExLlama, TabbyAPI, MLX | None found in the source code. A SynthID sampler for llama.cpp has been [proposed](https://github.com/ggml-org/llama.cpp/pull/28350) but not merged. |
| LM Studio | Nothing found in its docs. The app is closed source. |
| [vLLM](https://docs.vllm.ai/en/latest/features/watermarking/) | Optional, off by default. No default key; the docs' example uses 42. |
| [SGLang](https://github.com/sgl-project/sglang/blob/main/docs/docs/advanced_features/text_watermarking.mdx) | Optional, off by default. No default key. |
| [TensorRT-LLM](https://github.com/NVIDIA/TensorRT-LLM/blob/main/docs/source/features/watermarking.md) | Optional, off by default. No default key. |
| [Transformers](https://github.com/huggingface/transformers/blob/main/src/transformers/generation/configuration_utils.py) | Optional, off by default. Green lists have a public default key. |
| [TGI](https://github.com/huggingface/text-generation-inference/blob/main/server/text_generation_server/utils/watermark.py) | Optional, off by default. The key is a public constant. |

## How the watermarks work

A model often has several good choices for the next word. A watermark uses a secret
key and the previous few words to break those near-ties. Each choice looks random,
but someone with the key can count how often the text agrees with it.

- **Green lists** (Kirchenbauer et al., 2023) [14]: the key picks a "green" part of the
  vocabulary at each step, and green words get a boost.
- **SynthID-Text** (Dathathri et al., *Nature*, 2024) [15]: candidate words compete in a
  keyed tournament. Used in some form by Google, Anthropic, and xAI.
- **Gumbel** (vLLM, TextSeal) and **textGrain** (OpenAI): the key replaces the random
  numbers used for sampling.

## What the research says

**Length matters most.** OpenAI reports finding textGrain in about 80% of 200-token
passages and 95% of 400-token ones, at 1% false alarms, and less for math [3]. An
independent test of SynthID-Text got only 39% and 59% on prose from Gemma 2, and
close to chance on code [16].

**Paraphrasing defeats it.**
- In one 2026 study, paraphrasing removed 98 to 100% of detectable marks from three
  methods. Its SynthID setup also flagged 5.4% of paraphrased *human* text. [17]
- OpenAI reports that swapping 25% of words for synonyms cut detection from about 92%
  to 17% [3].
- An earlier study was more hopeful: marks survived human paraphrasing given about 800
  tokens [18].
- A theoretical result says that, under reasonable assumptions, no watermark can
  resist a determined attacker [19].

**Marks can be faked.** Researchers copied some watermarks onto other text for under
$50 in queries [20]. So a detected mark isn't absolute proof either.

**Detecting without the key** is an active field, but it doesn't solve pasted text:
- Asking a model thousands of crafted questions can reveal *whether the model* is
  watermarked [21]. Two late-2026 audits of commercial models found this unreliable:
  one had an inconclusive result on Claude [22], and the other got results on Claude
  that contradicted Anthropic's announced rollout [23].
- With about 150 marked samples from one source, plus unmarked text from the same model,
  a histogram can reveal Hugging Face's version of SynthID-Text [24]. That needs the
  model's tokenizer and wasn't tried on any commercial service.

**Hidden characters mostly aren't watermarks.** Reports of narrow no-break spaces
(U+202F) in ChatGPT output are real, but OpenAI doesn't describe them as a watermark.
Word processors and French typography use the same character, so this program only
notes them.

## Experiment: a real secret-key watermark

`samples/chatbot.txt` was written by a commercial chatbot whose maker says all of its
output is watermarked. `samples/austen.txt` is from *Pride and Prejudice* (1813).

| Sample | Truth | This program |
|---|---|---|
| chatbot.txt | Watermarked, secret key | Nothing found: **a miss, as expected** |
| austen.txt | Not watermarked | Nothing found: correct |

The histogram method [24] was also tried on about 210,000 words from that chatbot
family. Half was used as the reference, and the other half was compared with four
19th-century novels. A score of 0.5 is chance and 1.0 is perfect. The control replaces
the watermark's hash with a meaningless one, so a real watermark should beat it.

Phrases that appear word for word in the reference are left out of these scores.

| Text | Score | Control |
|---|---|---|
| Qwen 3, marked here with secret keys | **0.998** | 0.57 |
| The chatbot, with each of 13 tokenizers | 0.44 to 0.54 | 0.47 to 0.53 |

So the method works on a known watermark but shows no clear sign of the chatbot's.
The likely reason is that its tokenizer and exact scheme aren't public. This isn't
evidence that the watermark is missing.

There's a trap here: a detector trained to separate a chatbot from old novels can
score well just by learning *style*. That's why the control matters.

## Not checked

- Google Scholar blocks automated searches. OpenAlex, Semantic Scholar (partly, because of
  rate limits), and arXiv were used instead.
- The consumer terms for Tencent's Yuanbao and Baidu's ERNIE, and the Llama model
  cards, weren't read.
- textGrain's code is public but isn't included here, because OpenAI's keys aren't.

## Sources

1. Anthropic, [How Claude's text watermark works](https://www.anthropic.com/news/claude-text-watermark)
2. Anthropic, [How Claude marks AI-generated content](https://support.claude.com/en/articles/16266773-how-claude-marks-ai-generated-content)
3. OpenAI, [EU text provenance](https://openai.com/index/eu-text-provenance/); [textGrain code](https://github.com/openai/textgrain)
4. Google DeepMind, [SynthID](https://deepmind.google/models/synthid/)
5. Microsoft, [Content provenance in Copilot](https://learn.microsoft.com/en-us/copilot/manage/content-provenance-ai-generated)
6. Microsoft, [Provenance disclosure](https://learn.microsoft.com/en-us/azure/foundry/responsible-ai/content-safety/provenance-disclosure)
7. Microsoft, [Enable text watermarking](https://learn.microsoft.com/en-us/azure/foundry/responsible-ai/content-safety/enable-text-watermarking-gpt-models)
8. Microsoft, [Watermarking in Windows AI text APIs](https://learn.microsoft.com/en-us/windows/ai/apis/text-watermarking)
9. Mistral, [Output marking and detection](https://docs.mistral.ai/resources/ai-act-output-marking)
10. xAI, [Watermarking](https://docs.x.ai/developers/advanced-api-usage/watermarking)
11. Cohere, [Text watermarking](https://docs.cohere.com/docs/model-vault/text-watermarking)
12. Perplexity, [AI content marking](https://www.perplexity.ai/hub/legal/ai-content-marking-detection)
13. Amazon, [Bedrock watermarking](https://docs.aws.amazon.com/bedrock/latest/userguide/watermarking.html)
14. Kirchenbauer et al. 2023, [A Watermark for Large Language Models](https://arxiv.org/abs/2301.10226)
15. Dathathri et al. 2024, [Scalable watermarking for identifying LLM outputs](https://www.nature.com/articles/s41586-024-08025-4)
16. 2026, [Watermarks Without Verification](https://arxiv.org/abs/2609.09604)
17. 2026, [AI Watermark Evidence Fails Forensic Readiness](https://arxiv.org/abs/2607.16010)
18. Kirchenbauer et al. 2023, [On the Reliability of Watermarks](https://arxiv.org/abs/2306.04634)
19. 2023, [Watermarks in the Sand](https://arxiv.org/abs/2311.04378)
20. 2024, [Watermark Stealing in Large Language Models](https://arxiv.org/abs/2402.19361)
21. 2024, [Black-Box Detection of Language Model Watermarks](https://arxiv.org/abs/2405.20777)
22. Desyatirikov 2026, [Watermark Claims Under Test](https://arxiv.org/abs/2611.29018)
23. Huang 2026, [Signals and Limits of Black-Box Text Watermark Detection](https://arxiv.org/abs/2612.35509)
24. Liu and Wu 2026, [Keyless Detection and Effective-Key Recovery](https://arxiv.org/abs/2612.40475)
