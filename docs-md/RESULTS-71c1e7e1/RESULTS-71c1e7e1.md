# RTX 3090 deployment comparison

## Result

Same Cydonia 24B v4.3 Q4_K_M weights, same 451-token story input, matched core sampling settings. Values are median generated tokens per second.

| Workload | M3 Ultra, Ollama/Metal | RTX 3090, llama-server/Vulkan | Gain |
| --- | ---: | ---: | ---: |
| Writer alone | 42.20 | 47.91 | 13.52% |
| Writer with two steering requests | 34.20 | 48.09 | 40.63% |

Each new condition has 10 measured runs after 3 warmups. There were 20 measured writer runs and 6 warmups. Qwen steering stayed on the Mac, so it did not compete for the PC's GPU. The tiny difference between the two PC medians is ordinary measurement variation, not evidence that steering accelerates the writer.

The 3090 is a useful writer deployment candidate. Adopting it would require freeing its GPU from the original two model servers again. This experiment did not change Spaceship's live routing or select a new story model.

## Exact controls

- Model file: 14333910432 bytes; SHA-256 a5e359c30c4eca57995ce7327aa9b2ee2badabe3e0cd59bca57ef9a42307ee4a. Verified again after transfer to /home/rohit/.cache/gs3-cydonia-benchmark/TheDrummer_Cydonia-24B-v4.3-Q4_K_M.gguf on gaming.
- PC: RTX 3090 24 GiB, driver 580.159.03; Ryzen 9 5950X, 16 cores / 32 threads; approximately 60 GiB host RAM.
- Existing PC runtime: /home/linuxbrew/.linuxbrew/bin/llama-server, build 10180, commit 11b068d06605288ce7917534b46d52b47823dc13. Actual backend was Vulkan0, explicitly selected. This is not a CUDA result.
- One 32768-token slot, FP16 K/V, all GPU layers requested with automatic fitting disabled. The loaded process allocated approximately 18.34 GiB on the card. No GPU power, clock, service enablement or host-package settings were changed.
- The client reused the preserved real Spaceship request snapshot, including mandatory canon and direction. The fixture SHA-256 remained c8dc05c94af3e9beab73a271b7ae70cc62c5ca51a3b670e189ff37804557ca5f.
- Automatic BOS insertion was verified against the normal chat endpoint. Rendering alone gives 450 tokens; adding the standard BOS yields 451, matching both native chat and the Mac baseline. No synthetic padding was added. The probe is preserved separately.
- Temperature 0.9, top-k 50, top-p 0.94, min-p 0, typical-p 1, repeat penalty 1.05 over 64 tokens, zero presence/frequency penalties, and paired seeds. Returned numeric sampler values were checked with float32 serialization tolerance. Sampler order was checked.
- The writer cap was 256 tokens. Actual measured outputs were 216–256 tokens; natural EOS results were retained. Rates use actual server output counts and generation milliseconds, cross-checked against the server's own reported rate.
- All runs had 451 input tokens and 450 cached prompt tokens. The condition order alternated. The measured PC ranges were 47.28–49.26 tok/s alone and 47.38–49.35 with steering. They do not establish long-duration thermal steady-state performance.
- Native first-content latency through the private SSH tunnel had medians of approximately 26 ms. This is not a full browser first-word measurement.

## CUDA outcome

The installed Homebrew runtime exposes Vulkan, not CUDA. An isolated build of the exact same source revision was attempted with existing CUDA 13.0.48 and supported installed GCC 14.3.0. Configuration failed in the NVIDIA compiler probe: system mathcalls.h declares rsqrt/rsqrtf with noexcept, conflicting with CUDA crt/math_functions.h.

No system headers were patched, unsupported-compiler checks bypassed, packages installed, or existing runtime files changed. The user explicitly selected testing existing Vulkan after this finding. CUDA throughput remains unmeasured. The isolated source and configure diagnostic remain at /home/rohit/.cache/gs3-cuda-llama-11b068d06/ on gaming.

## Interpretation and quality limits

This compares usable deployments, not GPU hardware alone: the Mac used Ollama's llama.cpp runner, while the PC used standalone build 10180 and a different transport. Kernel, build and RNG differences prevent bit-identical output expectations despite matching model, prompt and core sampler targets.

Only a short warm context was tested. Longer chapters, cold-start performance, CUDA and oMLX were not tested. Ten samples do not establish production tail latency.

The saved full-budget prose sample is /Users/rohit/Documents/games/goldensun2-dump/assets/generation/spaceship/benchmark-rtx3090-2026-11-21/quality-q4.txt . It is not approved story material; its reference to Mia using Mercury powers to sense air currents needs canon review. Changing GPU does not establish a writing-quality improvement.

Perfectionist view: a matched runtime build across machines and long-context trials would isolate more variables. Pragmatist view: the existing PC backend already improves this local writing workload, especially by separating steering from the writer GPU.

## Cleanup verified

The temporary benchmark server was stopped. The private SSH forwarding service was closed.

Both original PC services were restored and verified healthy through their model APIs:

- vllm-qwen-obliterated.service: active/running, enabled, serving qwen3.8-27b-uncensored on port 8000.
- vllm-cyber-prime.service: active/running, enabled, serving cyber-prime-1-2.6b on port 8001.

The PC returned to its prior approximately 23821 MiB used / 302 MiB free state. The earlier Qwen shutdown-abort bug remains recorded; successful restart is not a fix for that bug.

Local Mac Cydonia remained unloaded at the final check, as requested. Only Qwen3:8b was loaded locally. No model files were deleted, production routing changed, or code committed/pushed.

## Verification and evidence

Passed: Node syntax check, benchmark metric self-checks, real model/quant/context and sampler guards, 20 measured runs, prompt/cache checks, and original-service restoration checks. `npm run build` passed TypeScript/Vite; the existing local transport suite passed 8 tests with 0 failures; Prettier checks passed. No separate app lint script exists.

Actual benchmark invocation:

```sh
node /Users/rohit/Documents/games/goldensun2-dump/assets/generation/spaceship/benchmark-rtx3090-2026-11-21/benchmark.mjs run
```

Raw native events, helper responses, probes, server properties, statistics, restoration log and evidence hashes are preserved in /Users/rohit/Documents/games/goldensun2-dump/assets/generation/spaceship/benchmark-rtx3090-2026-11-21/ . Exact-build API reference: https://github.com/ggml-org/llama.cpp/blob/11b068d06605288ce7917534b46d52b47823dc13/tools/server/README.md .