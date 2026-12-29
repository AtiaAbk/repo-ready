"""Safe remote GitHub repository fetching for read-only pre-clone audits."""

from __future__ import annotations

import re
import tempfile
import urllib.error
import urllib.request
import zipfile
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import BinaryIO
from urllib.parse import urlparse

GITHUB_OWNER_REPO_RE = re.compile(r"^/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?(?:/tree/([^/]+))?/?$")

MAX_ARCHIVE_BYTES = 50 * 1024 * 1024  # 50 MiB compressed download cap
MAX_EXTRACT_BYTES = 100 * 1024 * 1024  # 100 MiB uncompressed cap
REQUEST_TIMEOUT_SECONDS = 30


def parse_github_url(target: str) -> tuple[str, str, str | None] | None:
    """Parse a github.com URL into ``(owner, repo, ref)`` or return ``None``."""
    parsed = urlparse(target.strip())
    if parsed.scheme not in {"http", "https"}:
        return None
    if parsed.netloc.lower() not in {"github.com", "www.github.com"}:
        return None
    match = GITHUB_OWNER_REPO_RE.match(parsed.path)
    if not match:
        return None
    owner, repo, ref = match.group(1), match.group(2), match.group(3)
    return owner, repo, ref


def safe_extract_zip(zip_path: Path, dest_dir: Path) -> Path:
    """Extract *zip_path* into *dest_dir* with Zip-Slip and size limits.

    Returns the extracted repository root directory.
    """
    dest_resolved = dest_dir.resolve()
    total_uncompressed = 0

    with zipfile.ZipFile(zip_path, "r") as zf:
        for info in zf.infolist():
            total_uncompressed += max(0, info.file_size)
            if total_uncompressed > MAX_EXTRACT_BYTES:
                raise ValueError("Remote repository archive exceeds extraction size limit (100 MiB).")
            member_path = (dest_resolved / info.filename).resolve()
            if member_path != dest_resolved and dest_resolved not in member_path.parents:
                raise ValueError(f"Unsafe path in archive: {info.filename}")
        zf.extractall(dest_resolved)

    entries = [p for p in dest_resolved.iterdir() if p.is_dir()]
    if len(entries) == 1:
        return entries[0]
    return dest_resolved


def fetch_github_repo(
    url: str,
    dest_dir: Path,
    *,
    opener: Callable[[urllib.request.Request, int], BinaryIO] | None = None,
) -> Path:
    """Download a public GitHub repository archive and extract it safely into *dest_dir*."""
    parsed = parse_github_url(url)
    if parsed is None:
        raise ValueError(f"Unsupported GitHub URL: {url}")
    owner, repo, ref = parsed
    archive_ref = ref or "HEAD"
    archive_url = f"https://github.com/{owner}/{repo}/archive/{archive_ref}.zip"
    api_url = f"https://api.github.com/repos/{owner}/{repo}/zipball"
    if ref:
        api_url = f"{api_url}/{ref}"

    candidates = [
        (archive_url, {"User-Agent": "repo-ready"}),
        (api_url, {"User-Agent": "repo-ready", "Accept": "application/vnd.github+json"}),
    ]

    zip_path = dest_dir / "repo.zip"
    extract_dir = dest_dir / "extracted"
    extract_dir.mkdir(parents=True, exist_ok=True)

    def _default_open(request: urllib.request.Request, timeout: int) -> BinaryIO:
        return urllib.request.urlopen(request, timeout=timeout)  # nosec B310 (HTTPS GitHub URL only)

    open_fn = opener or _default_open
    last_code: int | None = None

    for candidate_url, headers in candidates:
        req = urllib.request.Request(candidate_url, headers=headers)
        total_read = 0
        try:
            with open_fn(req, REQUEST_TIMEOUT_SECONDS) as resp, zip_path.open("wb") as out:
                while True:
                    chunk = resp.read(64 * 1024)
                    if not chunk:
                        break
                    total_read += len(chunk)
                    if total_read > MAX_ARCHIVE_BYTES:
                        raise ValueError("Remote repository archive exceeds download limit (50 MiB).")
                    out.write(chunk)
            return safe_extract_zip(zip_path, extract_dir)
        except urllib.error.HTTPError as exc:
            last_code = exc.code
            exc.close()
            if last_code in {403, 404}:
                continue
            raise ValueError(f"Failed to download GitHub repository ({last_code}): {url}") from exc
        except urllib.error.URLError as exc:
            raise ValueError(f"Network error downloading {url}: {exc.reason}") from exc

    code_label = last_code if last_code is not None else "unknown"
    raise ValueError(f"Failed to download GitHub repository ({code_label}): {url}")


@contextmanager
def resolved_target(target: str) -> Iterator[tuple[Path, str]]:
    """Resolve *target* as either a local directory or a temporary extracted GitHub archive."""
    if parse_github_url(target) is not None:
        with tempfile.TemporaryDirectory(prefix="repo_ready_") as tmp:
            extracted = fetch_github_repo(target, Path(tmp))
            yield extracted, target
        return
    root = Path(target).resolve()
    yield root, str(root)
