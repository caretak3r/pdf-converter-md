# oMLX and RTX 3090 for Cydonia — 2026-11-20

## Recommendation

Benchmark the existing RTX 3090 PC as a dedicated writer first. Keep Spaceship and Qwen steering on the M3 Ultra. Use the same Cydonia v4.3 GGUF, quantization, actual prompt and sampling settings so the hardware comparison is controlled. Do not compare PC Q4 to Mac Q6 and call the difference a GPU gain.

Then test oMLX separately if useful. Its native MLX kernels might change decode speed, but the published caching and batching features do not establish a single-stream Cydonia speedup.

No software was installed, models downloaded, remote hosts contacted, or configuration changed for this comparison.

## Existing measured baseline

M3 Ultra with 80 GPU cores and 256 GiB unified memory, Ollama 0.40.11 llama.cpp backend:

| Quant | Alone, tok/s | With two real steering requests, tok/s |
| --- | ---: | ---: |
| Q6_K | 33.25 | 27.90 |
| Q4_K_M | 42.20 | 34.20 |

These are 10-run medians on a 451-token warm prompt. Native first-content latency was approximately 34–52 ms across conditions. Prompt processing is therefore a small part of this particular short, warm workload. Longer chapters, cold starts and branch edits were not measured.

The measured steering slowdown makes separate GPUs for writing and steering a useful candidate. It does not prove how fast the PC will decode.

## oMLX

The official project provides an Apple Silicon server, OpenAI-compatible streaming, continuous batching and tiered prefix/KV caching in RAM and SSD. Prefix reuse is relevant as stories grow and users rewind or branch. Continuous batching targets concurrent requests. Neither feature alone guarantees a faster lone writer stream; changing inference kernels is a separate variable.

Native oMLX inference requires compatible MLX checkpoints. A third-party Cydonia v4.3 4-bit conversion exists at https://huggingface.co/crazyartgeneration/Cydonia-24B-v4.3-mlx-4Bit . Its quality and exact current oMLX compatibility remain untested here. MLX 4-bit and GGUF Q4_K_M use different quantization schemes, so a comparison is not a pure server-only change.

Current oMLX can expose some GGUF models through its external Splash engine. The documented Splash families are Qwen variants and Flint, not Cydonia/Mistral Small. Do not assume our current GGUF files are a supported drop-in oMLX model.

The normal server targets macOS/Apple Silicon. There is also an experimental Linux NVIDIA CUDA helper, including Ampere-class hardware. That helper accelerates prefill for a paired Mac; it is not a general path to run this Cydonia writer on the PC. Its documented supported families do not include Cydonia/Mistral Small. It is not the first experiment for the requested decode-throughput goal.

Spaceship uses both OpenAI-compatible streaming and Ollama-native structured decisions. Replacing all of Ollama with oMLX is not a base-URL-only change. A writer-only experiment can leave local steering on the existing Ollama service.

## RTX 3090 memory budget

The user reports 24 GB GPU memory and 64 GB host RAM. Ollama's official hardware table includes RTX 3090 under CUDA capability 8.6. PC OS, drivers, free VRAM, temperatures and performance have not been inspected.

The local model metadata was read from Ollama: 40 layers, 8 KV heads, key and value head dimensions both 128. FP16 KV for one sequence therefore uses `40 * 8 * (128 + 128) * 2 * context` bytes. Weight sizes were read from the actual local files. All numbers below use GiB, not mixed decimal GB/GiB.

| Context limit | FP16 KV | Q4 weights + KV | Q6 weights + KV |
| --- | ---: | ---: | ---: |
| 8192 | 1.25 | 14.60 | 19.27 |
| 16384 | 2.50 | 15.85 | 20.52 |
| 32768 | 5.00 | 18.35 | 23.02 |

These are lower-bound budgets, not observed CUDA allocations. They exclude compute/graph workspaces, allocator overhead, display usage and other models.

Q4 at 32K has useful headroom on the card. Q6 at 32K FP16 KV is tight, not categorically impossible; reducing the context limit or using a quantized KV cache can create room. Changing only the maximum context allocation is a capacity adjustment, not a promise of higher decode speed. Real longer prompts must still fit.

The PC's 64 GB host RAM is useful for loading and capacity, but it is not additional fast GPU-local memory. CPU/layer offload can defeat a throughput upgrade. The first test should verify full GPU offload, rather than count a slower spill-to-RAM configuration as the intended GPU comparison.

## Proposed test boundary

1. Keep the live Mac writer and browser draft untouched.
2. Run the same GGUF on the PC using Ollama/CUDA or llama.cpp/CUDA. Start with Q4 and adequate context headroom; Q6 can be a separate bounded-context comparison.
3. Keep Qwen3:8b steering on the Mac so it does not consume the PC's VRAM or compete with its writer.
4. Reach a loopback-bound PC endpoint through a private SSH tunnel. Use a different local port from the Mac's existing Ollama port. Do not publish an unauthenticated Ollama listener.
5. Repeat the existing matched-prompt/seed benchmark and preserve raw counters. Measure remote first-content latency separately from backend decode throughput.
6. Test oMLX on a separate Mac port, with exact model-version and quantization differences recorded. Do not replace the live service before it wins a relevant measurement.

No 3090 or oMLX tok/s figure is predicted. CUDA is not proof of a multiple-fold upgrade over this M3 Ultra. Same-model use also does not solve the canon problems already seen in both Q6 and Q4 samples.

## Sources and verification

- Current oMLX features/API: https://github.com/jundot/omlx
- GGUF external-engine scope: https://github.com/jundot/omlx/blob/main/docs/Splash.md
- Experimental CUDA-helper supported families and prefill role: https://github.com/jundot/omlx/blob/main/apps/omlx-cuda-helper/README.md
- Existing Cydonia MLX conversion: https://huggingface.co/crazyartgeneration/Cydonia-24B-v4.3-mlx-4Bit
- RTX 3090 CUDA compatibility: https://docs.ollama.com/gpu
- Existing measured results: /Users/rohit/Documents/games/goldensun2-dump/assets/generation/spaceship/benchmark-2026-11-20/RESULTS.md

Local qmd found only the earlier general MLX note in docs and no GPU-comparison evidence in multi-agent-reports. Primary current sources supplied the missing oMLX and CUDA details. Exact model dimensions were verified with a read-only POST to loopback `/api/show`; a Python integer calculation verified the budgets using actual file sizes. No code changed, so no build, linter or test suite ran.