# Intel Arc B580 (12 GB, Windows) — Guia Prático de IA Local

*Read in English: [README.md](README.md)*

Anotações práticas, benchmarks em hardware real, flags que funcionaram, workflows de vídeo no ComfyUI e pequenos scripts auxiliares para rodar **LLMs locais e geração de vídeo em uma Intel Arc B580 (12 GB GDDR6, `bmg-g21`) no Windows 11**.

> **Sobre Este Repositório — Leia Primeiro**
>
> Eu **não sou programador** e ainda estou **aprendendo a usar o GitHub**. Trago criatividade, ideias e curiosidade, e uso ferramentas de IA para montar scripts, executar testes reproduzíveis e documentar o que realmente aconteceu na minha placa Arc B580.
>
> A finalidade deste repositório é simples: **ajudar e ser ajudado**.
> - **Para ajudar:** Quase todos os benchmarks oficiais focam em placas NVIDIA ou placas profissionais de 32 GB (como a Arc Pro B70). Aqui compartilho as flags, hashes e armadilhas reais que enfrentei na Arc B580 de 12 GB para economizar o tempo de outras pessoas.
> - **Para ser ajudado:** Desenvolvedores e outros donos de Arc B580 são muito bem-vindos para corrigir erros, sugerir ajustes melhores ou ajudar a responder os pontos listados em [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md).
>
> **Expectativa de suporte:** Como ainda não tenho competência técnica para prestar suporte, **não consigo tirar dúvidas individuais nem resolver problemas de instalação no PC de terceiros**. Para bugs nos motores ou dúvidas gerais, use os rastreadores oficiais listados em [CONTRIBUTING.md](CONTRIBUTING.md).

---

## Tabela Rápida de Benchmarks Verificados (Windows 11, Arc B580 12 GB)

Resumo da bancada: `Intel Arc B580 12 GB (bmg-g21, 456 GB/s)` · driver `32.0.101.9261 WHQL` · `Intel Xeon E5-2698 v4` (20c/40t, AVX2+FMA+F16C, sem AVX-512) · `63,85 GiB DDR4-2400`. Metodologia completa em [methodology.md](methodology.md).

| Motor / Backend | Modelo e Quantização | Configuração Principal | Prefill (`pp`) | Decode (`tg`) | Qualidade / Notas |
|---|---|---|---:|---:|---|
| **Strata `0.1.94`** (`v0.2.42`, SYCL) | `NemoChonk-Nano-95B-A7B GSQ-RCO IQ3_XXS` | `64K`, `NCSY_CPU_MOE=1`, `NCSY_STAGE_PINNED=1`, `NCSY_CPU_THREADS=24`, `--reserve-gib 0.25` | `456,5 tok/s` (`5.7K`) | `20,9` prosa / `19,3` código / `35,0` curto | **6/6 testes**, `0` leituras de SSD (`2.101` VRAM + `12.235` RAM pinada); `128K` limpo em `20,5 tok/s` |
| **Strata `0.1.89-p0`** (SYCL, afinidade corrigida) | `Qwen4-35B-A3B GSQ-RCO IQ3_XXS` | `16K–1M`, `--kv int8`, `--vram-reserve-mib 768`, `dflash2_bf16sel`, `--cpu-experts 8` | `1.365–1.591 tok/s` (`16K–128K`) · `345 tok/s` (`1M`) | `136,7 tok/s` (`16K`) · `72,0 tok/s` (`1M`) | **18/18 NIAH exatos** até `1.014.998` tokens reais; `>=890 MiB` VRAM livre (*veja o aviso abaixo!*) |
| **`llama.cpp` `b13708`** (Windows Vulkan) | `Gemma-4 12B Heretic Q4_K_M` | `32K`, 100% VRAM (`9,43 GiB`), `-ctk q8_0 -ctv q4_0 -ub 1024 -fa on` | `1.300,7 tok/s` (`4K`, **3,54×** vs `b13171`) | `41,13 tok/s` prosa / `37,25` NIAH | **5/5 testes**, `290,2 ms` SSE TTFT |
| **`llama.cpp` `b13171`** (Windows Vulkan) | `Qwen3-8B Q4_K_M` | `32K`, 100% VRAM (`4,68 GiB`) | `822,5 tok/s` | `63,8 tok/s` | Base leve e muito rápida 100% em VRAM |
| **ComfyUI + PyTorch `2.14.1+xpu`** | `Wan 2.2 TI2V-5B fp16` + `FastWanFullAttn` (4-step) | `--reserve-vram 3.0`, `wan2.2_vae` | — | `1,01–3,18 s/it` (vs `37,38 s/it` GGUF Q6_K) | `480×832×49f`: T2V **`45,9 s`**, I2V **`37,1 s`**; `704×1280×49f`: **`68,6 s`** |
| **ComfyUI + PyTorch `2.14.1+xpu`** | `Wan 2.2 A14B Q4_K_M` + `LightX2V` (4-step) | `--reserve-vram 3.0`, `wan_2.1_vae` | — | `18,5 / 17,9 s/it` | `480×832×49f`: **`214,1 s`** (`10,8 GiB` VRAM pico), qualidade cinema |

> **Atualização do NemoChonk (Strata v0.2.45 / motor 0.1.97):** [O mantenedor do Strata confirmou](https://github.com/Niko1221/Strata/issues/11668#issuecomment-8185299981) que a coexecução dos experts na CPU passou a ser habilitada automaticamente nesse caminho do NemoChonk em placas Arc de 12 GB, com base nos nossos testes na B580. Os números e flags manuais deste guia são medições históricas da v0.2.42 (motor 0.1.94), não novos benchmarks da versão.

> **Aviso Importante de Qualidade no Strata:** No Qwen4 `q4_lite` SYCL, nossa bateria de 16 casos (`temp=0`) fez `8/16` (determinístico `CABD`×3) no `0.1.84` limpo e `9/16` com patches comunitários, mas caiu para `6/16` (YaRN 1M) / `2/16` (sem YaRN) / `4/16` (`STRATA_DETERMINISTIC=1`) e ficou não-determinística no `0.1.93` oficial. Ainda não testamos a `v0.2.43` (`0.1.95`). Detalhes em [strata/qwen4-35b-16k-to-1m.md](strata/qwen4-35b-16k-to-1m.md) e [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md).

---

## Onde Encontrar Cada Guia

Os guias técnicos detalhados estão escritos em **inglês** para facilitar a colaboração com mantenedores e a comunidade global, com este resumo em português:

- **[methodology.md](methodology.md)** — Hardware, drivers, critérios de qualidade e processo de validação assistido por IA.
- **[OPEN_QUESTIONS.md](OPEN_QUESTIONS.md)** — Pontos em aberto onde a comunidade pode ajudar de volta.
- **[CONTRIBUTING.md](CONTRIBUTING.md)** — Como compartilhar benchmarks, correções ou respostas (e onde buscar suporte oficial).
- **[strata/nemochonk-95b-12gb.md](strata/nemochonk-95b-12gb.md)** — Como subir de `6,7–8,4` para `19,3–20,9 tok/s` (`35,0` curto) sem leitura de SSD na B580 12 GB.
- **[strata/qwen4-35b-16k-to-1m.md](strata/qwen4-35b-16k-to-1m.md)** — Escada de contexto `16K` a `1M`, ganho do cache de prefixo (~42×), `--spec 8` e alerta `0.1.84 → 0.1.93`.
- **[strata/mixed-gpu-windows.md](strata/mixed-gpu-windows.md)** — Arc B580 + NVIDIA antiga no Windows: falha de detecção, por que dividir camadas piora e uso de dois servidores com afinidade separada.
- **[strata/patches/0001-pool-respect-windows-process-affinity.patch](strata/patches/0001-pool-respect-windows-process-affinity.patch)** — Patch C++ testado para `pool.cpp` respeitar `SetProcessAffinityMask` no Windows.
- **[llama-cpp-vulkan/gemma4-12b-100pct-vram.md](llama-cpp-vulkan/gemma4-12b-100pct-vram.md)** — `b13708` + KV assimétrico (`-ctk q8_0 -ctv q4_0`) com **3,54×** mais velocidade de prefill 4K.
- **[comfyui-xpu-video/wan22-b580-guide.md](comfyui-xpu-video/wan22-b580-guide.md)** — Solução do travamento do `WanVAE` (`--reserve-vram 3.0`), `fp16` nativo vs GGUF, armadilha `384×224`, pares de VAE e [workflows JSON](comfyui-xpu-video/workflows/).
- **[tools/arc_telemetry.py](tools/arc_telemetry.py)** — Monitor somente leitura de VRAM/uso da Arc B580 no Windows via Performance Counters (sem precisar de `nvidia-smi`).
- **[tools/quick_quality_bench.py](tools/quick_quality_bench.py)** — Teste rápido de 4 critérios (paridade `391`, NIAH curto, streaming SSE e JSON) para qualquer servidor compatível com OpenAI.

---

## Aviso Legal e Licença

- **Notas independentes da comunidade:** Sem afiliação com Intel, `Niko1221/Strata`, `ggml-org/llama.cpp` ou ComfyUI.
- **Sem redistribuição de pesos ou binários:** Apenas documentação, hashes `SHA-256`, workflows sanitizados, um patch pequeno e scripts Python independentes. Baixe modelos e executáveis sempre das fontes oficiais.
- **Licença:** [MIT License](LICENSE).
