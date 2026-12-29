"""Build a standalone single-file repo-ready.pyz archive using stdlib zipapp."""

from __future__ import annotations

import argparse
import shutil
import tempfile
import zipapp
from pathlib import Path


def build_pyz(source_pkg: Path, output_path: Path) -> Path:
    """Package *source_pkg* (containing repo_ready/) into a runnable .pyz file."""
    pkg_dir = source_pkg / "repo_ready"
    if not pkg_dir.is_dir():
        raise FileNotFoundError(f"Package directory not found: {pkg_dir}")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="repo_ready_pyz_") as tmp:
        stage = Path(tmp) / "app"
        stage.mkdir()
        shutil.copytree(
            pkg_dir,
            stage / "repo_ready",
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo"),
        )
        zipapp.create_archive(
            stage,
            target=output_path,
            interpreter="/usr/bin/env python3",
            main="repo_ready.cli:main",
        )
    return output_path


def main() -> int:
    repo_root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description="Build standalone repo-ready.pyz executable archive.")
    parser.add_argument(
        "--out",
        default=str(repo_root / "dist" / "repo-ready.pyz"),
        help="Output .pyz file path (default: dist/repo-ready.pyz).",
    )
    args = parser.parse_args()
    out = build_pyz(repo_root / "src", Path(args.out))
    print(f"Built standalone archive: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
