# AGENTS.md — llama-rpc-worker-ampere

Guidance for AI agents (and humans) working in this repo. Read `_discovery/` notes first if they
exist: they live one level up, at `../_discovery/` (workspace root, outside the git repo):
`SUMMARY.md` (map), `FINDINGS.md` (evidenced issues), `ROADMAP.md` (ordered work + verification recipes).

## What this is

Prebuilt Docker image of the **llama.cpp RPC server** (`ggml-rpc-server`, CUDA) so a second machine's
GPU joins inference as a remote peer. The image exists for one reason: **version lockstep** with the
Windows `llama-server.exe` coordinator (llama.cpp build `b13721`, commit `9835ebd03`) — mismatched
builds crash RPC connections. Deployment: worker container on Linux (Docker/TrueNAS SCALE) listening on
TCP 50052; coordinator on Windows with `--rpc <worker>:50052`. A Windows monitoring kit
(`hw-metrics.py` + `monitor.html` + bat files) and a benchmark harness (`benchmark/`) come along.

## Layout

- `VERSION` — **the single source of the llama.cpp pin** (e.g. `b13721`). The Dockerfile clones that
  tag; CI derives the published image tag from it (the Hub repo name is fixed:
  `id0ntplaygam3s/llama-rpc-worker-ampere`). Bump it in exactly one place.
- `Dockerfile` — two-stage build (CUDA 12.4 devel → runtime). Builds with `-DGGML_CUDA_NO_VMM=ON` so
  the binary carries **no libcuda dependency** (hard rule 6); clones llama.cpp at the `VERSION` tag;
  builds only `ggml-rpc-server`. The old hand-written driver-API stub is gone — do not reintroduce it.
- `README.md` — user-facing docs + committed benchmark results.
- `hw-metrics.py`, `monitor.html`, `serve-dual-gpu-With-Monitoring.bat` — Windows-side monitoring kit.
  The bat files are **templates with `C:\path\to\...` placeholders** — never "fix" them to local paths.
- `benchmark/` — `bench.py` (stdlib-only driver), `generate-charts.py` (matplotlib), bat runners,
  committed `results-*.csv` + chart PNGs. **The CSVs and PNGs are results data, not build artifacts** —
  regenerate charts via `generate-charts.py`; keep the `#` context headers when editing CSVs.
- `.github/workflows/build.yml` — reads `VERSION`; builds on PRs touching `Dockerfile`/`VERSION`
  (validation only), pushes `id0ntplaygam3s/llama-rpc-worker-ampere:{latest,<VERSION>}` to Docker Hub on
  `master` pushes or manual dispatch; runs the docs-lockstep and libcuda sanity gates; after a
  successful publish, cuts a GitHub release tagged with the pin (create-or-edit).
- `.github/workflows/auto-update.yml` — weekly (Sunday) + manual dispatch: resolves the newest
  upstream `b`-tag, rewrites the pin via `scripts/bump-version.py`, opens the bump PR on
  `auto/bump`, squash-merges it when the PR build is green, then waits for the publish build.
  The sanctioned external caller (rule 5).
- `scripts/bump-version.py` — rewrites `VERSION` + every live doc reference when the pin moves
  (`--to TAG --to-commit SHA`; `--check` is the drift gate build.yml runs; `--dry-run` previews).
  Historical README lines (origin story, benchmark row) are guarded, not rewritten.
- `CONTRIBUTING.md`, `.github/PULL_REQUEST_TEMPLATE.md`, `.gitignore` — repo standards added
  2026-12-24: contribution process, PR checklist, ignore rules (Python caches, bench.py scratch CSVs).
- `LICENSE` — **PolyForm Noncommercial 1.0.0**. Non-commercial use only; don't suggest relicensing
  without the owner.

## Build / verify

There is no test suite, linter config, or package manifest. What exists:

- `docker build -t llama-rpc-worker-ampere .` — full image build (~30+ min, CUDA compile; no GPU needed to build).
- `python3 -m py_compile hw-metrics.py benchmark/bench.py benchmark/generate-charts.py` — cheap syntax check.
- `python3 scripts/bump-version.py --to "$(cat VERSION)" --check` — docs-lockstep gate (what CI
  runs); `--to <new-tag> --to-commit <sha> --dry-run` previews a pin bump.
- `python3 benchmark/bench.py --help` / `compare a.csv b.csv` — harness sanity (compare needs a running
  llama-server only for actual benchmarking).
- `python3 benchmark/generate-charts.py` — regenerates the two PNGs from the CSVs (needs matplotlib).
- Post-build sanity (no GPU needed): `docker run --rm --entrypoint sh <image> -c 'ldd /usr/local/bin/ggml-rpc-server'`
  — every lib must resolve, and `readelf -d` (host-side, via `docker cp`; readelf is not in the
  runtime image) must show no **bare** `libcuda.so`/`libcuda.so.1` NEEDED entry (hard rule 6; the
  `/usr/local/cuda/lib64/stubs/libcuda.so` entry is expected). CI runs this gate automatically.
- CI builds PRs touching `Dockerfile`/`VERSION` (validation only) and publishes to Docker Hub on
  `master` pushes / manual dispatch / the weekly auto-update — **never trigger or simulate a push
  to master lightly**; those edits on master publish an image.

## Before opening a PR

- `python3 -m py_compile hw-metrics.py benchmark/bench.py benchmark/generate-charts.py` passes.
- If `Dockerfile` or `VERSION` changed: full `docker build` plus the post-build `ldd`/`readelf`
  checks above (no `libcuda` NEEDED). Never merge on assumption — CI publishes on `master` pushes
  touching those files.
- Docs updated if config, API or UI changed; relative links and anchors resolve.
- Benchmark CSV/PNG changes: methodology unchanged or the matrix re-run; charts regenerated via
  `benchmark/generate-charts.py`; `#` headers kept.
- No secrets, tokens, or real hostnames/IPs in the diff.
- PR template filled in (`.github/PULL_REQUEST_TEMPLATE.md`).

## Commits and PR titles

- Format: `<area>: <what>`, imperative mood, ≤ 72 characters. Areas in use: `build`, `ci`, `fix`,
  `docs`, `chore`; use `feat` for a new user-facing capability.
- Bodies only when they add durable context (rationale, trade-offs) — no test-run narration, no
  counts, no temporary state.
- No opaque suffixes that reference docs outside the repo (`(F#)`/`(V#)` style): future readers
  cannot resolve them. Put `_discovery/` references in PR bodies or in this file instead.
- Merge commits keep GitHub's default subject (`Merge pull request #N ...`).

## Pull request description

Use the template (`.github/PULL_REQUEST_TEMPLATE.md`): what/why, type of change, checklist
(checks run, docs updated if config/API/UI changed, benchmark-data handling, no secrets), notes
for reviewers. Branch from `master`, PR against `master`; squash- or rebase-merge (linear history
is enforced); resolve conversations before merging.

## Documentation routing

| Topic | Where |
|---|---|
| User-facing docs + benchmark results | `README.md` — front door (applies-to, quick start, hardware, usage); the benchmark deep-dive stays here by decision (2026-12-24) |
| Contribution process | `CONTRIBUTING.md` |
| Agent guidance + hard rules | `AGENTS.md` (this file) |
| PR checklist | `.github/PULL_REQUEST_TEMPLATE.md` |
| Benchmark results data | `benchmark/results-*.csv` + chart PNGs (regenerate via `generate-charts.py`) |
| Working notes (findings, roadmap) | `../_discovery/` — outside the repo, never commit |
| Pin-bump tooling | `scripts/bump-version.py` + `.github/workflows/auto-update.yml` |

There is no `docs/` tree by design: for a 15-file repo, light-touch documentation was the agreed
standard (2026-12-24 audit). Don't create one without the owner.

## Releases

Every Docker Hub publish also cuts a **GitHub release tagged with the VERSION pin** (e.g.
`b13721`), created by `build.yml` after a successful publish — create-or-edit, so re-publishing
the same pin updates the release instead of failing. Owner-approved 2026-12-26; this supersedes
the 2026-12-24 "no releases of its own" decision (there is still no changelog or repo-internal
versioning). The publish itself is triggered by pushes to `master` touching `Dockerfile`/`VERSION`,
by manual dispatch, or by the weekly `auto-update.yml` (bump PR → merge on green → publish).
Never trigger a publish without explicit owner approval — the weekly auto-update publish (and its
release) is pre-approved (2026-12-26); anything else needs a fresh ask.

## Hard rules

1. **Never bump the llama.cpp pin (`VERSION`) casually.** The pin must stay in lockstep with the Windows
   coordinator build, or RPC breaks. It is single-sourced from `VERSION` (Dockerfile clone + CI tags both
   read it; FINDINGS F9, resolved 2026-12-24) — but the live docs mention the pin too, so a bump
   rewrites them via `scripts/bump-version.py` (exactly what `auto-update.yml` does weekly; the
   historical README lines are guarded). A bump means a rebuild.
2. **CUDA arch is sm_86 only** (`CMAKE_CUDA_ARCHITECTURES=86` in the Dockerfile, no PTX). The image
   does NOT run on RTX 40/50, H100, or A100 — don't write or "fix" docs claiming broader support
   (FINDINGS F1; README was corrected to match on 2026-12-24). Widening the arch list is an owner
   decision with re-test cost.
3. **CUDA 12.4 base is deliberate** (README: newer toolkits caused forward-compat errors on the
   RTX 3070 worker's host driver). Don't upgrade the base image without discussing it.
4. **No model-server starts / GPU-heavy runs without asking the owner** — local LLMs hold RAM/VRAM.
   Verification recipes that need a live llama-server are queued in `../_discovery/ROADMAP.md` §0.
5. **No external service calls without asking** (GitHub API/releases, Docker Hub pulls, clones, …).
   The 2026-12-24 verification round and the standards work (history rewrite + standards PR) were
   explicitly owner-approved; ask before the next round. Standing exception (owner-approved
   2026-12-26): `auto-update.yml` queries the upstream releases API and Docker Hub once per run —
   it is the sanctioned external caller, no per-run approval needed.
6. **Keep the binary free of libcuda.** The build uses `-DGGML_CUDA_NO_VMM=ON` (2026-12-24, FINDINGS
   F6/V3): VMM is the only driver-API user and is de-facto unused by this workload, so the binary links
   no `CUDA::cuda_driver` at all; the driver is loaded at runtime by libcudart via
   nvidia-container-toolkit. Don't re-add the old driver stub or re-enable VMM without owner testing on
   the worker fleet. After any build-affecting change, confirm with `readelf -d`: no libcuda NEEDED.
7. Don't commit secrets; the workflow references GitHub secrets only. Don't print token values.
8. Repo is licensed PolyForm Noncommercial — keep contributions/issues advice consistent with that.
9. **Agents land changes through pull requests only** — never push `master` directly and never
   force-push (owner-gated; the 2026-12-24 rewrite force-push was explicitly approved). Linear
   history is enforced on `master`: PRs squash- or rebase-merge.

## Known state (updated 2026-12-26)

- 2026-12-26: **rename complete + Hub metadata set** — GitHub and Hub repos are both now
  `llama-rpc-worker-ampere` (GitHub rename = free redirects; Hub has no rename feature, so the
  CI push auto-created the new repo and the old `llama-rpc-worker` was deleted). Hub
  `description` + `full_description` were set via the API: the `DOCKERHUB_TOKEN` PAT was
  temporarily upgraded in place to "Repo Read, Write, Delete" (`repo:admin` — the only level
  allowing metadata writes; Hub PAT permissions are editable and the token value never
  changes), then reverted to "Repo Read & Write" (least privilege; CI push re-verified).
  Future Hub metadata edits need the bump again. The metadata lives on Hub only; `README.md`
  mirrors it in-repo.
- 2026-12-26: **README badges + GitHub releases** — badge block (CI, Docker Pulls, pin version,
  license) mirroring the waypoint style; `build.yml` now cuts a GitHub release tagged with the
  VERSION pin after every publish (owner-approved; supersedes the "no releases" decision).
- 2026-12-26: **Hub description step dropped** — the best-effort step failed on every run:
  Hub v2 wants `full_description`, not `description` (auth was fine all along: basic-auth
  PATCH with `full_description` = 200). The repo description is set manually on Hub;
  `README.md` mirrors it in-repo.
- 2026-12-26: **auto-update landed** — `auto-update.yml` (weekly + dispatch) bumps the pin to the
  newest upstream `b`-tag via `scripts/bump-version.py`, PRs on `auto/bump`, self-merges on a green
  PR build, then waits for the publish. Owner-verified decisions: tracking line = newest `b`-tag
  prerelease (stable `v*` not tracked); merge policy = auto-merge on green. build.yml gained a
  `pull_request` build (no push), the docs-lockstep gate, the libcuda sanity gate, and a best-effort
  Docker Hub description step.
- 2026-12-24: **history rewrite landed** — message-only (26 subjects brought into the `<area>:`
  convention; opaque `(F#)`/`(V#)` suffixes dropped), 37 commits, final tree byte-identical;
  mirror backup kept outside the repo. Pre-rewrite SHAs (e.g. `0dc935a`) are gone — cite new ones.
- 2026-12-24: **standards round** (branch `chore/repo-standards` → PR against `master`):
  `.gitignore`, `CONTRIBUTING.md`, PR template, README front door (applies-to line, quick start,
  contributing pointer), and the template merge into this file.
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
- Commits and PRs: see *Commits and PR titles*, *Before opening a PR*, and *Pull request description*.
