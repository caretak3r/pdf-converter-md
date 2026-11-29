# Cydonia Q6 versus Q4 — measured results

Date: 2026-11-20. Hardware: Apple M3 Ultra, 80 GPU cores, 256 GiB unified memory. Ollama 0.40.11, llama.cpp runner. Both writers and Qwen3:8b were fully GPU-resident. The recorded system had no swap allocation or thermal/performance warning.

## Throughput

Median generated tokens per second, using Ollama's actual output-token count divided by its generation duration:

| Condition | Q6_K | Q4_K_M | Q4 gain |
| --- | ---: | ---: | ---: |
| Writer only | 33.25 | 42.20 | 26.94% |
| Writer plus active steering | 27.90 | 34.20 | 22.57% |

Each cell contains 10 measured runs after 3 warmups per condition. There were 40 measured writer runs and 12 warmup writer runs. All paired speed gains were positive: 26.03–28.09% without steering and 22.19–24.25% with steering.

The active-steering condition issued one real Spaceship relevance request and one real realization request concurrently with the writer. This is a defined workload, not a measurement of every possible browser gesture or its natural request frequency.

## Controls and limits

- Both quants use Cydonia 24B v4.3, 23.6B parameters, the same effective embedded Mistral chat template, system text, sampling parameters, and 32768 maximum context.
- The script captured actual requests by running the app's existing writer and helper modules against the real local service. No helper outputs were mocked. Measurements replayed the captured messages and settings through native Ollama chat so backend timing counters were available.
- Each writer input had exactly 451 tokens, including the app's mandatory canon and default direction. This is a short opening-context benchmark, not a long-chapter result.
- The writer output cap was 256 tokens. Q6 naturally stopped at 250–256 tokens; Q4 produced 256 in every measured run. No early-stop results were discarded. Decode rates use actual counts; wall times must not be described as identical-length completion times.
- Model order and steering-condition order alternated. Seeds were paired between quants and conditions. All models were preloaded, and prompts were warm. Native first-content latency is not the browser's first displayed word or a cold-start measurement.
- The script retains empirical p95/p99 values, but 10 samples do not establish production tail latency.
- Weight quantization intentionally changes floating-point behavior and generated prose. This is not an isomorphic-output optimization.

## Prose check

Separate full-budget samples used the same request, seed 2026, and 2000-token limit:

- /Users/rohit/Documents/games/goldensun2-dump/assets/generation/spaceship/benchmark-2026-11-20/quality-q6.txt
- /Users/rohit/Documents/games/goldensun2-dump/assets/generation/spaceship/benchmark-2026-11-20/quality-q4.txt

Neither sample clears story approval. Q6 invents earlier Wise One statements about other worlds and a two-world merger. Q4 invents prior cult remnants and calls Garet Isaac's former rival. One sample per quant cannot establish whether quantization preserves writing quality. It also cannot attribute existing Cydonia canon problems to Q4.

Perfectionist view: one short context and one prose sample per quant are insufficient for a campaign-wide quality decision. Pragmatist view: the controlled repetitions show a consistent local speed gain and justify keeping Q4 available as a candidate.

## Delivered state

- Existing live writer remains cydonia-local:latest, Q6_K. Its model ID remains 571f0d41f4dd. The app, browser draft, old stories, ROM and Alchemy sources were not changed.
- The separate benchmark model cydonia-q4-benchmark:latest is available. Its Q4 weights passed exact size and SHA-256 checks against Hugging Face LFS metadata.
- No Q5, MLX, alternate writer or speculative-decoding experiment ran. No production switch or story approval occurred.
- Initial preflight rejected an exported Modelfile placeholder that changed the effective template. Only the new benchmark alias was recreated without that placeholder; the strict equality guard then passed. No invalid comparison samples were used.

## Verification

The following passed:

- `node --check /Users/rohit/Documents/games/goldensun2-dump/assets/generation/spaceship/benchmark-2026-11-20/benchmark.mjs`
- `node --experimental-strip-types /Users/rohit/Documents/games/goldensun2-dump/assets/generation/spaceship/benchmark-2026-11-20/benchmark.mjs self-test`
- `node --experimental-strip-types /Users/rohit/Documents/games/goldensun2-dump/assets/generation/spaceship/benchmark-2026-11-20/benchmark.mjs run`
- `npm run build`, from /Users/rohit/Documents/spaceship: TypeScript and Vite passed.
- `node --experimental-strip-types --test /Users/rohit/Documents/spaceship/scripts/local-llm.test.mjs`: 8 passed, 0 failed.
- Prettier checks passed for the app and the benchmark script. The app has no separate lint script.

The independent review agent was unavailable because its provider returned HTTP 429. The parent performed the source review and retained strict metadata and metric validity guards. No independent-review pass is claimed.

Raw native events, captured requests, hardware metadata, model provenance, summary statistics, comparison arithmetic, and evidence hashes are retained in /Users/rohit/Documents/games/goldensun2-dump/assets/generation/spaceship/benchmark-2026-11-20/ . No commits or pushes occurred.