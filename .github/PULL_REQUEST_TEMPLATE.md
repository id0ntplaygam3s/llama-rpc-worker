<!-- Thanks for the PR! Keep it to one logical change where practical. -->

## What and why

<!-- 1-3 sentences: what changes and why. -->

## Type of change

- [ ] docs
- [ ] fix
- [ ] build / CI
- [ ] chore / tooling

## Checklist

- [ ] `python3 -m py_compile hw-metrics.py benchmark/bench.py benchmark/generate-charts.py` passes
- [ ] If `Dockerfile` or `VERSION` changed: full `docker build` done, and post-build
      `readelf -d` (on the host, via `docker cp` — readelf is not in the runtime image)
      shows no **bare** `libcuda.so`/`libcuda.so.1` NEEDED entry (stubs-path entry expected)
- [ ] Docs updated if config, API or UI changed
- [ ] Benchmark CSV/PNG changes: methodology unchanged or the matrix re-run; charts
      regenerated via `benchmark/generate-charts.py`
- [ ] No secrets, tokens, or real hostnames/IPs in the diff
- [ ] Commit subjects follow `<area>: <what>` (build/ci/fix/docs/chore), imperative, ≤ 72 chars

## Notes for reviewers

<!-- Optional: trade-offs, what you could not verify, follow-ups. -->
