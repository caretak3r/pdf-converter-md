# GS3 fiction-model search — 2026-11-18

## Scope

Rohit rejected the current story direction. This report identifies models for a first-chapter comparison. It does not select or approve a replacement story.

Model research comes first. No weights, runtime changes, remote generation, Spaceship setup, or game integration occurred.

## Verified environment

`/usr/sbin/sysctl -n hw.model hw.memsize machdep.cpu.brand_string` returned Mac15,14, 274877906944 bytes, and Apple M3 Ultra. This is 256 GiB unified memory.

`ollama list` returned: `Error: could not connect to ollama server, run 'ollama serve' to start it`. The server was not started.

The existing Cydonia weight file remains at `/Users/rohit/Documents/models/TheDrummer_Cydonia-24B-v4.3-Q6_K.gguf`. The recorded configuration selects `cydonia-local`.

The local qmd search returned no results at minimum score 0.5 in `multi-agent-reports` and `scrapes`. Both searches used intent, lex, vec, and hyde. Current primary sources supplied the web fallback.

## Local candidates

Sizes use decimal GB. They describe weight downloads, not total runtime memory or measured performance.

| Candidate | Verified weight option | Reason to compare | Evidence limit |
|---|---:|---|---|
| Qwen/Qwen3-235B-A22B-Instruct-2507 | Q4_K_M: 142.15 GB | Official card reports creative-writing and WritingBench results. It supports non-thinking output. | Scores are developer-reported. No GS3 result or local latency measurement. |
| anthracite-org/magnum-v4-72b | Q6_K: 64.35 GB | Explicit prose fine-tune on Qwen2.5-72B-Instruct, with published writing datasets. | Its Claude-like prose goal is not proof of Claude-level quality. No independent chapter result verified. |
| TheDrummer/Behemoth-128B-v3 | Q6_K: 107.80 GB | A larger Mistral-family challenger to the existing Cydonia baseline. | The primary card says WIP. Fiction quality and installed-runtime compatibility remain untested. |
| Existing Cydonia 24B v4.3 | Existing Q6_K: 19.35 GB | Control for the comparison. No new download. | The rejected story does not isolate model quality from the imposed plot. |

All three new candidates declare Apache 2.0 in their primary cards. License declarations do not grant rights to Golden Sun content.

### Qwen details

The official card specifies 235B total parameters and 22B active parameters. The total parameter count determines resident weight requirements.

The card reports Creative Writing v3 at 87.5 and WritingBench at 85.2. These are not independent leaderboard Elo values.

The official sampling recommendation is temperature 0.7, top-p 0.8, top-k 20, and min-p 0. The card identifies the model as non-thinking only.

The Unsloth repository lists three Q4_K_M shards. Their combined size is 142154074880 bytes, or 132.39 GiB.

Its four Q5_K_M shards total 166814157632 bytes, or 155.36 GiB. Q4_K_M is the smaller MVP download.

[INFERENCE] Both quantizations leave room for a bounded first-chapter context on a 256 GiB machine. This does not prove Metal allocation, runtime compatibility, or latency.

Sources:
- [Official model card](https://huggingface.co/Qwen/Qwen3-235B-A22B-Instruct-2507)
- [Quantized model repository](https://huggingface.co/unsloth/Qwen3-235B-A22B-Instruct-2507-GGUF)
- [Repository file inventory](https://huggingface.co/api/models/unsloth/Qwen3-235B-A22B-Instruct-2507-GGUF/tree/main?recursive=true&limit=1000)

### Magnum details

The primary card identifies Qwen2.5-72B-Instruct as the base. It lists full-parameter training, writing datasets, a 32768-token training sequence, and the ChatML template.

The quantizer lists Q6_K at 64.35 GB and Q4_K_M at 47.42 GB. Q6_K is a practical high-quality comparison option for this machine.

Sources:
- [Official model card](https://huggingface.co/anthracite-org/magnum-v4-72b)
- [Quantized model card and sizes](https://huggingface.co/bartowski/magnum-v4-72b-GGUF)

### Behemoth details

The primary card identifies Mistral-Medium-3.5-128B as the base. It specifies Mistral v7 Tekken without reasoning. The card remains WIP.

The quantizer reports 125B parameters despite the 128B model name. It lists Q6_K at 107.80 GB and Q4_K_M at 78.41 GB.

The quantizer used llama.cpp b10472 and warns about recent architecture support. The installed runtime was not checked for this model.

Sources:
- [Official model card](https://huggingface.co/TheDrummer/Behemoth-128B-v3)
- [Quantized model card and sizes](https://huggingface.co/bartowski/TheDrummer_Behemoth-128B-v3-GGUF)

## Smaller alternative and benchmark limits

The [Gemma 4 31B primary card](https://huggingface.co/google/gemma-4-31B-it) reports 30.7B parameters and Apache 2.0.

Gemma is a smaller comparison option, not a verified fiction upgrade. This research did not independently recover its reported creative leaderboard score.

The [EQ-Bench v3 repository](https://github.com/EQ-bench/creative-writing-bench) describes 32 prompts across three iterations, rubric scores, and pairwise ratings.

Its current documentation recommends Sonnet 4.6 as judge. It truncates pairwise samples to 4000 characters and compares both presentation orders.

This method does not measure a complete Golden Sun chapter. The repository also warns about judge taste and states that it is not a roleplay evaluation.

The [primary leaderboard](https://eqbench.com/creative_writing.html) returned no model rows through the static reader. No secondary Elo claim is promoted to verified evidence.

No hosted model is recommended solely because it serves as the benchmark judge. That role does not establish superior fiction generation.

## Candidates not selected from this evidence

- Llama 3.3 70B: no exact-model fiction benchmark verified. A Llama 3.1 score cannot establish its quality.
- Palmyra-Creative: 122B, custom non-commercial license, and no results in its evaluation section. Its examples emphasize enterprise ideation.
- Older Behemoth versions: distinct weights and license terms. Their reviews do not establish v3 quality.
- Hemmingway: detector avoidance does not establish narrative quality.

[Palmyra primary card](https://huggingface.co/Writer/Palmyra-Creative)

## Important prompt constraint

The existing prompt at `/Users/rohit/Documents/games/goldensun2-dump/assets/golden-sun-3/prompts/06-screenplay.txt` requires the Common Ground plot as a causal contract.

It also requires specific opening choices and later payoffs. A new model under that prompt must reproduce the rejected direction.

A clean comparison needs confirmed canon and a fresh creative brief. It must not treat the rejected outline as canon.

## First-chapter comparison recommendation

Start with Qwen3-235B-A22B-Instruct-2507 and Magnum v4 72B against the existing Cydonia control. Keep Behemoth v3 as an exploratory fourth candidate.

Use the same canon excerpts, creative brief, complete-chapter requirement, and length budget. Use each model's correct template and documented sampling guidance.

Keep the model identities hidden until Rohit compares the chapters. Judge the hook, character voices, adventure, cause and effect, and desire to continue.

Check continuity separately from taste. Preserve raw outputs before any critic or rewrite step. A single chapter selects a candidate, not a campaign-wide winner.

For live comparison, preserve real streamed output and observed timing. Individual memory fit does not prove safe simultaneous loading of all candidates.

No speed, concurrent-generation, or story-quality result is claimed by this research.

## Verification and limits

Primary model cards and quantizer inventories support the listed identities, templates, license declarations, and sizes. A Python arithmetic check confirmed both Qwen shard totals.

No application code changed. No build, lint, or test suite ran because this phase changed research notes only.

The existing story, model configuration, model weights, ROM, and Alchemy sources remain unchanged.