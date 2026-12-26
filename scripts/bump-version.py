#!/usr/bin/env python3
"""Keep the llama.cpp pin (VERSION) and every live doc reference in lockstep.

Stdlib only, no dependencies. Used by .github/workflows/auto-update.yml and
by hand (the Windows-coordinator lockstep chore, AGENTS.md rule 1).

The pin is single-sourced from VERSION. When it moves, three tokens move with
it on every *live* line:

  - the tag itself          b11869    -> b13721     (image names, zip filenames)
  - the bare build number   11869     -> 13721      ("build 11869" prose)
  - the short commit sha    d327bf1f0 -> <sha[0:9]> (9-char convention)

Two README lines are *history* and keep the old values on purpose:

  - the "Why this image" origin story (the version-mismatch paragraph)
  - the benchmark Setup table row    (the matrix was run on the old build)

They are excluded by a text guard, not by luck. Everything else (VERSION,
AGENTS.md, CONTRIBUTING.md, and the live README lines) is rewritten.

Usage:
  bump-version.py --to b13721 --to-commit <sha>            rewrite the tree
  bump-version.py --to b13721 --to-commit <sha> --dry-run  report, write nothing
  bump-version.py --to b13721 --to-commit <sha> --check    gate: exit 1 on drift

  --from TAG          source tag (default: the VERSION file)
  --from-commit SHA   source commit (default: derived from the tree; required
                      if derivation is ambiguous)

Exit codes: 0 = ok / nothing to do, 1 = drift (check mode), 2 = usage error.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

# Rewritten wholesale: every occurrence of the source tokens becomes the new one.
FULL_REWRITE = ("VERSION", "AGENTS.md", "CONTRIBUTING.md")

# README needs per-line guards (two historical lines below).
README = "README.md"

# Markers for the two historical README lines. Both are stable prose/table
# structure that survives bumps, so guarding on them is safe.
HISTORICAL_MARKERS = (
    "version mismatches",          # README "Why this image" origin story
    "| llama.cpp |",               # benchmark Setup table row
)

TAG_RE = re.compile(r"\bb[0-9]{4,6}\b")
SHA_RE = re.compile(r"\b[0-9a-f]{9}\b")
# Bare build numbers in prose always follow "build "/"Build " (e.g.
# "### llama.cpp binaries (build 11869)"). Guarded so check mode catches
# stale bare numbers that the tag/sha checks would miss.
BUILD_NUM_RE = re.compile(r"\b[Bb]uild\s+([0-9]{4,6})\b")


def read(name: str) -> str:
    return (REPO_ROOT / name).read_text(encoding="utf-8")


def write(name: str, text: str) -> None:
    (REPO_ROOT / name).write_text(text, encoding="utf-8")


def is_historical(name: str, line: str) -> bool:
    if name != README:
        return False
    stripped = line.lstrip()
    return any(m in line or stripped.startswith(m) for m in HISTORICAL_MARKERS)


def derive_from_commit(from_tag: str) -> str | None:
    """Find the short sha paired with from_tag in the tree.

    Looks at lines that mention the source tag and collects 9-hex-char tokens.
    Returns the sha only when every such line agrees (unambiguous); None when
    there are none or several distinct candidates (caller must pass --from-commit).
    """
    candidates: set[str] = set()
    names = (*FULL_REWRITE, README)
    for name in names:
        for line in read(name).split("\n"):
            if from_tag in line:
                candidates.update(SHA_RE.findall(line))
    if len(candidates) == 1:
        return candidates.pop()
    return None


def line_substitutions(line: str, frm: tuple[str, str | None],
                       to: tuple[str, str]) -> str:
    """Apply the three token rewrites to one line."""
    frm_tag, frm_sha = frm
    to_tag, to_sha = to
    out = re.sub(rf"\b{re.escape(frm_tag)}\b", to_tag, line)
    # bare build number: strip the leading 'b' from both tags
    frm_num, to_num = frm_tag.lstrip("b"), to_tag.lstrip("b")
    if frm_num and frm_num != frm_tag:
        out = re.sub(rf"\b{re.escape(frm_num)}\b", to_num, out)
    if frm_sha:
        out = re.sub(rf"\b{re.escape(frm_sha)}\b", to_sha, out)
    return out


def rewrite_tree(frm_tag: str, to_tag: str, frm_sha: str | None, to_sha: str) -> list[str]:
    """Rewrite all files; return a human-readable change list."""
    changes: list[str] = []
    frm = (frm_tag, frm_sha)
    to = (to_tag, to_sha)

    for name in FULL_REWRITE:
        text = read(name)
        updated = "\n".join(line_substitutions(l, frm, to) for l in text.split("\n"))
        if updated != text:
            write(name, updated)
            changes.append(name)

    text = read(README)
    updated_lines = []
    touched = False
    for line in text.split("\n"):
        if is_historical(README, line):
            updated_lines.append(line)
        else:
            new = line_substitutions(line, frm, to)
            touched = touched or new != line
            updated_lines.append(new)
    if touched:
        write(README, "\n".join(updated_lines))
        changes.append(f"{README} (live lines; historical kept)")

    return changes


def check_tree(to_tag: str, to_sha: str | None) -> list[str]:
    """Return drift reports: every live token/sha must equal the target."""
    drift: list[str] = []

    version = read("VERSION").strip()
    if version != to_tag:
        drift.append(f"VERSION: {version!r} != {to_tag!r}")

    names = (*FULL_REWRITE, README)
    for name in names:
        text = read(name)
        for lineno, line in enumerate(text.split("\n"), start=1):
            if is_historical(name, line):
                continue
            for m in TAG_RE.finditer(line):
                if m.group(0) != to_tag:
                    drift.append(f"{name}:{lineno}: tag {m.group(0)!r} != {to_tag!r}")
            for m in BUILD_NUM_RE.finditer(line):
                if m.group(1) != to_tag.lstrip("b"):
                    drift.append(f"{name}:{lineno}: build number "
                                 f"{m.group(1)!r} != {to_tag.lstrip('b')!r}")
            if to_sha:
                for m in SHA_RE.finditer(line):
                    if m.group(0) != to_sha:
                        drift.append(f"{name}:{lineno}: sha {m.group(0)!r} != {to_sha!r}")
    return drift


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Rewrite the llama.cpp pin through VERSION + docs.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("--to", required=True, metavar="TAG",
                        help="target llama.cpp tag, e.g. b13721")
    parser.add_argument("--to-commit", metavar="SHA",
                        help="target commit sha (full or 9-char short); required "
                             "unless --check")
    parser.add_argument("--from", dest="from_tag", metavar="TAG",
                        help="source tag (default: the VERSION file)")
    parser.add_argument("--from-commit", metavar="SHA",
                        help="source commit sha (default: derived from the tree)")
    parser.add_argument("--dry-run", action="store_true",
                        help="report what would change without writing")
    parser.add_argument("--check", action="store_true",
                        help="gate mode: every live token must match --to "
                             "(and --to-commit when given); exit 1 on drift")
    args = parser.parse_args()

    to_tag = args.to
    if not re.fullmatch(r"b[0-9]{4,6}", to_tag):
        print(f"error: {to_tag!r} is not a llama.cpp tag (expected bNNNNN)",
              file=sys.stderr)
        return 2

    to_sha = (args.to_commit or "").strip().lower()
    if to_sha:
        to_sha = to_sha[:9]
        if not re.fullmatch(r"[0-9a-f]{9}", to_sha):
            print(f"error: --to-commit {args.to_commit!r} has no 9-hex-char prefix",
                  file=sys.stderr)
            return 2

    from_tag = (args.from_tag or read("VERSION").strip()).strip()
    if not re.fullmatch(r"b[0-9]{4,6}", from_tag):
        print(f"error: source tag {from_tag!r} (from VERSION) is not a b-tag",
              file=sys.stderr)
        return 2

    if args.check:
        if not to_sha:
            print("check: comparing tags only (pass --to-commit to also verify shas)")
        drift = check_tree(to_tag, to_sha or None)
        if drift:
            print(f"drift: {len(drift)} mismatch(es) vs {to_tag}:", file=sys.stderr)
            for d in drift:
                print(f"  {d}", file=sys.stderr)
            return 1
        print(f"check ok: tree is in lockstep with {to_tag}")
        return 0

    if not to_sha:
        print("error: --to-commit is required for rewrite/dry-run "
              "(derivable only in --check mode)", file=sys.stderr)
        return 2

    if from_tag == to_tag:
        print(f"nothing to do - tree already pinned at {to_tag}")
        return 0

    from_sha = (args.from_commit or "").strip().lower()[:9] or None
    if from_sha and not re.fullmatch(r"[0-9a-f]{9}", from_sha):
        print(f"error: --from-commit {args.from_commit!r} has no 9-hex-char prefix",
              file=sys.stderr)
        return 2
    if from_sha is None:
        from_sha = derive_from_commit(from_tag)
        if from_sha is None:
            print("error: could not derive the source commit sha from the tree; "
                  "pass --from-commit explicitly", file=sys.stderr)
            return 2

    if args.dry_run:
        drift = check_tree(to_tag, to_sha)
        # check_tree reports lines that DON'T match yet; in a clean pre-bump tree
        # every live line still holds the source values, so drift == everything.
        n = len(drift)
        print(f"dry-run: {n} line(s) would change ({from_tag}/{from_sha} -> "
              f"{to_tag}/{to_sha}):")
        for d in drift[:40]:
            print(f"  {d}")
        if n > 40:
            print(f"  ... and {n - 40} more")
        return 0

    changes = rewrite_tree(from_tag, to_tag, from_sha, to_sha)
    if not changes:
        print(f"nothing to rewrite - tree already matches {to_tag}")
    else:
        print(f"rewrote {len(changes)} file(s) for {to_tag} ({from_sha} -> {to_sha}):")
        for c in changes:
            print(f"  {c}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
