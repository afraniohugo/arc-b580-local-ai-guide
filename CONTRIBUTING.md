# Contributing (And How We Help Each Other)

Thank you for checking out this repository!

Please remember the spirit of this project: **I am not a programmer and I am new to GitHub.** I use AI tools to test ideas on my real Intel Arc B580 (12 GB, Windows 11) and share what works so others can benefit — and so more experienced folks can help spot mistakes or better ideas.

## Great Ways to Contribute

1. **Share an Arc B580 benchmark or better flag** using the [Share Benchmark](.github/ISSUE_TEMPLATE/share-benchmark.yml) form.
2. **Answer an item in [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md)** or point out an error in our docs/scripts using the [Fix or Answer](.github/ISSUE_TEMPLATE/answer-or-fix.yml) form.
3. **Open a small, focused Pull Request** (typo fix, updated `v0.2.43` / `0.1.95` numbers, cleaner command flags, or improvements to `tools/`). If you open a PR, a short plain-language explanation of *what changed and what you tested* helps a lot.

## What Is Out of Scope

- **Personal PC troubleshooting / 1-on-1 tech support:** I do not have the background to debug individual driver conflicts, Python environments, or crashes on other machines.
- **Engine bugs and feature requests:** Please report those directly to the official repositories so the actual maintainers can fix them at the root:
  - Strata: https://github.com/Niko1221/Strata/issues
  - `llama.cpp`: https://github.com/ggml-org/llama.cpp/issues
  - ComfyUI: https://github.com/comfyanonymous/ComfyUI/issues

## Before Submitting Anything

- Remove personal paths, usernames, internal ports, tokens, and private logs.
- Never upload model weights (`.gguf`, `.safetensors`, `.pack`, `.strata`) or compiled binaries (`.exe`, `.dll`).
- Include your exact hardware, Windows/driver version, engine build version, flags/environment variables, and quality checks (e.g., math parity, NIAH, zero loops).
