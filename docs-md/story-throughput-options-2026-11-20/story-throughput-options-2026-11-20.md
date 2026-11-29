# Cydonia throughput choices — 2026-11-20

## Verified baseline

Read-only commands: `ollama --version`, `ollama ps`, `ollama show cydonia-local:latest`, `ollama show cydonia-local:latest --modelfile`, `ollama list`, and `sysctl -n machdep.cpu.brand_string hw.memsize`.

- Apple M3 Ultra; 274877906944 bytes unified memory (256 GiB).
- Ollama 0.40.11.
- Current writer: Cydonia 24B v4.3, 23.6B parameters, Q6_K GGUF. Its configured context limit is 32768; the base model supports more. A configured limit is not the current prompt length.
- `ollama ps` reported 100% GPU, llamacpp runner, 24 GB runtime allocation for the writer.
- Qwen3:8b, the steering helper, was also loaded: 100% GPU, 40960 context, 11 GB runtime allocation. Residency alone does not prove simultaneous execution or contention.
- `ollama list` also showed gpt-oss:120b, qwen3-coder:30b, and qwen3:4b. No new model was installed or loaded for this research.

No tok/s baseline or improvement has been measured. Existing Spaceship response durations do not establish decode throughput without output-token counts and generation durations.

## Choices

| Choice | Evidence and expected mechanism | Tradeoff |
| --- | --- | --- |
| Cydonia Q5_K_M | Same model, 16.76 GB versus current Q6_K at 19.35 GB. Less weight traffic may help bandwidth-bound decode. | Lower weight precision; story quality must be compared. |
| Cydonia Q4_K_M | Same model, 14.33 GB. More aggressive reduction in weight size. | Larger precision change; no guaranteed speed multiplier or prose-quality preservation. |
| MLX runtime | Apple-native alternative. Ollama 0.40 already supports MLX for selected architectures, but this Cydonia GGUF is running llamacpp. Standalone MLX-LM is another route for compatible weights. | Exact Cydonia support, format and server integration must be checked. MLX is not automatically faster. |
| Separate writing from steering work | If Qwen and the writer execute together, they can compete for GPU resources. Writer priority, cancelling stale analysis, or a smaller helper are candidates. | Can reduce interaction delays; no writer tok/s gain if the helper is idle already. |
| Reduce actual prompt/context work | Preserve canon and relevant scene history while avoiding unnecessary input. Check existing Flash Attention behavior and consider KV-cache precision separately. | Prompt caching and keeping models warm mainly improve first-token latency. Removing story context can harm continuity. |
| Change the writer | Already-installed gpt-oss:120b has 117B total but 5.1B active parameters per token. It is a plausible MoE comparison despite its larger total size. | Different writing behavior, required Harmony template, and reasoning overhead. Story quality and visible prose throughput are untested. Not a drop-in Spaceship switch. |
| Speculative decoding | llama.cpp supports draft-model and draftless n-gram approaches. Accepted draft blocks can reduce sequential target-model steps. | No compatible Cydonia draft was established. EAGLE-style drafts are target-specific; arbitrary Qwen drafts must not be assumed compatible. N-gram benefits depend on repetition. |

## Important distinctions

- Weight quantization does not quantize the KV cache. These are separate controls.
- The current Ollama FAQ says Flash Attention is automatic when the backend and devices support it. Do not assume it is disabled.
- Ollama documents q8_0 KV cache as approximately half the memory of f16, with a precision tradeoff. This does not promise faster decode on this machine; it is a global setting.
- Reducing only the maximum context allocation is not the same as shortening actual input or reducing per-token attention work.
- More parallel requests can improve aggregate throughput without improving one story stream's speed.
- More RAM, larger output limits, different sampling temperature, and longer keep-alive are not direct remedies for single-stream decode speed here.
- A remote GPU or hosted API is a separate cost/privacy choice and is outside the current local-only operating decision.

## Recommendation

Keep Cydonia as the first controlled comparison. Benchmark current Q6_K against Q4_K_M on the same representative story prompt; use Q5_K_M if the quality tradeoff is preferable. Preserve the Q6 model as rollback. Compare MLX only with exact version and format compatibility established. Include gpt-oss:120b as an optional zero-download writer-quality comparison, not an assumed replacement.

Measure prompt evaluation, time to first token, decode tok/s, and time to complete usable prose separately. Use realistic short and longer chapter contexts, first with no helper work and then with normal Spaceship steering. Ollama exposes `eval_count` and `eval_duration`; decode tok/s is `eval_count * 1e9 / eval_duration`. Keep reasoning tokens separate from delivered prose when comparing reasoning models.

Do not import throughput numbers from another chip, model, quantization, or context length. Compare actual writing samples as well as speed.

## Primary sources

1. Same-model quantized file sizes: https://huggingface.co/bartowski/TheDrummer_Cydonia-24B-v4.3-GGUF
2. Ollama GPU residency, concurrency, Flash Attention, KV precision, and keep-alive: https://docs.ollama.com/faq
3. Ollama 0.40 MLX support for selected architectures: https://github.com/ollama/ollama/releases/tag/v0.40.0
4. MLX-LM generation, streaming, and conversion: https://github.com/ml-explore/mlx-lm
5. Speculative decoding and target-specific drafts: https://github.com/ggml-org/llama.cpp/blob/master/docs/speculative.md
6. gpt-oss architecture, reasoning, and template requirements: https://huggingface.co/openai/gpt-oss-120b
7. Ollama timing fields: https://docs.ollama.com/api/generate

## Research limits

qmd queries in docs and multi-agent-reports used intent, lex, vec, hyde and minimum score 0.5; both returned no hits. Current primary sources supplied the fallback. Unverified numerical speed and perplexity estimates from an intermediate research report were excluded.

No application code, inference settings, weights, or running services changed. No inference benchmark, model download, build, lint, or test run occurred. This is a choices assessment, not a measured optimization result.