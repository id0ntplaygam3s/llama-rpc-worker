# AGENTS.md — llama-rpc-worker

Guidance for AI agents (and humans) working in this repo. Read `_discovery/` notes first if they
exist: they live one level up, at `../_discovery/` (workspace root, outside the git repo):
`SUMMARY.md` (map), `FINDINGS.md` (evidenced issues), `ROADMAP.md` (ordered work + verification recipes).

## What this is

Prebuilt Docker image of the **llama.cpp RPC server** (`ggml-rpc-server`, CUDA) so a second machine's
GPU joins inference as a remote peer. The image exists for one reason: **version lockstep** with the
Windows `llama-server.exe` coordinator (llama.cpp build `b11869`, commit `d327bf1f0`) — mismatched
builds crash RPC connections. Deployment: worker container on Linux (Docker/TrueNAS SCALE) listening on
TCP 50052; coordinator on Windows with `--rpc <worker>:50052`. A Windows monitoring kit
(`hw-metrics.py` + `monitor.html` + bat files) and a benchmark harness (`benchmark/`) come along.

## Layout

- `VERSION` — **the single source of the llama.cpp pin** (e.g. `b11869`). The Dockerfile clones that
  tag; CI derives the image name/tags from it. Bump it in exactly one place.
- `Dockerfile` — two-stage build (CUDA 12.4 devel → runtime). Builds with `-DGGML_CUDA_NO_VMM=ON` so
  the binary carries **no libcuda dependency** (hard rule 6); clones llama.cpp at the `VERSION` tag;
  builds only `ggml-rpc-server`. The old hand-written driver-API stub is gone — do not reintroduce it.
- `README.md` — user-facing docs + committed benchmark results.
- `hw-metrics.py`, `monitor.html`, `serve-dual-gpu-With-Monitoring.bat` — Windows-side monitoring kit.
  The bat files are **templates with `C:\path\to\...` placeholders** — never "fix" them to local paths.
- `benchmark/` — `bench.py` (stdlib-only driver), `generate-charts.py` (matplotlib), bat runners,
  committed `results-*.csv` + chart PNGs. **The CSVs and PNGs are results data, not build artifacts** —
  regenerate charts via `generate-charts.py`; keep the `#` context headers when editing CSVs.
- `.github/workflows/build.yml` — reads `VERSION`; pushes `id0ntplaygam3s/rpc-<VERSION>:{latest,<VERSION>}`
  to Docker Hub; fires on pushes touching `Dockerfile` or `VERSION` (or manual dispatch).
- `LICENSE` — **PolyForm Noncommercial 1.0.0**. Non-commercial use only; don't suggest relicensing
  without the owner.

## Build / verify

There is no test suite, linter config, or package manifest. What exists:

- `docker build -t rpc-b11869 .` — full image build (~30+ min, CUDA compile; no GPU needed to build).
- `python3 -m py_compile hw-metrics.py benchmark/bench.py benchmark/generate-charts.py` — cheap syntax check.
- `python3 benchmark/bench.py --help` / `compare a.csv b.csv` — harness sanity (compare needs a running
  llama-server only for actual benchmarking).
- `python3 benchmark/generate-charts.py` — regenerates the two PNGs from the CSVs (needs matplotlib).
- Post-build sanity (no GPU needed): `docker run --rm --entrypoint sh <image> -c 'ldd /usr/local/bin/ggml-rpc-server'`
  — every lib must resolve, and `readelf -d` must show **no** `libcuda` NEEDED entry (hard rule 6).
- CI fires only on pushes touching `Dockerfile` or `VERSION` (or manual dispatch) and pushes to Docker Hub —
  **never trigger or simulate a push to master lightly**; those edits on master publish an image.

## Hard rules

1. **Never bump the llama.cpp pin (`VERSION`) casually.** The pin must stay in lockstep with the Windows
   coordinator build, or RPC breaks. It is single-sourced from `VERSION` (Dockerfile clone + CI tags both
   read it; FINDINGS F9, resolved 2026-12-24) — a bump means a rebuild, nothing else to edit.
2. **CUDA arch is sm_86 only** (`CMAKE_CUDA_ARCHITECTURES=86` in the Dockerfile, no PTX). The image
   does NOT run on RTX 40/50, H100, or A100 — don't write or "fix" docs claiming broader support
   (FINDINGS F1; README was corrected to match on 2026-12-24). Widening the arch list is an owner
   decision with re-test cost.
3. **CUDA 12.4 base is deliberate** (README: newer toolkits caused forward-compat errors on the
   RTX 3070 worker's host driver). Don't upgrade the base image without discussing it.
4. **No model-server starts / GPU-heavy runs without asking the owner** — local LLMs hold RAM/VRAM.
   Verification recipes that need a live llama-server are queued in `../_discovery/ROADMAP.md` §0.
5. **No external service calls without asking** (GitHub API/releases, Docker Hub pulls, clones, …).
   The 2026-12-24 verification round was explicitly owner-approved; ask before the next round.
6. **Keep the binary free of libcuda.** The build uses `-DGGML_CUDA_NO_VMM=ON` (2026-12-24, FINDINGS
   F6/V3): VMM is the only driver-API user and is de-facto unused by this workload, so the binary links
   no `CUDA::cuda_driver` at all; the driver is loaded at runtime by libcudart via
   nvidia-container-toolkit. Don't re-add the old driver stub or re-enable VMM without owner testing on
   the worker fleet. After any build-affecting change, confirm with `readelf -d`: no libcuda NEEDED.
7. Don't commit secrets; the workflow references GitHub secrets only. Don't print token values.
8. Repo is licensed PolyForm Noncommercial — keep contributions/issues advice consistent with that.

## Known state (updated 2026-12-24)

- The 2026-12-24 review follow-up round is complete: 7 commits on top of `0dc935a` on `master`
  (README F5, hw-metrics F2/F7, bench.py F8, monitor.html F3/V1, VERSION single-sourcing F9,
  NO_VMM stub removal F6/V3, this file) — pushed; CI published
  `id0ntplaygam3s/rpc-b11869:{latest,b11869}`.
- Findings status: F1 docs-fixed (multi-arch = owner decision), F2–F10 resolved or superseded.
  Detail + evidence: `../_discovery/FINDINGS.md`; queue: `../_discovery/ROADMAP.md`.
- Known nit (documented, deliberately not fixed): the binary's RUNPATH ends in an empty entry
  (`/usr/local/cuda/lib64:` = cwd, a CMake build-tree artifact). Harmless in-container; the
  build-tree rpath is what resolves libcudart/libcublas at runtime, so don't "fix" it by stripping
  rpath flags — that breaks the image.
- Optional owner-window items: sm_86 failure demo on RTX 50-series (V5), per-GPU loop in
  `hw-metrics.py` (F7 follow-up, needs matching `monitor.html` work).

## Conventions

- Small, readable, dependency-light on purpose: `bench.py` is stdlib-only by design — keep it that way.
- Windows tooling stays `.bat` + PowerShell one-liners; don't convert to Python/cross-platform unasked.
- Benchmark methodology is sacred-ish: fixed seed 42, `cache_prompt:false`, `ignore_eos`, temp 0,
  server-reported timings, 5 runs. Changing `bench.py` semantics invalidates committed results —
  re-run the matrix or clearly label new CSVs.
- Commit style: short imperative subject lines (see `git log`); docs changes say what changed.
