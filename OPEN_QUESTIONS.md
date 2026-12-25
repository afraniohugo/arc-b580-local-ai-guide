# Open Questions — How You Can Help Us Back

Since this project is built with AI assistance by a non-programmer learning as we go, there are several real-world Arc B580 mysteries we have not solved yet. If you know the answer, tested a newer version, or spotted what we got wrong, please open the **[Fix a Mistake or Answer an Open Question](.github/ISSUE_TEMPLATE/answer-or-fix.yml)** form!

---

## 1. Strata Qwen4 `q4_lite` Quality & Determinism Regression (`0.1.84 → 0.1.89–0.1.93`)
- **What we saw on Arc B580 (Windows 11 SYCL, `temp=0`, 16-case greedy battery):**
  - Clean upstream `0.1.84` (`v0.2.34`, no community patches): **`8/16`**, deterministic (`CABD` ×3).
  - `0.1.84` + community B580 patches: **`9/16`**, deterministic (`CABD` ×3).
  - Official `0.1.93` (`v0.2.41`, AOT `bmg-g21`): **`6/16`** (YaRN 1M), **`2/16`** (no YaRN), **`4/16`** (`STRATA_DETERMINISTIC=1`), and non-deterministic (`CBDA / CABD / CABD`) with occasional prose corruption.
- **What we already ruled out:** local kit patches, AOT vs JIT (`0.1.92-JIT` reproduces), DFlash2 (`--spec 0`), YaRN scaling, KV `int8` vs `fp16`, and `STRATA_DETERMINISTIC=1`.
- **Current suspects from load logs:** `CpuMoeMissPool` active on `0.1.93` (absent on `0.1.84`), fewer cached expert slots (`2,950` vs `3,815`), and new `Qwen4 GDN C16` / `11 XMX prompt projections` paths.
- **How you can help:** Does `v0.2.43` (`0.1.95`) fix this on Arc B580? Did someone bisect the exact commit between `v0.2.34` and `v0.2.37`?

## 2. Strata `v0.2.43` (`0.1.95`) + Hy4.1-Flash Real-Silicon Numbers on Arc B580 12 GB
- **Context:** Our latest tested release is `v0.2.42` (`0.1.94`). Release `v0.2.43` (`0.1.95`) highlights native Hy4.1-Flash + DFly2.1 support across vendors, and we have not benchmarked it yet on our B580 12 GB.
- **How you can help:** Share your verified `pp`, `tg`, VRAM usage, flags, and quality checks on an Arc B580 12 GB!

## 3. Auto-Enabling `NCSY_CPU_MOE` + `NCSY_STAGE_PINNED` for 12 GB GPUs in `strata-nemochonk`
- **What we saw:** On `strata-nemochonk 0.1.94` with NemoChonk-95B `IQ3_XXS`, defaults gave only **`6.7–8.4 tok/s`** decode. Adding `NCSY_CPU_MOE=1`, `NCSY_STAGE_PINNED=1`, `NCSY_CPU_THREADS=24`, and `--reserve-gib 0.25` jumped decode to **`19.3–20.9 tok/s`** (`35.0` short) with **zero SSD reads** and `6/6` quality gates.
- **How you can help:** Is there an even better threshold for `--reserve-gib` or thread count on DDR4/DDR5 systems with 12 GB Arc B580 cards, or should we ask upstream to auto-enable these flags when VRAM is ~12 GB and RAM >= 48 GB?

## 4. Mixed-GPU Detection in Strata on Windows *(Partially resolved in `0.1.94`)*
- **What we saw:** On an older checkout / status wrapper with both `Intel(R) Arc(TM) B580 Graphics` (12 GB) and `NVIDIA GeForce GTX 1070 Ti` (8 GB) installed, `display_adapters` listed both cards yet `gpus[]` only exposed the 8 GB NVIDIA GPU and warned *"less than 12 GB of VRAM: it runs, but slowly"*.
- **Update (`0.1.94`):** On the exact same PC, `setup.py` in `0.1.94` for NemoChonk **now detects `[ok] Intel Arc: Intel(R) Arc(TM) B580 Graphics (12 GB)` properly**.
- **How you can help:** If you run a mixed Intel + NVIDIA or Intel iGPU + Arc setup on Windows, do other model families or status helpers still misdetect the Arc card on `v0.2.43+`?

## 5. Lightweight Arc B580 Temperature Reading on Windows (No Admin / Heavy Suite)
- **What we saw:** Windows Performance Counters cleanly give us Dedicated VRAM usage and GPU Engine utilization without `nvidia-smi` (implemented in [tools/arc_telemetry.py](tools/arc_telemetry.py)), **but GPU temperature is not exposed** there (`temp_c: null`).
- **How you can help:** What is the simplest, reliable, non-invasive CLI or Python method to read Intel Arc B580 core temperature on Windows 11?

## 6. ComfyUI Wan 2.2 A14B at 81 Frames on 12 GB XPU
- **What we saw:** On `ComfyUI` + `PyTorch 2.14.1+xpu` with `--reserve-vram 3.0`, `Wan 2.2 A14B Q4_K_M` + `LightX2V 4-step` finished `480×832 × 49f` cleanly in **`214.1 s`** (`10.8 GiB` peak VRAM). Pushing to `81f` slowed to **`156.46 s/it`** (attention overflow).
- **How you can help:** Has anyone gotten SageAttention, flash/chunked attention, or lower-peak-VRAM attention working cleanly for `81f` A14B on **Intel Arc Windows XPU**?
