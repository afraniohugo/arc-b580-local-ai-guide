# Qwen4-35B-A3B (`GSQ-RCO IQ3_XXS`) — `16K` to `1M` Context on Arc B580 12 GB

This note shares two things for Arc B580 owners running **Qwen4-35B-A3B (`GSQ-RCO IQ3_XXS`)** on Strata SYCL:
1. A verified **`16K` → `1M` (`1,014,998` real tokens) context ladder** scoring **18/18 exact needle matches** on 12 GB VRAM.
2. An important **quality and determinism regression warning** we measured between `0.1.84` and official `0.1.93` — so you can check carefully before upgrading!

---

## 1. Integrated `16K`–`1M` Context Ladder (18/18 Exact Match)

Measured on our Arc B580 12 GB (`Xeon E5-2698 v4`, `63.85 GiB` RAM) using `strata 0.1.89-p0` (local `bmg-g21` build with [0001-pool-respect-windows-process-affinity.patch](patches/0001-pool-respect-windows-process-affinity.patch)) + `dflash2_bf16sel` + `--cpu-experts 8` + `--vram-reserve-mib 768` + `--kv int8`:

| Tier | Real Tokens (`10% / 50% / 90%`) | `pp` (`tok/s`) | `tg` (`10% / 50% / 90%`) | `TTFT` | Free VRAM | Min Free RAM | Exact Match |
|---|---|---:|---:|---:|---:|---:|---|
| `16K` | `17,829 / 17,865 / 17,869` | `1,365–1,439` | `28.9 / 136.7 / 116.1` | `12.5–13.3 s` | `1,017 MiB` | `28,425 MiB` | **3/3** |
| `64K` | `71,521 / 71,499 / 71,501` | `1,553–1,570` | `26.8 / 133.4 / 120.0` | `45.7–46.2 s` | `898 MiB` | `26,357 MiB` | **3/3** |
| `128K` | `129,886 / 129,900 / 129,898` | `1,574–1,591` | `32.9 / 108.6 / 117.7` | `81.9–82.9 s` | `899 MiB` | `26,652 MiB` | **3/3** |
| `256K` | `259,835 / 259,834 / 259,807` | `1,436–1,439` | `34.9 / 64.0 / 73.5` | `181.0–181.6 s` | `890 MiB` | `24,280 MiB` | **3/3** |
| `512K` (`YaRN 2x`) | `519,632 / 519,617 / 519,635` | `568.9–576.6` | `39.6 / 64.3 / 90.5` | `902–914 s` | `949 MiB` | `15,253 MiB` | **3/3** |
| `1M` (`YaRN 4x` + spill) | `1,014,920 / 1,014,944 / 1,014,998` | `344.9–346.3` | `20.6 / 72.0 / 70.0` | `2,933–2,945 s` | `978 MiB` | `9,903 MiB` | **3/3** |

**Practical takeaway:** `1M` really works and finds exact facts on a 12 GB Arc B580, **but TTFT is ~49 minutes** on cold uncached prompts — treat `1M` as an "archival batch" mode. For interactive daily use, **`64K–256K`** is the sweet spot.

> **16K AB/BA check:** Adding `--vram-reserve-mib 768` + `--cpu-experts 8` + `dflash2_bf16sel` (`5/5/5/5` pairs, `0` VRAM violations `<512 MiB`) delivered **`+18.8%` to `+20.6%` prefill** (`1,441–1,452` vs `1,190–1,214 tok/s`) and **`+36.1%` decode** (`67.9` vs `48.0 tok/s`).

---

## 2. Two Easy Wins Verified on `0.1.84` + Control `0.1.92`

### Prefix Caching (~42× Faster Repeated Context)
- Prompt: `8,994` tokens (`--prompt-cache` + conversation cache active)
- Cold 1st request TTFT: **`12.394 s`**
- Warm 2nd identical request TTFT (`8,989` cached tokens): **`0.297 s`** (total wall `0.523 s`)

### Opt-In `--spec 8` for Repetitive / Structured JSON
| Setting | Structured JSON `420` tok (`run1 / run2`) | Greedy Output SHA-256 | Draft Acceptance |
|---|---:|---|---:|
| `--spec 4` (recommended default) | `81.9 / 118.9 tok/s` | `5625e43b…00b5a` | `348 / 388` |
| **`--spec 8` (opt-in JSON profile)** | **`91.3 / 129.6 tok/s`** (**`+11.5% / +9.0%`**) | `5625e43b…00b5a` (bit-identical) | `367 / 375` |

Keep `--spec 4` as your general default; single-run prose/code probes did not show a consistent win for `--spec 8` (`31.9 → 36.2` prose, `52.8 → 47.6` code with differing output lengths).

---

## 3. Quality & Determinism Caution (`0.1.84` → `0.1.93` on Arc B580)

Although `0.1.93` (`v0.2.41`) is great news because the **official** Windows `q4_lite` SYCL package now includes both `bmg-g31` and `bmg-g21` (no local build required!), our **16-case greedy quality battery** (`temp=0`, `seed=925`, `reasoning_effort=none`) caught a clear regression compared to `0.1.84`:

| Engine | Args / Env | Score (16 cases) | Reasoning Repeatability (`temp=0`, ×3) |
|---|---|---:|---|
| **`0.1.84` + community B580 kit** | Production YaRN `1M` | **`9/16`** | `CABD`, `CABD`, `CABD` (**deterministic**) |
| **`0.1.84` clean** (`v0.2.34`, no patches) | Production YaRN `1M` | **`8/16`** | `CABD`, `CABD`, `CABD` (**deterministic**) |
| `0.1.93` official (`bmg-g21` AOT) | Production YaRN `1M` | `6/16` | `CBDA`, `CABD`, `CABD` (varies) |
| `0.1.93` official (`bmg-g21` AOT) | No YaRN (native `1M`) | `2/16` | `CBAD`, `CBA D`, `CABD` (varies) |
| `0.1.93` official (`bmg-g21` AOT) | Production + `STRATA_DETERMINISTIC=1` | `4/16` | `C, B, D, A…`, `CBA D`, `CDAB` (corrupted prose) |

**What we already ruled out:**
- Local community patches (clean upstream `0.1.84` still scores `8/16` and is deterministic).
- AOT vs JIT (`0.1.92-JIT` reproduces the regression).
- `DFlash2` (`--spec 0` does not restore `0.1.84` quality).
- YaRN scaling (removing YaRN scored even lower on `0.1.93`).
- KV cache quantization (`--kv fp16` vs `--kv int8`).
- `STRATA_DETERMINISTIC=1` (did not restore quality or determinism).

**Notable load-log differences between `0.1.84` and `0.1.93`:**
- `0.1.93` activates `CpuMoeMissPool` (`pool_frac=28.8%, link=6.7 GB/s, workers=17, pcie_frac=0.10`), absent in `0.1.84`.
- Expert cache shrinks from **`3,815` slots (`4.19 GiB`)** on `0.1.84` to **`2,950` slots (`3.24 GiB`)** on `0.1.93`.
- New prompt paths active on `0.1.93`: `Qwen4 GDN C16`, `causal block attention`, `11 XMX prompt projections`.

**Status:** We have **not yet tested Strata `v0.2.43` (`0.1.95`)** on our Arc B580. If you tested `v0.2.43`, please share your findings in [OPEN_QUESTIONS.md](../OPEN_QUESTIONS.md)!

---

## 4. Known Long-Context Streaming Lesson

During a runaway `677K`-token session with a client tool loop (`749` tool calls over ~113 minutes), KV cache reuse remained **`99.76%`**, showing Strata handles huge KV reuse well. However, after an HTTP client stream timeout (`300 s`) and client disconnect, we observed active inference slots staying occupied (`active_inferences: 5` while idle). Always enforce reasonable client context limits and loop guards when connecting agentic coding tools to local models.
