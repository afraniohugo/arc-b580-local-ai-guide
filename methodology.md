# Methodology & Test Bench Specs

This document records the exact hardware, drivers, quality checks, and verification rules behind every number in this repository.

## Hardware & OS

| Component | Specification |
|---|---|
| **OS** | Windows 11 (`10.0.26300`, x86_64) |
| **Primary GPU** | Intel Arc B580 (`bmg-g21`, 12 GiB GDDR6, 456 GB/s) |
| **Arc Driver** | `32.0.101.9261 WHQL` |
| **CPU** | Intel Xeon E5-2698 v4 (20 cores / 40 threads, Broadwell-EP, AVX2 + FMA + F16C; no AVX-512) |
| **System RAM** | `63.85 GiB` DDR4-2400 |
| **Secondary GPU** | NVIDIA GeForce GTX 1070 Ti (8 GiB, Pascal `sm_61`, driver `582.78`) — *only* involved in [strata/mixed-gpu-windows.md](strata/mixed-gpu-windows.md) |

> **Why CPU/RAM matter for MoE models:** On a 12 GB card, large Mixture-of-Experts models (like Qwen4-35B-A3B and NemoChonk-95B-A7B) stream inactive experts or KV cache from pinned system RAM. Systems with faster DDR5 memory or AVX-512 CPUs will typically see higher numbers than this older Broadwell-EP DDR4-2400 bench.

## Quality Gates Used Before Recommending Settings

Speed means nothing if a setting breaks correctness. Before marking a configuration as recommended, we check:

1. **Math parity (`temp=0`):** `17 * 23` must return `391`.
2. **Needle-in-a-Haystack (NIAH):** Exact recall of a unique code embedded at 10%, 50%, and 90% depth inside long filler prompts.
3. **Zero repetition loops (prose & code):** Long-form generation and Python code (checked with AST parsing where applicable) must stop cleanly without looping.
4. **Structured output / tool calling:** Valid JSON output and well-formed tool-call arguments.
5. **Streaming latency (TTFT):** SSE streaming time-to-first-token measured end-to-end.
6. **VRAM headroom & storage safety:** Confirm free VRAM margin on WDDM and check whether experts spill to pageable RAM or SSD.

For quick checks against any local OpenAI-compatible server, see [tools/quick_quality_bench.py](tools/quick_quality_bench.py).

## About AI-Assisted Authoring

Scripts, config comparisons, and prose in this repository were drafted with AI assistance. Every benchmark metric, kernel count, `SHA-256` checksum, and command output reported here was **executed and measured directly on physical Arc B580 hardware** — nothing is estimated or synthesized.

If you spot an error in our test method or interpretation, please let us know via [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md) or the [Fix / Answer](.github/ISSUE_TEMPLATE/answer-or-fix.yml) form.
