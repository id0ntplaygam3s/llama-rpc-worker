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
docker build -t llama-rpc-worker-ampere .
docker run --rm --entrypoint sh llama-rpc-worker-ampere -c 'ldd /usr/local/bin/ggml-rpc-server'
# readelf is not in the runtime image - copy the binary out and read it on the host:
cid=$(docker create llama-rpc-worker-ampere)
docker cp "$cid:/usr/local/bin/ggml-rpc-server" /tmp/ggml-rpc-server
docker rm "$cid" > /dev/null
readelf -d /tmp/ggml-rpc-server | grep NEEDED
```

Every library must resolve, and no NEEDED entry may be a **bare** `libcuda.so` /
`libcuda.so.1` soname (the `/usr/local/cuda/lib64/stubs/libcuda.so` entry is expected —
it is the bundled stub, not the driver). `grep -i libcuda` is too loose: it matches
`libcudart` and the stubs path. Note: CI builds PRs touching `Dockerfile`/`VERSION`
(validation only) and publishes on `master` pushes — docs-only changes never publish.

If you changed the pin (`VERSION`), the live docs must move with it:

```bash
python3 scripts/bump-version.py --to <new-tag> --to-commit <sha> --dry-run   # preview
python3 scripts/bump-version.py --to "$(cat VERSION)" --check                # gate CI runs
```

The weekly `.github/workflows/auto-update.yml` does this automatically for the newest
upstream `b`-tag (PR on `auto/bump` → merge on green → publish).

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
