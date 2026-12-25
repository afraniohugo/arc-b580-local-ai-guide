# `llama.cpp` Windows Vulkan — Gemma-4 12B (`100% VRAM`) & Qwen3-8B

Running **dense models completely inside the Arc B580's 12 GB VRAM** via `llama.cpp`'s Windows Vulkan backend is fast, simple, and requires zero SYCL/oneAPI setup.

## Big Win: Upgrading `b13171` → `b13708` + Asymmetric KV Cache

Tested with **`culturerevolt/gemma-4-12b-heretic-abliterated-GGUF`** → `gemma-4-12b-heretic-Q4_K_M.gguf` (`7,381,382,496` B / `6.87 GiB`, SHA-256 `6c4067ea0210d2367b2dbdd460d2dd86032a9b6e8dcbe03b83a3ea0a0a16dbee`) at **32K context**, 100% VRAM on `Vulkan0`.

Official `llama.cpp` archive tested: `llama-b13708-bin-win-vulkan-x64.zip` (`1.2.0-dev`, commit `237d04487`, `31,191,924` B, SHA-256 `0a3da03bb171c3e587044b727765617c1822f0198318dd86b9f4476a761bb680`).

### Comparison Table (`32K` Context, `-fa on -ngl 999`)

| Run | Build | `-ub` | KV (`-ctk` / `-ctv`) | Cold Load | Arc VRAM | Prose `tg` | `4K` NIAH `pp` (`3,077` tok) | NIAH `tg` | SSE TTFT | Gates |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|---|
| Baseline | `b13171` | `1024` | `q8_0` / `q8_0` | `16.37 s` | `9,639.7 MiB` | `40.05 tok/s` | `367.4 tok/s` | `36.61 tok/s` | `283.0 ms` | 5/5 |
| `G1` | `b13708` | `1024` | `q8_0` / `q8_0` | `19.31 s` | `9,578.1 MiB` | `41.18 tok/s` | `769.4 tok/s` | `36.89 tok/s` | `735.5 ms` | 5/5 |
| `G2` | `b13708` | `2048` | `q8_0` / `q8_0` | `12.69 s` | `10,003.3 MiB` | `41.08 tok/s` | `1,213.4 tok/s` | `35.63 tok/s` | `288.4 ms` | 5/5 |
| **`G3` (Winner)** | **`b13708`** | **`1024`** | **`q8_0` / `q4_0`** | **`13.72 s`** | **`9,433.9 MiB`** | **`41.13 tok/s`** | **`1,300.7 tok/s`** | **`37.25 tok/s`** | **`290.2 ms`** | **5/5** |

**Measured gains (`G3` vs `b13171` baseline):**
- **`3.54×` faster `4K` prefill** (`367.4 → 1,300.7 tok/s`, **`+254.0%`**)
- **`-205.8 MiB` VRAM** (`9,639.7 → 9,433.9 MiB`, leaving `~2.6 GiB` headroom on a 12 GB card)
- **`+2.7%` prose decode** (`40.05 → 41.13 tok/s`) and highest NIAH decode (`37.25 tok/s`)
- **`-2.65 s` cold load** (`16.37 → 13.72 s`)
- All **5/5 quality gates** passed (math parity `391`, prose 0 loops, `4K` NIAH exact recall, structured tool calling, SSE streaming).

### Reference: `Qwen3-8B Q4_K_M` (`100% VRAM`, `32K`)
For raw speed when an 8B model is enough (`b13171`, `Vulkan0`, `4.68 GiB` VRAM):
- Prefill (`pp`): **`822.5 tok/s`**
- Decode (`tg`): **`63.8 tok/s`**

---

## Sanitized Launch Command (PowerShell)

Replace `<MODEL_PATH>` with your GGUF path:

```powershell
.\llama-server.exe `
  -m "<MODEL_PATH>\gemma-4-12b-heretic-Q4_K_M.gguf" `
  --device Vulkan0 `
  -ngl 999 `
  -c 32768 `
  -b 2048 `
  -ub 1024 `
  -fa on `
  -ctk q8_0 `
  -ctv q4_0 `
  -np 1 `
  --reasoning-budget 0 `
  --jinja `
  --no-webui `
  --host 127.0.0.1 `
  --port 8080
```

> **Tip:** If you have multiple GPUs, double-check which Vulkan device index maps to your Arc B580 (using `llama-server.exe --list-devices`) before setting `--device Vulkan0`. Remember our finding in [strata/mixed-gpu-windows.md](../strata/mixed-gpu-windows.md): do **not** layer-split across Arc B580 + an older NVIDIA card if the model fits in 12 GB VRAM.
