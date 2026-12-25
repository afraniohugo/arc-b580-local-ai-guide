# Mixed-GPU Setups on Windows (Arc B580 + Older NVIDIA GPU)

Many Arc B580 owners keep an older secondary GPU installed in the same Windows PC (in our bench: **Intel Arc B580 12 GB** + **NVIDIA GTX 1070 Ti 8 GB**). Here are the three concrete lessons we verified on real hardware.

---

## 1. Strata Hardware Detection on Mixed-GPU Windows

Detection behavior depends on the Strata version/tooling you call:
- **Older checkouts / `strata_status` wrapper:** `display_adapters` correctly listed both `Intel(R) Arc(TM) B580 Graphics` (`32.0.101.9261`) and `NVIDIA GeForce GTX 1070 Ti` (`32.0.15.8278`), yet `gpus[]` listed **only** the 8 GB `NVIDIA GeForce GTX 1070 Ti`, set `engine_vendor: "nvidia"`, and emitted the warning:
  > *"less than 12 GB of VRAM: it runs, but slowly (most experts stay on the CPU)"*
- **Verified fix in Strata `0.1.94` (`setup.py`):** on the exact same Windows 11 mixed-GPU PC (`Arc B580 12 GB` + `GTX 1070 Ti 8 GB`), `0.1.94`'s `setup.py` for NemoChonk **correctly selected and detected**:
  > `[ok] Intel Arc: Intel(R) Arc(TM) B580 Graphics (12 GB)`

**Workaround:** If you are on an older build/status wrapper (or hit mixed-GPU misdetection on another model family), update to `0.1.94+` or explicitly select the Intel SYCL backend (`--backend intel` or `ONEAPI_DEVICE_SELECTOR=level_zero:gpu`).

---

## 2. Heterogeneous Layer-Split (`llama.cpp` Vulkan) Was **Slower** Than the B580 Alone

Strata does not support splitting a single model across Intel + NVIDIA backends. We tested heterogeneous layer-splitting in `llama.cpp` Vulkan (`qwen3.5 4B Q4_K`, `516` prompt / `128` gen tokens, requiring `--fit off`):

| Configuration | Prefill (`pp`) | Decode (`tg`) | Verdict |
|---|---:|---:|---|
| **Intel Arc B580 solo** | **`2,035 tok/s`** | **`90.9 tok/s`** | **Fastest** |
| NVIDIA GTX 1070 Ti solo | `426 tok/s` | `53.2 tok/s` | Much slower than B580 |
| Dual split `50/50` | `736 tok/s` | `62.3 tok/s` | **Slower than B580 solo** |
| Dual split `65/35` | `951 tok/s` | `66.7 tok/s` | **Slower than B580 solo** |

**Rule of thumb:** If a model fits in the Arc B580's 12 GB VRAM, keep it **100% on the B580**. Cross-vendor PCIe synchronization with an older GPU hurts both prefill and decode.

---

## 3. Two Independent Servers + Windows CPU Affinity Patch (`pool.cpp`)

If you run **two separate model servers** simultaneously (one on Arc B580 SYCL, one on NVIDIA CUDA), both processes will fight over CPU cores and memory bandwidth unless you pin them to **disjoint CPU core sets**.

On Windows, `detect_cpu_topology_impl()` in Strata's `engine/src/kernels/cpu/pool.cpp` did not respect `start /affinity` or `SetProcessAffinityMask()` on single-group hosts (it queried all active logical processors anyway).

We wrote and tested a tiny 3-hunk C++ patch:
- **[patches/0001-pool-respect-windows-process-affinity.patch](patches/0001-pool-respect-windows-process-affinity.patch)**
  - When unrestricted (`proc_mask == sys_mask`), behavior is **100% unchanged**.
  - When restricted via `start /affinity`, `SetProcessAffinityMask`, or a Windows Job Object on a single-group host, worker threads stay inside the allowed CPU mask.
- **Verified results (host `20c/40t` Xeon E5-2698 v4):**
  - Unit tests (`test_pool_affinity`): **`3/3 PASS`**
  - Dual-GPU aggregate decode (`n=3` runs, `8` workers + `8` workers):
    - Overlapping cores: `25.71 tok/s` median
    - **Disjoint affinity cores (with patch):** **`86.75 tok/s` median / `89.16 tok/s` peak** (**`+3.37×`**)

*(Even with the patch, running a single model on the B580 alone usually gives better single-user latency than competing dual servers sharing DDR4 bandwidth.)*
