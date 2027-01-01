# Intel Arc B580 (12 GB, Windows) — Local AI Field Guide

*Leia em português: [README.pt-BR.md](README.pt-BR.md)*

Practical notes, real-silicon benchmarks, working flags, ComfyUI video workflows, and small helper scripts for running **local LLMs and video generation on an Intel Arc B580 (12 GB GDDR6, `bmg-g21`) under Windows 11**.

> **About This Repo — Please Read First**
>
> I am **not a programmer** and I am still **new to GitHub**. I bring ideas and curiosity, and I use AI tools to build scripts, run repeatable experiments, and write up what actually happened on my real Arc B580 PC.
>
> The goal of this repository is simple: **to help and to be helped**.
> - **To help:** Most official benchmarks focus on NVIDIA GPUs or 32 GB workstation cards (like the Arc Pro B70). I share the exact flags, hashes, and gotchas that worked on my 12 GB Arc B580 so other owners do not have to waste days rediscovering them.
> - **To be helped:** Developers and experienced Arc B580 users are warmly invited to correct mistakes, suggest better flags, or help solve the items in [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md).
>
> **Support expectation:** Because I am still learning, I **cannot provide 1-on-1 troubleshooting** for personal PC setups or installation errors. For engine bugs or setup help, please check the upstream issue trackers listed in [CONTRIBUTING.md](CONTRIBUTING.md).

---

## Quick-Reference Verified Benchmarks (Windows 11, Arc B580 12 GB)

Test bench summary: `Intel Arc B580 12 GB (bmg-g21, 456 GB/s)` · driver `32.0.101.9261 WHQL` · `Intel Xeon E5-2698 v4` (20c/40t, AVX2+FMA+F16C, no AVX-512) · `63.85 GiB DDR4-2400`. Full details in [methodology.md](methodology.md).

| Engine / Backend | Model & Quant | Key Setup | Prompt Prefill (`pp`) | Decode (`tg`) | Quality / Notes |
|---|---|---|---:|---:|---|
| **Strata `0.1.94`** (`v0.2.42`, SYCL) | `NemoChonk-Nano-95B-A7B GSQ-RCO IQ3_XXS` | `64K`, `NCSY_CPU_MOE=1`, `NCSY_STAGE_PINNED=1`, `NCSY_CPU_THREADS=24`, `--reserve-gib 0.25` | `456.5 tok/s` (`5.7K`) | `20.9` prose / `19.3` code / `35.0` short | **6/6 gates**, `0` SSD reads (`2,101` VRAM + `12,235` pinned RAM); `128K` clean at `20.5 tok/s` |
| **Strata `0.1.89-p0`** (SYCL, patched affinity) | `Qwen4-35B-A3B GSQ-RCO IQ3_XXS` | `16K–1M`, `--kv int8`, `--vram-reserve-mib 768`, `dflash2_bf16sel`, `--cpu-experts 8` | `1,365–1,591 tok/s` (`16K–128K`) · `345 tok/s` (`1M`) | `136.7 tok/s` (`16K`) · `72.0 tok/s` (`1M`) | **18/18 NIAH exact** up to `1,014,998` real tokens; `>=890 MiB` free VRAM (*see quality note below!*) |
| **`llama.cpp` `b13708`** (Windows Vulkan) | `Gemma-4 12B Heretic Q4_K_M` | `32K`, 100% VRAM (`9.43 GiB`), `-ctk q8_0 -ctv q4_0 -ub 1024 -fa on` | `1,300.7 tok/s` (`4K`, **3.54×** vs `b13171`) | `41.13 tok/s` prose / `37.25` NIAH | **5/5 gates**, `290.2 ms` SSE TTFT |
| **`llama.cpp` `b13171`** (Windows Vulkan) | `Qwen3-8B Q4_K_M` | `32K`, 100% VRAM (`4.68 GiB`) | `822.5 tok/s` | `63.8 tok/s` | Fast lightweight 100%-VRAM baseline |
| **ComfyUI + PyTorch `2.14.1+xpu`** | `Wan 2.2 TI2V-5B fp16` + `FastWanFullAttn` (4-step) | `--reserve-vram 3.0`, `wan2.2_vae` | — | `1.01–3.18 s/it` (vs `37.38 s/it` GGUF Q6_K) | `480×832×49f`: T2V **`45.9 s`**, I2V **`37.1 s`**; `704×1280×49f`: **`68.6 s`** |
| **ComfyUI + PyTorch `2.14.1+xpu`** | `Wan 2.2 A14B Q4_K_M` + `LightX2V` (4-step) | `--reserve-vram 3.0`, `wan_2.1_vae` | — | `18.5 / 17.9 s/it` | `480×832×49f`: **`214.1 s`** (`10.8 GiB` peak VRAM), cinema quality |

> **NemoChonk update (Strata v0.2.45 / engine 0.1.97):** [The Strata maintainer confirmed](https://github.com/Niko1221/Strata/issues/11668#issuecomment-8185299981) that CPU expert co-execution is now enabled by default for this NemoChonk path on 12 GB Arc cards, based on our B580 testing. The numbers and manual flags in this guide are historical measurements from v0.2.42 (engine 0.1.94), not a new benchmark of the release.

> **Important Strata Quality Note:** On Qwen4 `q4_lite` SYCL, our 16-case greedy test (`temp=0`) passed `8/16` (deterministic `CABD`×3) on clean `0.1.84` and `9/16` with community patches, but regressed to `6/16` (YaRN 1M) / `2/16` (no YaRN) / `4/16` (`STRATA_DETERMINISTIC=1`) and became non-deterministic on official `0.1.93`. We have not yet tested `v0.2.43` (`0.1.95`). See [strata/qwen4-35b-16k-to-1m.md](strata/qwen4-35b-16k-to-1m.md) and [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md).

---

## Repository Guide

- **[README.pt-BR.md](README.pt-BR.md)** — Portuguese overview and benchmark summary.
- **[methodology.md](methodology.md)** — Full hardware/driver specs, quality gates, and how AI-assisted measurements were verified.
- **[OPEN_QUESTIONS.md](OPEN_QUESTIONS.md)** — Concrete bugs, mysteries, and ideas where the community can help.
- **[CONTRIBUTING.md](CONTRIBUTING.md)** — How to share benchmarks, fixes, or answers (and where to get upstream support).

### Strata (Intel SYCL)
- **[strata/nemochonk-95b-12gb.md](strata/nemochonk-95b-12gb.md)** — Jumping from `6.7–8.4` to `19.3–20.9 tok/s` (`35.0` short) with zero SSD reads on 12 GB VRAM.
- **[strata/qwen4-35b-16k-to-1m.md](strata/qwen4-35b-16k-to-1m.md)** — `16K` to `1M` exact-match context ladder, prefix cache speedup (~42×), `--spec 8` JSON gain, and the `0.1.84 → 0.1.93` quality/determinism caution.
- **[strata/mixed-gpu-windows.md](strata/mixed-gpu-windows.md)** — Arc B580 + older NVIDIA card on Windows: detection gap, why heterogeneous Vulkan split is slower, and running two independent servers with disjoint CPU affinity.
- **[strata/patches/0001-pool-respect-windows-process-affinity.patch](strata/patches/0001-pool-respect-windows-process-affinity.patch)** — Tested 3-hunk C++ patch so `pool.cpp` respects Windows `start /affinity` / `SetProcessAffinityMask`.

### `llama.cpp` (Windows Vulkan)
- **[llama-cpp-vulkan/gemma4-12b-100pct-vram.md](llama-cpp-vulkan/gemma4-12b-100pct-vram.md)** — `b13708` + asymmetric KV (`-ctk q8_0 -ctv q4_0`) for **3.54×** faster 4K prefill and lower VRAM, plus `Qwen3-8B` reference.

### ComfyUI + Intel XPU Video (Wan 2.2)
- **[comfyui-xpu-video/wan22-b580-guide.md](comfyui-xpu-video/wan22-b580-guide.md)** — Fixing the >200 s `WanVAE` WDDM stall with `--reserve-vram 3.0`, native `fp16` vs GGUF speed, the `384×224` distilled LoRA trap, VAE pairing rules, and PyTorch `2.14.1+xpu` microbenchmarks.
- **[comfyui-xpu-video/workflows/](comfyui-xpu-video/workflows/)** — Ready-to-load sanitized ComfyUI JSON workflows (`5B` T2V, `5B` I2V, `A14B` 4-step).

### Standalone Helper Tools (MIT, Zero Third-Party Deps)
- **[tools/arc_telemetry.py](tools/arc_telemetry.py)** — Read-only Windows Arc B580 VRAM & GPU utilization monitor using native Windows Performance Counters (no `nvidia-smi` needed for Intel GPUs; works on both Intel-only and mixed Intel+NVIDIA PCs).
- **[tools/quick_quality_bench.py](tools/quick_quality_bench.py)** — Fast 4-gate smoke test (math parity `391`, short NIAH, SSE TTFT, JSON validity) for any local OpenAI-compatible server, printing a Markdown table ready to share.

---

## Disclaimer & License

- **Independent community notes:** Not affiliated with Intel, `Niko1221/Strata`, `ggml-org/llama.cpp`, or ComfyUI.
- **No weights or binaries redistributed:** This repository only shares documentation, hashes, sanitized workflows, a small patch file, and standalone Python scripts. Always download models and executables from their official sources and verify `SHA-256` checksums.
- **License:** [MIT License](LICENSE).
