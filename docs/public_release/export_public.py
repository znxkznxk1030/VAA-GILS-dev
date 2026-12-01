"""Build the public code release of VAA-GILS in a separate directory.

Usage:
    python docs/public_release/export_public.py <target_dir> [--force]

Only files on the allow-list that git tracks or would track (untracked but not ignored) are copied; the manuscript, review material, reference PDFs,
presentations and tooling for the paper are never copied. Absolute local paths inside text files are
rewritten as repository-relative paths. README, LICENSE, requirements, CITATION, .gitignore and the
reproducibility guide are taken from docs/public_release/. Finally the target is scanned for personal
information and review material; the script exits with status 1 if anything is found.

The target directory is created (or, with --force, emptied first). Nothing in this repository changes.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent

ALLOW_PREFIXES = (
    "crossdock_solver/",
    "experiments/",
    "tests/",
    "examples/",
    "outputs/",
)
ALLOW_FILES = (
    "paper/figures/fig2_operator_pool.svg",      # Figure 5
    "paper/figures/fig4_lambda_tradeoff.svg",    # Figure 6
)
DENY_PREFIXES = (
    "outputs/presentations/",                    # internal review decks
    "outputs/archive/",
)
DENY_NAMES = (".DS_Store",)
TEMPLATES = {                                    # file in docs/public_release -> path in the release
    "README.public.md": "README.md",
    "LICENSE": "LICENSE",
    "requirements.txt": "requirements.txt",
    "CITATION.cff": "CITATION.cff",
    "gitignore": ".gitignore",
    "REPRODUCIBILITY.public.md": "docs/REPRODUCIBILITY.md",
}
TEXT_SUFFIXES = {".py", ".txt", ".log", ".md", ".json", ".jsonl", ".csv", ".svg", ".cff"}

# Findings that block the release (personal information, review material, local paths)
BLOCK = [
    (r"/Users/", "local absolute path"),
    (r"[\w.+-]+@(?:gmail|naver|yonsei)\.[\w.]+", "e-mail address"),
    (r"znxk", "account name"),
    (r"yskim", "user name"),
    (r"김영수|권상진|YoungSoo|Kweon|Namgyo", "person name"),
    (r"2026-00054", "manuscript number"),
    (r"심사위원|답변서|Response to Reviewers", "review material"),
]
# Findings that are reported but allowed (context only)
WARN = [
    (r"[Rr]eviewer comment|R1-\d+|R2-\d+", "mentions a review comment id"),
    (r"advisor", "mentions the advisor"),
    (r"APIEMS|KCI-track|JKIIE|대한산업공학회", "mentions a venue"),
]


def tracked_files() -> list[str]:
    """Files git tracks plus untracked files that are not ignored, as they are on disk now."""
    cmd = ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"]
    out = subprocess.run(cmd, cwd=ROOT, capture_output=True, check=True).stdout
    return sorted({p for p in out.decode().split("\0") if p and (ROOT / p).is_file()})


def selected(path: str) -> bool:
    if Path(path).name in DENY_NAMES or "__pycache__" in path:
        return False
    if any(path.startswith(p) for p in DENY_PREFIXES):
        return False
    return path in ALLOW_FILES or any(path.startswith(p) for p in ALLOW_PREFIXES)


def sanitize(text: str) -> str:
    text = text.replace(str(ROOT) + "/", "").replace(str(ROOT), ".")
    return re.sub(r"/Users/[^/\s\"']+", "~", text)


def scan(target: Path) -> int:
    blocked = 0
    for f in sorted(target.rglob("*")):
        if not f.is_file() or f.suffix not in TEXT_SUFFIXES | {""}:
            continue
        text = f.read_text(encoding="utf-8", errors="ignore")
        rel = f.relative_to(target)
        for pattern, what in BLOCK:
            m = re.search(pattern, text)
            if m:
                blocked += 1
                print(f"[BLOCK] {rel}: {what}: {text[max(0, m.start() - 40):m.end() + 40]!r}")
        for pattern, what in WARN:
            hits = len(re.findall(pattern, text))
            if hits:
                print(f"[note]  {rel}: {what} ({hits}x)")
    return blocked


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        print(__doc__)
        return 2
    target = Path(args[0]).expanduser().resolve()
    if target == ROOT or ROOT in target.parents:
        print("target must be outside this repository")
        return 2
    if target.exists() and any(target.iterdir()):
        if "--force" not in sys.argv:
            print(f"{target} is not empty (use --force to replace its contents)")
            return 2
        shutil.rmtree(target)
    target.mkdir(parents=True, exist_ok=True)

    files = [p for p in tracked_files() if selected(p)]
    for rel in files:
        src, dst = ROOT / rel, target / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        if Path(rel).suffix in TEXT_SUFFIXES:
            dst.write_text(sanitize(src.read_text(encoding="utf-8")), encoding="utf-8")
        else:
            shutil.copy2(src, dst)
    for name, rel in TEMPLATES.items():
        dst = target / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(HERE / name, dst)

    size = sum(f.stat().st_size for f in target.rglob("*") if f.is_file()) / 1e6
    print(f"exported {len(files)} files + {len(TEMPLATES)} release files to {target} ({size:.1f} MB)")
    blocked = scan(target)
    print("OK: nothing blocking found" if not blocked else f"FAILED: {blocked} blocking finding(s)")
    return 1 if blocked else 0


if __name__ == "__main__":
    sys.exit(main())
