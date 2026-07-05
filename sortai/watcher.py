"""Directory watcher — monitors for new files and auto-organizes."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Callable, Optional

from .core import SortAIEngine
from .rules import RulesEngine


class DirectoryWatcher:
    """Watch a directory for file changes and trigger organization.

    Uses polling (cross-platform). For production on Linux/macOS,
    consider watchdog's Observer for inotify/FSEvents.
    """

    def __init__(
        self,
        directory: str | Path,
        callback: Callable[[Path], None] | None = None,
        config: dict[str, Any] | None = None,
        rules: RulesEngine | None = None,
        debounce_seconds: float = 5.0,
        recursive: bool = True,
    ) -> None:
        self.directory = Path(directory).resolve()
        self.callback = callback
        self.config = config or {}
        self.rules = rules
        self.debounce_seconds = debounce_seconds
        self.recursive = recursive
        self._known_files: set[Path] = set()
        self._running = False

    def _snapshot(self) -> set[Path]:
        """Take a snapshot of current files."""
        pattern = "**/*" if self.recursive else "*"
        return {p.resolve() for p in self.directory.glob(pattern) if p.is_file()}

    def start(self) -> None:
        """Start watching. Blocks until KeyboardInterrupt."""
        self._known_files = self._snapshot()
        self._running = True

        try:
            while self._running:
                time.sleep(self.debounce_seconds)
                self._check_for_changes()
        except KeyboardInterrupt:
            self._running = False
            raise

    def stop(self) -> None:
        """Stop the watcher."""
        self._running = False

    def _check_for_changes(self) -> None:
        """Compare current state to last snapshot and process new files."""
        current = self._snapshot()
        new_files = current - self._known_files

        if new_files:
            # Wait for file to be fully written
            time.sleep(1)
            verified = self._snapshot()
            truly_new = verified - self._known_files

            for path in sorted(truly_new):
                if path.exists():
                    self._process_new_file(path)

        self._known_files = current

    def _process_new_file(self, path: Path) -> None:
        """Handle a newly detected file."""
        if self.callback:
            try:
                self.callback(path)
            except Exception:
                pass  # Don't crash watcher on callback errors

    def check_once(self) -> list[Path]:
        """One-shot check for new files (useful for testing/CI)."""
        current = self._snapshot()
        new_files = current - self._known_files
        self._known_files = current
        return sorted(new_files)
