# Can you tell if code was written by AI?

A review of the research, checked December 27, 2026. It covers source code.
[RESEARCH.md](RESEARCH.md) covers watermarks in ordinary text.

## Short answer

**Not reliably from the code alone.** The best evidence is a record of where the code came
from, such as a commit signature.

| Method | Works in the lab? | Works in the wild? | Use it for |
|---|---|---|---|
| Records: bot accounts, commit trailers | n/a | Yes, when present. Often absent, and can be removed or faked. | Showing that a tool was involved |
| Trained detectors | Yes, often above 95% | Usually not on new languages, domains, or models | A setting you can train and test on yourself |
| Watermarks | Partly | Weak on code, and removed by rewriting | Finding a known key in long, unedited output |
| Perplexity and general AI-text detectors | Mixed | Near chance | Nothing yet |
| People judging by eye | 50 to 64% right | Not tested | A hunch, never evidence |
| Invented package names | Rare | Unknown: no human baseline found | A security check, not proof of authorship |

## What the evidence says

### 1. Detectors look excellent until the data changes

- On AICD Bench, every trained detector scored **below random guessing** at telling human
  from AI code when language and domain shifted: at best 43.05 macro-F1, against 45.73 for
  random. An unseen domain hurt more than an unseen language. [1]
- On RealAIGC, built from real repositories, none of 28 methods worked across the board, and
  all did poorly on commits and pull requests. [5]
- Newer models are harder. One study got an AUC of 0.96 on GPT-3.5, but about 0.68 to 0.83
  on later models. [9]
- Two well-known detectors labeled almost everything from seven newer generators, and almost
  all human code, as AI. [8]

**The main counterexample:** the winner of SemEval-2026 Task 13 scored 0.997 on a test that
included unseen languages and domains, and its paper describes no outside training data. [2][3] So the
problem isn't impossible. But second place scored 0.824, the median was in the mid-0.50s, and
the same winner got only 0.508 at naming which model family wrote the code. Nothing found
shows how that system does on other data.

### 2. Real code is mixed, and that is harder

Most tests ask whether a whole snippet is human or AI. Real files are both. On files with
interleaved lines, the better of two detectors reached an F1 of 0.56 per line and 0.48 per
chunk. [10] The best baseline on AICD Bench's human, AI, hybrid, or adversarial task scored
61.65. [1]

### 3. Good averages hide bad accusations

CodeMirage tested ten detectors. Holding false alarms to 1%, they generally caught **less
than 30%** of AI code. [4]

Rarity makes it worse. This is arithmetic, not a study result:

| Detector catches | False alarms | Share of code that is AI | Flags that are right |
|---|---|---|---|
| 95% | 5% | 50% | 95% |
| 95% | 5% | 5% | 50% |
| 30% | 1% | 5% | 61% |

A real case: with signatures hidden, the best detector of AI agents' commits had a
respectable AUC of 0.859. But agents made only 5.9% of the commits, so just **33%** of its
flags were right. Most of its signal came from the commit message and change size, not the
code. [22]

### 4. Watermarks are weaker on code than on prose

- **Little room.** On code, a test of open-source SynthID-Text got AUROCs of 0.55 and 0.57,
  where 0.5 is chance. On prose it got 0.78 and 0.82. [21]
- **Vendors agree.** Anthropic says code generally carries less watermarking, because it often
  has to be exact, and that the mark can still appear where choices are arbitrary, such as in
  comments. [33]
- **Better schemes help.** Marking only the uncertain tokens [18], or skipping syntax tokens
  [19], improves detection. But the code has to be generated with that scheme in the first place.
- **Edits break them.** Renaming variables and adding dead code pushed detection below 50% in
  many cases. [17] Obfuscators pushed three schemes to about chance. [20]
- **Repairs are partial.** A 2026 method trained against rewriting by AI models still
  averages an AUROC of 74.2%. [16]

### 5. Records are the best evidence, but only when present

- In a hand-checked census, known bot accounts were right 100% of the time (92 of 92) and
  message signatures 90.5% in the newest data, up from 75.0% in an earlier snapshot. [23]
- Bot accounts alone found only 3.3% of the Claude Code commits that all methods found
  together. The true total is unknown. [23]
- A signature shows that an agent *touched* the code, not that it wrote every line. [23]
- A `CLAUDE.md` file shows a project is set up for the tool. In 36% of such projects, no commit
  carried a Claude signature. [23]

### 6. People can't do it well either

Untrained people did no better than guessing on ChatGPT's Python. [14] In a 2026 experiment,
126 developers were right 64.0% of the time, and recognized only 56.6% of the AI snippets. [15]

### 7. Classrooms are the best case, and still not proof

One course trained a detector on its own assignments and reported over 98% precision and
recall. [12] That fits section 1: the training and test data matched.

But a study of 29,970 student submissions found that tightly specified tasks lead people and
models to the same few solutions. Its authors say blaming an individual needs more evidence,
such as prompts, revisions, and intermediate code. [13]

### 8. Invented packages are a security problem, not a fingerprint

Five 2026 models invented 3.6 to 5.0% of the packages they named, affecting 2.2 to 3.4% of
their answers. [27] Newer releases aren't consistently better. [28] So most AI code has none. None of the studies read here measured how
often *people* name packages that don't exist, so there's no way to say how strongly one
points to AI.

## What this means for this project

These are conclusions drawn from the evidence above, not findings of any one study.

1. **Say plainly that the watermark checks are weak on code.** A miss on code means even less than
   a miss on prose.
2. **A provenance scan has the best support.** It should quote the exact commit or line, say
   "a tool was involved" instead of "AI wrote this", and never give a probability.
3. **Don't add a style classifier.** The results in sections 1 and 3 are the reason.
4. **Before publishing a detection rate for code,** report it at a fixed false alarm rate, by
   length, and on code that was reformatted or had variables renamed.

## Annotated bibliography

"Read" says how much was checked: **text** means the relevant passages or tables in the
full paper, and **abstract** means only the abstract. No paper was read cover to cover.
*Preprint* means no peer-reviewed version was confirmed.

### Detectors and benchmarks

**[1]** Orel D, Azizov D, Paul I, Wang Y, Gurevych I, Nakov P. **AICD Bench: A Challenging
Benchmark for AI-Generated Code Detection.** EACL 2026, 6913–6938.
[doi](https://doi.org/10.18653/v1/2026.eacl-long.325) · Read: text.
Two million samples, 77 models, 9 languages. The strongest evidence that detectors break when data
shifts. *Caution:* the authors attribute the below-random scores to a severe mismatch
between training and test data, so this is a deliberately hard test. An untuned Gemini model
did better (62.31) than any trained detector.

**[2]** Orel D, Azizov D, Paul I, Wang Y, Gurevych I, Nakov P. **SemEval-2026 Task 13: Detecting
Machine-Generated Code.** SemEval 2026, 3640–3658.
[doi](https://doi.org/10.18653/v1/2026.semeval-1.445) · Read: text.
A public contest with 81 teams on the human-or-AI task. Useful because it shows the whole spread
of results, not one team's best. *Caution:* the live leaderboard allowed repeated
submissions, and the organizers warn that some teams may have overfitted to it. It shares
authors with [1] and [11], so the three aren't independent.

**[3]** Wang S, Yu F, Song S, Li Y, Li X. **TeleAI at SemEval-2026 Task 13.** SemEval 2026,
263–269. [doi](https://doi.org/10.18653/v1/2026.semeval-1.38) · Read: text.
The winner: a fully fine-tuned 30B model plus ensembles. The best counterexample to "detection
can't generalize". *Caution:* self-described, tested on one contest, and costly to run.

**[4]** Guo H, Cheng S, Zhang K, Shen G, Zhang X. **CodeMirage: A Multi-Lingual Benchmark for
Detecting AI-Generated and Paraphrased Source Code.** 2025, preprint.
[arXiv:2506.11059](https://arxiv.org/abs/2506.11059) · Read: text.
Ten detectors, ten languages, ten commercial-grade models. One of the few to report results at low
false alarm rates. *Caution:* the 30% figure is the authors' summary of a chart, not a table.

**[5]** Chen W, Chen Y, Yu H, Fan G, Zhi K, Guo P, Yu J. **RealAIGC: Towards More Realistic
Evaluation of AI-Generated Code Detection in Real-World Code Repository.** ASE 2026, 1018–1030.
[doi](https://doi.org/10.1145/3832783.3834411) · Read: abstract.
More than four million functions from real pull requests by five agents. The closest test to
real use. *Caution:* the full text wasn't accessible, so exact scores aren't quoted.

**[6]** Suh H, Tafreshipour M, Li J, Bhattiprolu A, Ahmed I. **An Empirical Study on Automatically
Detecting AI-Generated Source Code: How Far Are We?** ICSE 2025.
[arXiv:2411.04299](https://arxiv.org/abs/2411.04299) · Read: text.
Finds that existing tools perform poorly and don't generalize, including a code-specific
one (GPTSniffer) outside its training data. The authors' own best model reached an F1 of 82.55.

**[7]** Pan WH, Chok MJ, Wong JLS, et al. **Assessing AI Detectors in Identifying AI-Generated Code:
Implications for Education.** ICSE-SEET 2024.
[doi](https://doi.org/10.1145/3639474.3640068) · Read: text.
Five general detectors on 5,069 coding problems. GPTZero and the GPT-2 detector hovered around 50%
accuracy. *Caution:* old tools, and only ChatGPT.

**[8]** Djire AE. **Code Detectors Have a Half-Life: Obsolescence and Metric Illusions in
LLM-Generated Code Detection.** ASE 2026, 4657–4659.
[doi](https://doi.org/10.1145/3832783.3844566) · Read: text.
Shows that 50% accuracy can hide a detector that calls everything AI. Also finds that general chat
models can beat dedicated detectors, unevenly. *Caution:* a three-page, single-author paper.

**[9]** Rahman M, Khatoonabadi S, Abdellatif A, Shihab E. **Automatic Detection of LLM-Generated
Code: A Comparative Case Study.** 2024, revised later, preprint.
[arXiv:2409.01382](https://arxiv.org/abs/2409.01382) · Read: text.
Four models on Python functions and classes. The share of comments was the only clue that
helped across all of them, and its strength varied a lot. *Caution:* one language, and the arXiv
abstract gives the upper AUC as 0.80 where the paper's text says 0.83.

**[10]** Patterson L, Wang L, Faulkner A. **HybridCodeAuthorship: A Benchmark Dataset for Line-Level
Code Authorship Detection.** LREC 2026, 1520–1532.
[doi](https://doi.org/10.63317/4edsbxrqe8na) · Read: text.
Python files that mix human and AI lines. *Caution:* the mixing is simulated, and only two
detectors were tested.

**[11]** Orel D, Paul I, Gurevych I, Nakov P. **Droid: A Resource Suite for AI-Generated Code
Detection.** EMNLP 2025. [doi](https://doi.org/10.18653/v1/2025.emnlp-main.1593) · Read: text.
Over a million samples from 43 models. Detectors are easily fooled by code made to look human, but
training on some of it helps a lot. GPTZero caught only 10% of those samples. *Caution:* the
authors' own detector scores 99% on their own data, the pattern section 1 warns about.

### Education and human judgment

**[12]** Ramachandra A, Chaudhary S, Tran J, Desai R, Pang A, Salloum M. **Detecting AI-Generated Code
in Introductory Programming Courses.** SIGCSE TS 2026, 894–900.
[doi](https://doi.org/10.1145/3770762.3772522) · Read: abstract.
The best case for detectors: thousands of C++ submissions from similar assignments. *Caution:*
the AI samples were made by the authors, so real student use may look different.

**[13]** Ye R, Fan J, Zavaleta Bernuy A, Karnalim O, Denny P, Leinonen J, Liut M. **Correctness,
Convergence, and AI-Generated Code Detection.** Koli Calling 2026.
[doi](https://doi.org/10.1145/3856208.3856226) · Read: text.
Compares submissions from 2021, 2023, and 2025 with 90,000 AI solutions. Matches rose over time,
which supports tracking a class but not accusing a student.

**[14]** Oedingen M, Engelhardt RC, Denz R, Hammer M, Konen W. **ChatGPT Code Detection: Techniques
for Uncovering the Source of Code.** *AI* 5(3):1066–1094, 2024.
[doi](https://doi.org/10.3390/ai5030053) · Read: text.
Models reached 98% accuracy, while people were at chance. *Caution:* people judged only 20
snippets each, and the code came from ChatGPT alone.

**[15]** Chopra S. **Not Worth the Effort: Generative AI and Effort Opacity in Collaborative Work.**
2026, preprint. [arXiv:2612.00544](https://arxiv.org/abs/2612.00544) · Read: text.
A preregistered experiment. Its main subject is how reviewers treat AI-assisted work, so
detection is a side result.

### Watermarks in code

**[16]** Zhang H, Li X, Wu H, Xia Z, Zhang X. **RoCoMark: Robust Code Watermarking Against LLM-Based
Functionality-Preserving Rewriting Attacks.** 2026, preprint.
[arXiv:2611.11399](https://arxiv.org/abs/2611.11399) · Read: abstract.
Trains a watermark against AI rewriting. A sign of how hard the problem still is.

**[17]** Suresh T, Ugare S, Singh G, Misailovic S. **Is the Watermarking of LLM-Generated Code Robust?**
2024, preprint. [arXiv:2403.17983](https://arxiv.org/abs/2403.17983) · Read: text.
Simple edits that keep the program working erase the mark. *Caution:* Python only, and earlier schemes.

**[18]** Lee T, Hong S, Ahn J, et al. **Who Wrote this Code? Watermarking for Code Generation.**
ACL 2024, 4890–4911. [doi](https://doi.org/10.18653/v1/2024.acl-long.268) · Read: text.
Introduces SWEET, which marks only uncertain tokens. On HumanEval, at a similar cost in quality,
AUROC rose from 0.822 to 0.943. *Caution:* detection needs a language model to measure
uncertainty.

**[19]** Kim J, Park S, Han YS. **Marking Code Without Breaking It.** Findings of EACL 2026.
[arXiv:2502.18851](https://arxiv.org/abs/2502.18851) · Read: text.
Finds that syntax tokens are often the most uncertain, so SWEET's approach can break code.
STONE skips syntax instead.

**[20]** Zhang G, Li M, Bagdasarian E, Ma S, Zhai J. **Disappearing Ink: Obfuscation Breaks N-gram Code
Watermarks in Theory and Practice.** Findings of EMNLP 2026.
[arXiv:2507.05512](https://arxiv.org/abs/2507.05512) · Read: text.
A proof plus experiments on three schemes. *Caution:* the proof relies on an assumption the
authors support with experiments. Obfuscated code also looks obfuscated.

**[21]** Nemecek A, Chaudhary V, Ayday E. **Watermarks Without Verification: AI Text Watermarking After
the EU AI Act.** 2026, preprint. [arXiv:2609.09604](https://arxiv.org/abs/2609.09604) · Read: text.
The most relevant paper for this project, since SynthID-Text is one of the schemes it checks.
*Caution:* two open models and 364 coding problems, not any company's live system.

See also Li B et al., **Efficient and Universal Watermarking for LLM-Generated Code Detection**, *IEEE
TSE* 52(10):3198–3213, 2026 ([doi](https://doi.org/10.1109/TSE.2026.3710556)). It rewrites finished code
in set patterns instead of steering the model, and reports over 97% accuracy by its own tests.

### Records and prevalence

**[22]** Horikawa K, Li H, Kashiwa Y, et al. **Agent or Human? Detecting Commits by AI Coding Agents in
the Absence of Authorship Signatures.** 2026, preprint.
[arXiv:2610.36229](https://arxiv.org/abs/2610.36229) · Read: text.
Nearly 8 million commits from 1,226 repositories. Rare in reporting results at the true share of AI
commits. *Caution:* some "human" commits may be unlabeled AI, which would make the detector look worse
than it is.

**[23]** Khosravani A, Mockus A. **Detecting AI Coding Agents in Open Source: A Validated Multi-Method
Census of 180 Million Repositories.** 2026, preprint.
[arXiv:2606.24429](https://arxiv.org/abs/2606.24429) · Read: text.
A tested list of the traces that agents leave, and the best starting point for a provenance scan.
*Caution:* precision comes from 495 hand labels, so each rate has a margin of error.

**[24]** Robbes R, Matricon T, Degueule T, Hora A, Zacchiroli S. **Agentic Much? Adoption of Coding Agents
on GitHub.** *ACM TOSEM* 35(11), 2026. [doi](https://doi.org/10.1145/3822180) · Read: abstract.
Estimates that 22 to 29% of 128,018 projects had adopted coding agents by February 2026, using the
traces they leave.

**[25]** Ghaleb TA. **Fingerprinting AI Coding Agents on GitHub.** MSR 2026, 822–826.
[doi](https://doi.org/10.1145/3793302.3793582) · Read: text.
Tells five agents apart with an F1 of 97.2%. *Caution:* every pull request in it was from an
agent. It answers "which agent?", not "agent or human?".

**[26]** Daniotti S, Wachs J, Feng X, Neffke F. **Who Is Using AI to Code? Global Diffusion and Impact of
Generative AI.** *Science* 391(6787):831–835, 2026.
[doi](https://doi.org/10.1126/science.adz9311) · Read: text, in the preprint.
Estimates that AI writes 29% of Python functions in the US. A good use of an imperfect detector:
known error rates can be corrected for in a total, but not for one file.

### Invented packages

**[27]** Churilov A. **The Range Shrinks, the Threat Remains.** 2026, preprint.
[arXiv:2605.17062](https://arxiv.org/abs/2605.17062) · Read: text.
A preregistered check against live PyPI and npm. *Caution:* some apparent inventions were real
imports whose package has a different name, a trap for any tool that checks this.

**[28]** Yang R, Nikiforakis N. **Newer Models, Same Mistakes.** 2026, preprint.
[arXiv:2612.29676](https://arxiv.org/abs/2612.29676) · Read: abstract.
Tests 25 releases from six model families with the same prompts.

**[29]** Spracklen J, Wijewickrama R, Sakib AHMN, Maiti A, Viswanath B, Jadliwala M. **We Have a Package
for You!** USENIX Security 2025. [arXiv:2406.10279](https://arxiv.org/abs/2406.10279) · Read: abstract.
The original large study: at least 5.2% for commercial models and 21.7% for open ones. [27] finds that
gap has since closed.

### Methods that need no training

**[30]** Ye T, Du Y, Ma T, et al. **Uncovering LLM-Generated Code: A Zero-Shot Synthetic Code Detector via
Code Rewriting.** AAAI 2025, 968–976. [doi](https://doi.org/10.1609/aaai.v39i1.32082) · Read: abstract.
Asks a model to rewrite the code. AI code changes less.

**[31]** Yao X, Mao Z, Wang Q. **CodeRipple: Wavelet-Based Detection of LLM-Generated Code.** ACL 2026,
38351–38364. [doi](https://doi.org/10.18653/v1/2026.acl-long.1777) · Read: text.
Looks at the pattern of surprise from token to token instead of the average, because averages overlap
on code. *Caution:* needs a stand-in model and may weaken if it resembles the real one.

**[32]** Xu Z, Sheng VS. **Detecting AI-Generated Code Assignments Using Perplexity of Large Language
Models.** AAAI 2024, 23155–23162. [doi](https://doi.org/10.1609/aaai.v38i21.30361) · Read: abstract.
Raised AUC from 0.56 to 0.87, on the now old text-davinci-003. [5] later found perplexity methods nearly
useless in realistic settings.

### Company statement

**[33]** Anthropic. **How Claude's text watermark works.** 2026.
[link](https://www.anthropic.com/news/claude-text-watermark) · Read: excerpts.
A company describing its own product. Outsiders can't check it [21].

## Limits of this review

- Google Scholar refused automated access (error 403). The searches used OpenAlex, arXiv, and a
  general web search, so some papers will be missing. No systematic review of this exact topic turned up.
- About a third of the papers here are preprints without a confirmed peer-reviewed version.
- Most benchmarks use short Python, Java, and C++ snippets. Large, edited, real-world code is
  the least studied.
- No study was found on whether code detectors are biased against non-native English speakers. For
  prose, the evidence is mixed.
- Models change quickly, so detection rates from 2024 and 2025 may not hold today.
