"""External TOML configuration loading."""

import tomllib
from pathlib import Path
from typing import Any

from app.core.runtime import runtime_root


def load_external_config() -> dict[str, Any]:
    """Load exe-adjacent configuration when it exists.

    Returns:
        A nested configuration dictionary. Missing files return an empty dictionary.
    """
    config_path = runtime_root() / "config" / "app.toml"
    if not config_path.exists():
        return {}
    return tomllib.loads(config_path.read_bytes().decode("utf-8-sig"))


def config_value(config: dict[str, Any], section: str, key: str, default: Any) -> Any:
    """Read a nested config value with a default.

    Args:
        config: Nested TOML configuration dictionary.
        section: Top-level config section name.
        key: Config key inside the section.
        default: Value returned when the key is not configured.
    """
    section_value = config.get(section, {})
    if not isinstance(section_value, dict):
        return default
    return section_value.get(key, default)


def resolve_config_path(value: str | Path, base_dir: Path | None = None) -> Path:
    """Resolve a config path relative to the runtime root.

    Args:
        value: Path value from config or defaults.
        base_dir: Base directory for relative paths.
    """
    path = Path(value)
    if path.is_absolute():
        return path
    return (base_dir or runtime_root()) / path
