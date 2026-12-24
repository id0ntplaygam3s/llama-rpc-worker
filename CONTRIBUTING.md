# Contributing

The llama.cpp RPC worker image and its tooling. One purpose: keep the RPC worker in
**version lockstep** with the Windows `llama-server.exe` coordinator — see
[README](README.md) ("Why this image").

## Ground rules

- The project is licensed [PolyForm Noncommercial 1.0.0](LICENSE). Contributions and
  issue/PR advice must stay compatible with it.
- Changes that affect version lockstep — the `VERSION` pin, CUDA arch list, CUDA base
  image — are owner decisions. Open an issue to discuss before opening a PR.
- AI agents working in this repo must also follow [AGENTS.md](AGENTS.md).

## Setup

There is no package manifest and no test suite. You need:

- **Docker** — to build the image (~30 min CUDA compile; no GPU required to build).
- **Python 3** — the scripts are stdlib-only; chart regeneration needs `matplotlib`.

## Verify before you open a PR

Cheap checks (run these always):

```bash
python3 -m py_compile hw-metrics.py benchmark/bench.py benchmark/generate-charts.py
python3 benchmark/bench.py --help
```

If you changed `Dockerfile` or `VERSION`:

```bash
docker build -t rpc-b11869 .
docker run --rm --entrypoint sh rpc-b11869 -c 'ldd /usr/local/bin/ggml-rpc-server'
docker run --rm --entrypoint sh rpc-b11869 -c 'readelf -d /usr/local/bin/ggml-rpc-server'
```

Every library must resolve, and the `readelf -d` output must show **no** `libcuda`
NEEDED entry (empty `grep -i libcuda` = pass). Note: pushes to `master` touching
`Dockerfile`/`VERSION` publish the image to Docker Hub via CI — docs-only changes
never trigger it.

For docs changes, check that relative links and anchors resolve.

## Commits and pull requests

- Subject format: `<area>: <what>`, imperative mood, ≤ 72 characters. Areas in use:
  `build`, `ci`, `fix`, `docs`, `chore` (use `feat` for new user-facing capability).
  Bodies only when they add durable context.
- Branch from `master` and open a PR against `master` — don't push to `master`
  directly. Branch protection requires linear history and blocks force-pushes.
- PRs are squash- or rebase-merged. Fill in the PR template and resolve conversations
  before merging.
- One logical change per PR where practical.

## Benchmark data

`benchmark/results-*.csv` and the chart PNGs are results data referenced by the README,
not build artifacts. The methodology is fixed (seed 42, prompt cache off, `ignore_eos`,
temperature 0, server-reported timings, 5 runs): changing `bench.py` semantics
invalidates the committed results — re-run the matrix or clearly label new CSVs.
Regenerate charts with `python3 benchmark/generate-charts.py`; keep the `#` context
headers when editing CSVs. Scratch CSVs are gitignored; `git add -f` only for
deliberate new results files.
