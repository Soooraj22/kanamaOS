"""Atomic JSON configuration and state management for Kanama OS."""

from __future__ import annotations

import copy
import json
import os
import tempfile
import threading
from pathlib import Path
from typing import Any

try:
    import fcntl  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - Windows dev/test environment
    fcntl = None  # type: ignore[assignment]


def _resolve_xdg(env_var: str, fallback_rel: str, subdir: str = "") -> Path:
    base = os.environ.get(env_var, "").strip()
    root = Path(base).expanduser() if base else Path.home() / fallback_rel
    path = root / "kanama"
    return path / subdir if subdir else path


def user_config_dir(subdir: str = "") -> Path:
    """Return ~/.config/kanama (or $XDG_CONFIG_HOME/kanama)."""
    return _resolve_xdg("XDG_CONFIG_HOME", ".config", subdir)


def user_cache_dir(subdir: str = "") -> Path:
    """Return ~/.cache/kanama (or $XDG_CACHE_HOME/kanama)."""
    return _resolve_xdg("XDG_CACHE_HOME", ".cache", subdir)


def user_data_dir(subdir: str = "") -> Path:
    """Return ~/.local/share/kanama (or $XDG_DATA_HOME/kanama)."""
    return _resolve_xdg("XDG_DATA_HOME", ".local/share", subdir)


def system_config_dir(subdir: str = "") -> Path:
    """Return /etc/kanama (overrideable via KANAMA_ETC_DIR for testing)."""
    base = os.environ.get("KANAMA_ETC_DIR", "").strip()
    root = Path(base).expanduser() if base else Path("/etc/kanama")
    return root / subdir if subdir else root


def ensure_dir(path: Path, mode: int | None = None) -> Path:
    """Create directory if missing and optionally apply POSIX permissions."""
    path.mkdir(parents=True, exist_ok=True)
    if mode is not None and os.name == "posix":
        try:
            os.chmod(path, mode)
        except OSError:
            pass
    return path


def load_json(path: Path, default: Any = None) -> Any:
    """Safely load JSON from path, returning a copy of default on missing/corrupt files."""
    if not path.is_file():
        return copy.deepcopy(default)
    try:
        raw = path.read_text(encoding="utf-8").strip()
        if not raw:
            return copy.deepcopy(default)
        return json.loads(raw)
    except (OSError, json.JSONDecodeError, ValueError):
        return copy.deepcopy(default)


def save_json_atomic(
    path: Path,
    data: Any,
    *,
    indent: int = 2,
    mode: int | None = None,
) -> Path:
    """Atomically write JSON to path using temp-file + fsync + os.replace."""
    ensure_dir(path.parent)
    payload = json.dumps(data, indent=indent, ensure_ascii=False) + "\n"
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{path.name}.",
        suffix=".tmp",
        dir=str(path.parent),
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(payload)
            handle.flush()
            try:
                os.fsync(handle.fileno())
            except OSError:
                pass
        if mode is not None and os.name == "posix":
            try:
                os.chmod(tmp_path, mode)
            except OSError:
                pass
        os.replace(tmp_path, path)
    except BaseException:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise
    return path


class KanamaConfig:
    """Thread-safe atomic JSON configuration/state store with defaults."""

    def __init__(
        self,
        path: Path,
        defaults: dict[str, Any] | None = None,
        *,
        mode: int | None = None,
    ) -> None:
        self.path = path
        self.defaults: dict[str, Any] = copy.deepcopy(defaults or {})
        self.mode = mode
        self._lock = threading.RLock()
        self._data: dict[str, Any] = copy.deepcopy(self.defaults)
        self.load()

    def _with_file_lock(self, lock_type: int, fn: Any) -> Any:
        if fcntl is None or not self.path.parent.exists():
            return fn()
        lock_file = self.path.parent / f".{self.path.name}.lock"
        with open(lock_file, "a+", encoding="utf-8") as lf:
            fcntl.flock(lf.fileno(), lock_type)
            try:
                return fn()
            finally:
                fcntl.flock(lf.fileno(), fcntl.LOCK_UN)

    def load(self) -> dict[str, Any]:
        """Reload configuration from disk merged over defaults."""
        with self._lock:
            merged = copy.deepcopy(self.defaults)
            loaded = load_json(self.path, default={})
            if isinstance(loaded, dict):
                merged.update(loaded)
            self._data = merged
            return copy.deepcopy(self._data)

    def save(self) -> Path:
        """Persist current configuration atomically to disk."""
        with self._lock:
            ensure_dir(self.path.parent)
            if fcntl is not None:
                return self._with_file_lock(
                    fcntl.LOCK_EX,
                    lambda: save_json_atomic(self.path, self._data, mode=self.mode),
                )
            return save_json_atomic(self.path, self._data, mode=self.mode)

    def get(self, key: str, default: Any = None) -> Any:
        """Get a configuration value (supports dot-separated nested keys)."""
        with self._lock:
            if "." not in key:
                return copy.deepcopy(self._data.get(key, default))
            cur: Any = self._data
            for part in key.split("."):
                if not isinstance(cur, dict) or part not in cur:
                    return copy.deepcopy(default)
                cur = cur[part]
            return copy.deepcopy(cur)

    def set(self, key: str, value: Any, *, save: bool = True) -> None:
        """Set a configuration value (supports dot-separated nested keys)."""
        with self._lock:
            if "." not in key:
                self._data[key] = copy.deepcopy(value)
            else:
                parts = key.split(".")
                cur = self._data
                for part in parts[:-1]:
                    nxt = cur.get(part)
                    if not isinstance(nxt, dict):
                        nxt = {}
                        cur[part] = nxt
                    cur = nxt
                cur[parts[-1]] = copy.deepcopy(value)
            if save:
                self.save()

    def update(self, mapping: dict[str, Any], *, save: bool = True) -> dict[str, Any]:
        """Merge a dict of updates into the config and optionally save."""
        with self._lock:
            for k, v in mapping.items():
                self._data[k] = copy.deepcopy(v)
            if save:
                self.save()
            return copy.deepcopy(self._data)

    def reset(self, *, save: bool = True) -> dict[str, Any]:
        """Reset configuration back to defaults."""
        with self._lock:
            self._data = copy.deepcopy(self.defaults)
            if save:
                self.save()
            return copy.deepcopy(self._data)

    def as_dict(self) -> dict[str, Any]:
        """Return a deep copy of the full config dictionary."""
        with self._lock:
            return copy.deepcopy(self._data)
