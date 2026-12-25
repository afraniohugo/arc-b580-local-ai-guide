# ComfyUI + Wan 2.2 Video on Intel Arc B580 (12 GB, Windows XPU)

Tested stack: **ComfyUI** + **PyTorch `2.14.1+xpu`** on Windows 11 (`Intel Arc B580 12 GB`, driver `32.0.101.9261 WHQL`).

## 5 Hard-Won Arc B580 Lessons (Read Before Running!)

1. **Always pass `--reserve-vram 3.0` to ComfyUI on Intel Windows.**
   - On Intel Windows, `comfy-aimdo` / dynamic VRAM is unavailable. Without `--reserve-vram 3.0`, Wan 2.2 kept `8,973 MiB` pinned and stalled `WanVAE` for **>200 seconds**.
   - With `--reserve-vram 3.0`, ComfyUI cleanly evicted `4,435–4,630 MiB` before loading `WanVAE` (`1,344 MiB` on `xpu:0`) and finished decoding smoothly.
2. **Use native `fp16` — NOT GGUF — for Wan 2.2 TI2V-5B on XPU.**
   - `UnetLoaderGGUF Q6_K` ran at **`37.38 s/it`** (`369.3 s` total for 4 steps) due to GGUF dequantization overhead.
   - Native **`fp16`** (`wan2.2_ti2v_5B_fp16.safetensors`) ran at **`1.01–3.18 s/it`** — over **10× to 35× faster** per step!
3. **Distilled 4-step LoRAs break at tiny resolutions (`384×224`)!**
   - Both `Turbo` and `FastWanFullAttn` produced abstract/crosshatch artifacts at `384×224`.
   - At near-native resolutions (`480×832` and `704×1280`), the exact same 4-step LoRA produced crisp, photorealistic video.
4. **Match the VAE strictly to the model size:**
   - **Wan 2.2 TI2V-5B** → `wan2.2_vae.safetensors` **only**.
   - **Wan 2.2 A14B** → `wan_2.1_vae.safetensors` **only**.
5. **`Wan 2.2 A14B Q4_K_M` fits `49` frames cleanly, not `81` frames.**
   - `480×832 × 49f @ 16fps` finished cleanly in **`214.1 s`** (`10.8 GiB` peak VRAM, partial offload).
   - Pushing to `81f` hit attention overflow (**`156.46 s/it`**) and was cancelled. See [OPEN_QUESTIONS.md](../OPEN_QUESTIONS.md#6-comfyui-wan-22-a14b-at-81-frames-on-12-gb-xpu).

---

## Verified Benchmark Results (`--reserve-vram 3.0`)

| Run | Model & LoRA | Resolution × Frames @ FPS | Steps / CFG | ComfyUI Exec (Wall) | Sampling | Peak VRAM | Visual QA |
|---|---|---|---:|---:|---:|---:|---|
| Legacy ref | `5B` (20-step, no LoRA) | `384×224 × 17f @ 16fps` | `20 / 5` | `440.5 s` total | — | — | Legacy baseline |
| `F0` | `5B fp16` + `Turbo` LoRA | `384×224 × 17f @ 16fps` | `4 / 1` | `81.0 s` (`81.9 s`) | `1.11 s/it` | `10,884 MiB` | FAIL (artifacts at low res) |
| `F1` | `5B fp16` + `FastWanFullAttn` | `384×224 × 17f @ 16fps` | `4 / 1` | `39.6 s` (`45.7 s`) | `1.01 s/it` | `11,025 MiB` | FAIL (crosshatch at low res) |
| **`F2` (T2V)** | **`5B fp16` + `FastWanFullAttn`** | **`480×832 × 49f @ 24fps`** | **`4 / 1`** | **`43.3 s` (`45.9 s`)** | **`1.62 s/it`** | **`11,375 MiB`** | **PASS** (clean photorealistic) |
| **`F3` (T2V 720p)** | **`5B fp16` + `FastWanFullAttn`** | **`704×1280 × 49f @ 24fps`** | **`4 / 1`** | **`64.8 s` (`68.6 s`)** | **`3.18 s/it`** | **`11,309 MiB`** | **PASS** (sharp 720p vertical) |
| **`F4` (I2V)** | **`5B fp16` + `FastWanFullAttn`** | **`480×832 × 49f @ 24fps`** | **`4 / 1`** | **`33.7 s` (`37.1 s`)** | **`1.54 s/it`** | **`11,171 MiB`** | **PASS** (smooth dolly-in) |
| **`W3a` (Cinema)** | **`A14B Q4_K_M` + `LightX2V`** | **`480×832 × 49f @ 16fps`** | **`4 / 1` (`2+2`)** | **`210.4 s` (`214.1 s`)** | **`18.5 / 17.9 s/it`** | **`10,815 MiB`** | **PASS** (cinema, zero flicker) |
| `W3b` | `A14B Q4_K_M` + `LightX2V` | `480×832 × 81f @ 16fps` | `4 / 1` (`2+2`) | Cancelled | `156.46 s/it` | — | Attention overflow at `81f` |

---

## PyTorch `2.14.1+xpu` Microbenchmarks on Arc B580

- `matmul 4096×4096`: `fp16` **`1.33 ms`** (~`103.3 TFLOPS`) | `bf16` **`1.31 ms`** (~`104.9 TFLOPS`)
- `conv3d`: `xpu fp16` `196.2 ms` | `xpu bf16` `238.5 ms` | `cpu fp32` `82.2 ms`
- `Wan 2.2 VAE (384×224×17)`: `xpu fp16` **`6.91 s`** | `xpu bf16` `7.23 s` | `cpu fp32` `40.30 s` (**`5.8×` faster on XPU**)

---

## Sanitized ComfyUI Workflows (API Format)

- **[workflows/wan22_5b_fp16_fastwan_vertical_t2v.json](workflows/wan22_5b_fp16_fastwan_vertical_t2v.json)** — `480×832 × 49f` T2V (4-step `FastWanFullAttn`, `wan2.2_vae`).
- **[workflows/wan22_5b_fp16_fastwan_vertical_i2v.json](workflows/wan22_5b_fp16_fastwan_vertical_i2v.json)** — `480×832 × 49f` I2V (replace `example_reference.png` in your ComfyUI `input/` folder).
- **[workflows/wan22_a14b_lightx2v_4step_cinema.json](workflows/wan22_a14b_lightx2v_4step_cinema.json)** — `480×832 × 49f` A14B High/Low `Q4_K_M` (`LightX2V` 4-step, `wan_2.1_vae`).

## Verified Model Checksums (Apache-2.0, Download From Official Sources)

| Filename | Size (Bytes) | SHA-256 |
|---|---:|---|
| `umt5-xxl-encoder-Q5_K_M.gguf` | `4,145,878,880` | `eaea358bb438c5d211721a4feecc162000e3636e9cb96f51e216f1f44ebd12ce` |
| `Wan2_2-TI2V-5B-Turbo-Q6_K.gguf` | `4,216,494,816` | `bca1319bae8783c6e7663d82f7b929e1c009961260766ce1f0f60dfd65c29de6` |
| `Wan22_TI2V_5B_Turbo_lora_rank_64_fp16.safetensors` | `332,348,584` | `0ace5244e3d1256f884662c261b017249796cf5b95f05d5ed93cc02a478967b8` |
| `Wan2_2_5B_FastWanFullAttn_lora_rank_128_bf16.safetensors` | `660,874,456` | `79290493711b022e1c6e655d803715cd8a91a75cdb139856cad46f354e2f681c` |
| `Wan2.2-T2V-A14B-HighNoise-Q4_K_M.gguf` | `9,650,090,496` | `e0c490c6e316fd91ff52034e4ca66b825717e33ff11624585c0ccfcb5d410c59` |
| `Wan2.2-T2V-A14B-LowNoise-Q4_K_M.gguf` | `9,650,090,496` | `091a5bae02e14aa016bc9b10a7892efda4c629346b81c5dcebbe30ea2ac8923a` |
| `wan2.2_t2v_A14b_high_noise_lora_rank64_lightx2v_4step_1217.safetensors` | `613,518,320` | `89003385f8a9d53ba58fd6ede647fdc90292e8568a54683fcfe6db5556a31769` |
| `wan2.2_t2v_A14b_low_noise_lora_rank64_lightx2v_4step_1217.safetensors` | `613,518,320` | `4df7c206f3189472da2f92c0a42dcf308f04433d9c14302d08d56e99a3f51322` |
