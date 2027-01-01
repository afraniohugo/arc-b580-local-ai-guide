# NemoChonk-Nano-95B-A7B (`GSQ-RCO IQ3_XXS`) on Arc B580 12 GB

Measured on Windows 11 with **official `strata-nemochonk 0.1.94`** (from **Strata `v0.2.42`**). No custom engine rebuild was required.

> **NemoChonk update (Strata v0.2.45 / engine 0.1.97):** [The Strata maintainer confirmed](https://github.com/Niko1221/Strata/issues/11668#issuecomment-8185299981) that CPU expert co-execution is now enabled by default for this NemoChonk path on 12 GB Arc cards, based on our B580 testing. The numbers and manual flags in this guide are historical measurements from v0.2.42 (engine 0.1.94), not a new benchmark of the release.

## Key Takeaway

Out of the box, `strata-nemochonk 0.1.94` decoded only **`6.7–8.4 tok/s`** at 64K context on our Arc B580 12 GB bench. Enabling CPU MoE execution for non-resident experts plus pinned staging (`NCSY_CPU_MOE=1`, `NCSY_STAGE_PINNED=1`, `NCSY_CPU_THREADS=24`, `--reserve-gib 0.25`) raised decode to **`19.3–20.9 tok/s`** (**`35.0 tok/s`** short parity) and **`456.5 tok/s`** prefill — **~2.8× faster decode**, **zero SSD reads**, and **6/6 quality gates passed**.

---

## Verified Official Downloads & Checksums

| Artifact | Size | SHA-256 |
|---|---:|---|
| `ISTA-DASLab/NemoChonk-Nano-95B-A7B-Preview-GSQ-RCO-GGUF` → `NemoChonk-Nano-95B-A7B-Preview-GSQ-RCO-IQ3_XXS.gguf` | `37,009,231,456` B (`34.47 GiB`) | `2cf406d8e2e4d1ac09012c77a5e47a0933ff91d2a80b174dffa053b067285276` |
| `strata-nemochonk-0.1.94-windows-x86_64-sycl.tar.gz` | — | `f4d438cd211912a624fdef1a680a8b10f76c76286b86e26c2b7f5cb425a0c419` |
| `strata-control-0.1.94-windows-x86_64.zip` | — | `2563b53eba1749e26c483614ba6e139c57328044668b54806899ec9eb6886bcd` |

- Engine string: `strata-nemochonk 0.1.94 (ncsy runtime, NemoChonk .strata v3.1, SYCL)` (`spir64, intel_gpu_bmg_g31, intel_gpu_bmg_g21`, bundled oneAPI `2026.2` DLLs).
- Silicon self-checks on Arc B580:
  - `strata-nemochonk.exe --spills` → **`525/525` kernels, `0` bytes spill**
  - `strata-nemochonk.exe --selftest-topk` → **`4/4` OK** (`dup=0`, `oob=0`, `below=0`)

---

## Benchmark Matrix (`64K` & `128K` Context)

| Run | Ctx | DMTP-5 | Key Env / Flags | VRAM Experts | Pinned RAM | Pageable / SSD | Load Time | `pp` (NIAH) | Prose `tg` | Code `tg` (greedy / sampled) | Short `391` | Gates |
|---|---:|---|---|---:|---:|---|---:|---:|---:|---:|---:|---|
| Default w/ DMTP-5 | `64K` | ON | defaults (`no-sync`) | `1,734` (`3.64G`) | `12,602` (`26.86G`) | `0` / `0` | `117.7 s` | `458.9` (`5.7K`) | `7.6 tok/s` | `6.7 / 6.7 tok/s` | PASS | 6/6 |
| Default plain | `64K` | OFF | defaults (`no-sync`) | `1,721` (`3.61G`) | `12,615` (`26.88G`) | `0` / `0` | `118.0 s` | `460.9` (`5.7K`) | `8.4 tok/s` | `6.8 / 6.8 tok/s` | PASS | 6/6 |
| Tuned (20 threads) | `64K` | OFF | `NCSY_CPU_MOE=1 NCSY_STAGE_PINNED=1 NCSY_CPU_THREADS=20` | `1,724` (`3.62G`) | `12,612` (`26.88G`) | `0` / `0` | `113.2 s` | `442.3` (`5.7K`) | `21.0 tok/s` | `18.8 / 18.2 tok/s` | `33.5 tok/s` | 6/6 |
| **Tuned Winner** | **`64K`** | **OFF** | **`NCSY_CPU_MOE=1 NCSY_STAGE_PINNED=1 NCSY_CPU_THREADS=24 --reserve-gib 0.25`** | **`2,101` (`4.41G`)** | **`12,235` (`26.09G`)** | **`0` / `0`** | **`113.98 s`** (`102.3 s` engine) | **`456.5` (`5.7K`)** | **`20.9 tok/s`** | **`19.3 / 19.0 tok/s`** | **`35.0 tok/s`** | **6/6** |
| 128K probe | `128K` | OFF | `NCSY_CPU_MOE=1 NCSY_STAGE_PINNED=1 NCSY_CPU_THREADS=20` | `1,429` (`3.00G`) | `12,907` (`27.49G`) | `0` / `0` | `113.1 s` | `376.0` (`2.9K`) | `20.5 tok/s` | — | `32.1 tok/s` | PASS (4K NIAH) |

All 6 gates passed on the winning `64K` run: math parity (`391`), prose (0 loops), `8K` NIAH exact recall, greedy Python code (valid AST, 0 loops), sampled Python code (valid AST, 0 loops), and structured tool calling (`3.45 s` in the 20-thread run).

Lowering `--reserve-gib` from `1.00` to `0.25` moved **`+377` experts (`+21.9%`, `3.62 → 4.41 GiB`)** into VRAM and freed `0.79 GiB` of pinned RAM while keeping both pageable and SSD counts at `0`.

---

## Sanitized Launch Recipe (Windows PowerShell)

Replace `<STRATA_NEMO_DIR>` and `<MODEL_GGUF>` with your own folders. If you have an older Intel oneAPI installed globally (e.g., `2026.0`), prepend the bundled `0.1.94` oneAPI `2026.2` DLL directory to `PATH` first so the executable loads its matching runtime DLLs.

```powershell
$engineDir = "<STRATA_NEMO_DIR>"
$modelPath = "<MODEL_GGUF>\NemoChonk-Nano-95B-A7B-Preview-GSQ-RCO-IQ3_XXS.gguf"

$env:PATH = "$engineDir;$env:PATH"
$env:ONEAPI_DEVICE_SELECTOR = "level_zero:gpu"
$env:SYCL_CACHE_PERSISTENT = "1"
$env:UR_L0_USE_IMMEDIATE_COMMANDLISTS = "1"
$env:NCSY_CPU_MOE = "1"
$env:NCSY_STAGE_PINNED = "1"
$env:NCSY_CPU_THREADS = "24"

& "$engineDir\strata-nemochonk.exe" `
  --serve `
  --model "$modelPath" `
  --ctx 65536 `
  --prefix-cache 1 `
  --reserve-gib 0.25
```

> **Note:** On machines with fewer than 20 physical cores (or DDR5 / hybrid P+E cores), experiment with `NCSY_CPU_THREADS` set to your physical core count or slightly above it. On systems with less than `~48 GiB` of RAM, watch available RAM closely because pinned experts take `~26.1 GiB`.
