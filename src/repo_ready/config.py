"""Project configuration loader for .repo-ready.json."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

CONFIG_FILENAME = ".repo-ready.json"


@dataclass(frozen=True)
class ProjectConfig:
    """Optional per-repository configuration loaded from .repo-ready.json."""

    ignore: frozenset[str] = frozenset()
    fail_under: int | None = None
    trusted_mcp_packages: frozenset[str] = frozenset()
    extra_secret_patterns: tuple[tuple[str, re.Pattern[str]], ...] = ()


def _parse_str_set(raw: object, field_name: str) -> frozenset[str]:
    if raw is None:
        return frozenset()
    if not isinstance(raw, list) or not all(isinstance(item, str) for item in raw):
        raise ValueError(f"Config field '{field_name}' must be a list of strings.")
    return frozenset(item.strip() for item in raw if item.strip())


def _parse_extra_patterns(raw: object) -> tuple[tuple[str, re.Pattern[str]], ...]:
    if raw is None:
        return ()
    if not isinstance(raw, list):
        raise ValueError("Config field 'extra_secret_patterns' must be a list.")
    compiled: list[tuple[str, re.Pattern[str]]] = []
    for entry in raw:
        if not isinstance(entry, dict) or not isinstance(entry.get("name"), str) or not isinstance(entry.get("pattern"), str):
            raise ValueError("Each item in 'extra_secret_patterns' must have string 'name' and 'pattern' keys.")
        try:
            compiled.append((entry["name"], re.compile(entry["pattern"])))
        except re.error as exc:
            raise ValueError(f"Invalid regex in extra_secret_patterns '{entry['name']}': {exc}") from exc
    return tuple(compiled)


def load_config(root: Path, config_path: Path | None = None) -> ProjectConfig:
    """Load configuration from *config_path* or *root/.repo-ready.json* if present."""
    target = config_path if config_path is not None else (root / CONFIG_FILENAME)
    if not target.exists():
        if config_path is not None:
            raise FileNotFoundError(f"Config file not found: {target}")
        return ProjectConfig()

    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"Failed to parse config file {target}: {exc}") from exc

    if not isinstance(data, dict):
        raise ValueError(f"Config file {target} must contain a JSON object.")

    fail_under = data.get("fail_under")
    if fail_under is not None:
        if isinstance(fail_under, bool) or not isinstance(fail_under, int) or not (0 <= fail_under <= 100):
            raise ValueError("Config field 'fail_under' must be an integer between 0 and 100.")

    return ProjectConfig(
        ignore=_parse_str_set(data.get("ignore"), "ignore"),
        fail_under=fail_under,
        trusted_mcp_packages=_parse_str_set(data.get("trusted_mcp_packages"), "trusted_mcp_packages"),
        extra_secret_patterns=_parse_extra_patterns(data.get("extra_secret_patterns")),
    )
