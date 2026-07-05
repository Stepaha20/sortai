"""Core engine for SortAI — scanning, analysis, categorization, and duplicate detection."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

from .analyzers.image import ImageAnalyzer
from .analyzers.document import DocumentAnalyzer
from .analyzers.code import CodeAnalyzer
from .analyzers.media import MediaAnalyzer
from .analyzers.archive import ArchiveAnalyzer


# ── Data Models ──────────────────────────────────────────────────────────────

@dataclass
class FileInfo:
    """Comprehensive file information gathered by scanning and analysis."""

    path: Path
    name: str
    extension: str
    size: int
    created: float
    modified: float
    mime_type: str = ""
    category: str = "other"
    subcategory: str = ""
    content_hash: str = ""
    content_summary: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)
    tags: list[str] = field(default_factory=list)
    duplicate_group: Optional[str] = None
    analyzer_used: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "path": str(self.path),
            "name": self.name,
            "extension": self.extension,
            "size": self.size,
            "category": self.category,
            "subcategory": self.subcategory,
            "content_hash": self.content_hash,
            "content_summary": self.content_summary,
            "metadata": self.metadata,
            "tags": self.tags,
            "duplicate_group": self.duplicate_group,
            "analyzer_used": self.analyzer_used,
        }


@dataclass
class OrganizeAction:
    """Represents a single organize operation (move/copy/rename)."""

    source: Path
    destination: Path
    action: str  # "move", "copy", "rename"
    file_info: FileInfo
    timestamp: float = field(default_factory=time.time)
    executed: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "source": str(self.source),
            "destination": str(self.destination),
            "action": self.action,
            "executed": self.executed,
            "timestamp": self.timestamp,
        }


@dataclass
class DuplicateGroup:
    """A group of files that are duplicates of each other."""

    group_id: str
    hash_value: str
    files: list[FileInfo] = field(default_factory=list)
    total_size: int = 0
    wasted_size: int = 0

    def __post_init__(self) -> None:
        if self.files:
            self.total_size = sum(f.size for f in self.files)
            self.wasted_size = self.total_size - self.files[0].size


@dataclass
class ScanResult:
    """Result of a directory scan."""

    files: list[FileInfo] = field(default_factory=list)
    total_size: int = 0
    categories: dict[str, list[FileInfo]] = field(default_factory=dict)
    duplicate_groups: list[DuplicateGroup] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    scan_time: float = 0.0

    def summary(self) -> dict[str, Any]:
        return {
            "total_files": len(self.files),
            "total_size": self.total_size,
            "total_size_human": format_size(self.total_size),
            "categories": {k: len(v) for k, v in self.categories.items()},
            "duplicate_groups": len(self.duplicate_groups),
            "wasted_size": sum(g.wasted_size for g in self.duplicate_groups),
            "errors": len(self.errors),
            "scan_time": f"{self.scan_time:.2f}s",
        }


# ── Helpers ──────────────────────────────────────────────────────────────────

MIME_MAP: dict[str, str] = {
    ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
    ".gif": "image/gif", ".bmp": "image/bmp", ".webp": "image/webp",
    ".svg": "image/svg+xml", ".tiff": "image/tiff", ".ico": "image/x-icon",
    ".pdf": "application/pdf", ".docx": "application/vnd.openxmlformats",
    ".doc": "application/msword", ".txt": "text/plain", ".md": "text/markdown",
    ".csv": "text/csv", ".json": "application/json", ".xml": "application/xml",
    ".html": "text/html", ".htm": "text/html", ".rtf": "application/rtf",
    ".xlsx": "application/vnd.openxmlformats", ".xls": "application/vnd.ms-excel",
    ".pptx": "application/vnd.openxmlformats", ".odt": "application/vnd.oasis",
    ".mp3": "audio/mpeg", ".wav": "audio/wav", ".flac": "audio/flac",
    ".ogg": "audio/ogg", ".aac": "audio/aac", ".wma": "audio/x-ms-wma",
    ".m4a": "audio/mp4", ".mp4": "video/mp4", ".avi": "video/x-msvideo",
    ".mkv": "video/x-matroska", ".mov": "video/quicktime", ".wmv": "video/x-ms-wmv",
    ".flv": "video/x-flv", ".webm": "video/webm",
    ".zip": "application/zip", ".tar": "application/x-tar",
    ".gz": "application/gzip", ".bz2": "application/x-bzip2",
    ".7z": "application/x-7z-compressed", ".rar": "application/vnd.rar",
    ".py": "text/x-python", ".js": "text/javascript", ".ts": "text/typescript",
    ".java": "text/x-java", ".c": "text/x-c", ".cpp": "text/x-c++",
    ".h": "text/x-c", ".go": "text/x-go", ".rs": "text/x-rust",
    ".rb": "text/x-ruby", ".php": "text/x-php", ".swift": "text/x-swift",
    ".kt": "text/x-kotlin", ".sh": "text/x-shellscript", ".bat": "text/x-batch",
    ".ps1": "text/x-powershell", ".sql": "text/x-sql", ".yaml": "text/yaml",
    ".yml": "text/yaml", ".toml": "text/x-toml", ".ini": "text/x-ini",
    ".cfg": "text/x-config", ".conf": "text/x-config",
    ".ttf": "font/ttf", ".otf": "font/otf", ".woff": "font/woff",
    ".woff2": "font/woff2",
}

CATEGORY_EXTENSIONS: dict[str, list[str]] = {
    "photos": [".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".svg", ".tiff", ".ico", ".raw", ".cr2", ".nef"],
    "documents": [".pdf", ".docx", ".doc", ".txt", ".md", ".csv", ".rtf", ".xlsx", ".xls", ".pptx", ".odt", ".ods"],
    "music": [".mp3", ".wav", ".flac", ".ogg", ".aac", ".wma", ".m4a", ".opus"],
    "videos": [".mp4", ".avi", ".mkv", ".mov", ".wmv", ".flv", ".webm", ".m4v"],
    "code": [".py", ".js", ".ts", ".java", ".c", ".cpp", ".h", ".go", ".rs", ".rb", ".php", ".swift", ".kt", ".sh", ".bat", ".ps1", ".sql", ".html", ".css", ".scss"],
    "archives": [".zip", ".tar", ".gz", ".bz2", ".7z", ".rar", ".xz", ".zst"],
    "fonts": [".ttf", ".otf", ".woff", ".woff2", ".eot"],
}


def format_size(size: int) -> str:
    """Format bytes as human-readable string."""
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(size) < 1024:
            return f"{size:.1f} {unit}"
        size /= 1024  # type: ignore[assignment]
    return f"{size:.1f} PB"


def compute_hash(path: Path, algorithm: str = "sha256") -> str:
    """Compute file hash using the specified algorithm."""
    h = hashlib.new(algorithm)
    try:
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(8192), b""):
                h.update(chunk)
        return h.hexdigest()
    except (OSError, PermissionError):
        return ""


def guess_mime(path: Path) -> str:
    """Guess MIME type from extension."""
    return MIME_MAP.get(path.suffix.lower(), "application/octet-stream")


def categorize_by_extension(ext: str) -> str:
    """Return category based on file extension."""
    ext_lower = ext.lower()
    for category, extensions in CATEGORY_EXTENSIONS.items():
        if ext_lower in extensions:
            return category
    return "other"


# ── Analyzer Registry ────────────────────────────────────────────────────────

ANALYZERS = {
    "image": ImageAnalyzer(),
    "document": DocumentAnalyzer(),
    "code": CodeAnalyzer(),
    "media": MediaAnalyzer(),
    "archive": ArchiveAnalyzer(),
}

CATEGORY_TO_ANALYZER: dict[str, str] = {
    "photos": "image",
    "documents": "document",
    "code": "code",
    "music": "media",
    "videos": "media",
    "archives": "archive",
}


# ── Core Engine ──────────────────────────────────────────────────────────────

class SortAIEngine:
    """Main engine that orchestrates scanning, analysis, and organization."""

    def __init__(
        self,
        source_dir: str | Path,
        output_dir: str | Path | None = None,
        config: dict[str, Any] | None = None,
    ) -> None:
        self.source_dir = Path(source_dir).resolve()
        self.output_dir = Path(output_dir).resolve() if output_dir else self.source_dir
        self.config = config or {}
        self._history: list[OrganizeAction] = []
        self._history_file = Path.home() / ".sortai" / "history.json"

    # ── Scanning ─────────────────────────────────────────────────────────

    def scan(
        self,
        recursive: bool = True,
        include_hidden: bool = False,
        max_size_mb: float | None = None,
    ) -> ScanResult:
        """Scan directory and analyze all files."""
        start = time.time()
        result = ScanResult()

        if not self.source_dir.is_dir():
            result.errors.append(f"Source directory not found: {self.source_dir}")
            return result

        pattern = "**/*" if recursive else "*"
        for path in self.source_dir.glob(pattern):
            if not path.is_file():
                continue
            if not include_hidden and path.name.startswith("."):
                continue
            if max_size_mb and path.stat().st_size > max_size_mb * 1024 * 1024:
                continue

            try:
                info = self._analyze_file(path)
                result.files.append(info)
            except Exception as e:
                result.errors.append(f"Error processing {path}: {e}")

        # Compute hashes and detect duplicates
        self._compute_hashes(result.files)
        self._detect_duplicates(result)

        # Group by category
        for fi in result.files:
            result.categories.setdefault(fi.category, []).append(fi)

        result.total_size = sum(f.size for f in result.files)
        result.scan_time = time.time() - start
        return result

    def _analyze_file(self, path: Path) -> FileInfo:
        """Analyze a single file — determine category and extract metadata."""
        stat = path.stat()
        ext = path.suffix.lower()
        mime = guess_mime(path)
        category = categorize_by_extension(ext)

        info = FileInfo(
            path=path,
            name=path.name,
            extension=ext,
            size=stat.st_size,
            created=stat.st_ctime,
            modified=stat.st_mtime,
            mime_type=mime,
            category=category,
        )

        # Run specialized analyzer
        analyzer_key = CATEGORY_TO_ANALYZER.get(category)
        if analyzer_key and analyzer_key in ANALYZERS:
            analyzer = ANALYZERS[analyzer_key]
            try:
                analysis = analyzer.analyze(path)
                info.metadata = analysis.get("metadata", {})
                info.content_summary = analysis.get("summary", "")
                info.tags = analysis.get("tags", [])
                info.subcategory = analysis.get("subcategory", "")
                info.analyzer_used = analyzer_key
            except Exception:
                pass  # Analyzer failure is non-fatal

        return info

    def _compute_hashes(self, files: list[FileInfo]) -> None:
        """Compute content hashes for all files."""
        for fi in files:
            fi.content_hash = compute_hash(fi.path)

    def _detect_duplicates(self, result: ScanResult) -> None:
        """Find duplicate files by hash."""
        hash_map: dict[str, list[FileInfo]] = {}
        for fi in result.files:
            if fi.content_hash:
                hash_map.setdefault(fi.content_hash, []).append(fi)

        group_idx = 0
        for hash_val, group_files in hash_map.items():
            if len(group_files) > 1:
                group_id = f"dup_{group_idx}"
                dg = DuplicateGroup(
                    group_id=group_id,
                    hash_value=hash_val,
                    files=group_files,
                )
                result.duplicate_groups.append(dg)
                for fi in group_files:
                    fi.duplicate_group = group_id
                group_idx += 1

    # ── Organization ─────────────────────────────────────────────────────

    def organize(
        self,
        dry_run: bool = False,
        strategy: str = "category",
        rules: Any = None,
    ) -> list[OrganizeAction]:
        """Organize files into category folders."""
        scan_result = self.scan()
        actions: list[OrganizeAction] = []

        for fi in scan_result.files:
            dest = self._resolve_destination(fi, rules)
            if dest is None or dest == fi.path:
                continue

            action = OrganizeAction(
                source=fi.path,
                destination=dest,
                action="move",
                file_info=fi,
            )
            actions.append(action)

            if not dry_run:
                self._execute_action(action)

        if not dry_run:
            self._save_history(actions)

        self._history.extend(actions)
        return actions

    def _resolve_destination(self, fi: FileInfo, rules: Any = None) -> Path | None:
        """Determine the destination path for a file."""
        # Check custom rules first
        if rules:
            for rule in rules:
                if rule.matches(fi):
                    action = rule.get_action()
                    if action.get("move_to"):
                        dest_dir = Path(action["move_to"]).expanduser()
                        name = action.get("rename", fi.name)
                        name = self._apply_rename_template(name, fi)
                        return dest_dir / name

        # Default: organize by category
        category_dir = self.output_dir / fi.category.capitalize()
        if fi.subcategory:
            category_dir = category_dir / fi.subcategory

        # Handle naming conflicts
        dest = category_dir / fi.name
        counter = 1
        while dest.exists():
            stem = fi.path.stem
            suffix = fi.path.suffix
            dest = category_dir / f"{stem}_{counter}{suffix}"
            counter += 1

        return dest

    def _apply_rename_template(self, template: str, fi: FileInfo) -> str:
        """Apply rename template with variable substitution."""
        from datetime import datetime

        dt = datetime.fromtimestamp(fi.modified)
        result = template.replace("{date}", dt.strftime("%Y%m%d"))
        result = result.replace("{name}", fi.path.stem)
        result = result.replace("{ext}", fi.extension)
        result = result.replace("{category}", fi.category)
        return result

    def _execute_action(self, action: OrganizeAction) -> None:
        """Execute a single organize action."""
        action.destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(action.source), str(action.destination))
        action.executed = True

    # ── History & Undo ───────────────────────────────────────────────────

    def _save_history(self, actions: list[OrganizeAction]) -> None:
        """Save organize actions to history file."""
        self._history_file.parent.mkdir(parents=True, exist_ok=True)

        existing: list[dict] = []
        if self._history_file.exists():
            try:
                existing = json.loads(self._history_file.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                existing = []

        batch = {
            "timestamp": time.time(),
            "actions": [a.to_dict() for a in actions if a.executed],
        }
        existing.append(batch)
        self._history_file.write_text(
            json.dumps(existing, indent=2), encoding="utf-8"
        )

    def undo(self, batch_index: int = -1) -> int:
        """Undo organize operations. Returns number of files restored."""
        if not self._history_file.exists():
            return 0

        try:
            history = json.loads(self._history_file.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return 0

        if not history:
            return 0

        batch = history[batch_index]
        restored = 0

        for entry in reversed(batch.get("actions", [])):
            src = Path(entry["destination"])
            dst = Path(entry["source"])
            if src.exists() and not dst.exists():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(src), str(dst))
                restored += 1

        # Remove undone batch from history
        history.pop(batch_index)
        self._history_file.write_text(
            json.dumps(history, indent=2), encoding="utf-8"
        )

        return restored

    # ── Duplicate Handling ───────────────────────────────────────────────

    def find_duplicates(self, scan_result: ScanResult | None = None) -> list[DuplicateGroup]:
        """Find all duplicate files."""
        if scan_result is None:
            scan_result = self.scan()
        return scan_result.duplicate_groups

    def remove_duplicates(
        self,
        strategy: str = "keep_newest",
        dry_run: bool = False,
    ) -> list[Path]:
        """Remove duplicate files based on strategy. Returns list of removed paths."""
        scan_result = self.scan()
        removed: list[Path] = []

        for group in scan_result.duplicate_groups:
            if len(group.files) < 2:
                continue

            if strategy == "keep_newest":
                keep = max(group.files, key=lambda f: f.modified)
            elif strategy == "keep_oldest":
                keep = min(group.files, key=lambda f: f.modified)
            elif strategy == "keep_largest":
                keep = max(group.files, key=lambda f: f.size)
            else:
                keep = group.files[0]

            for fi in group.files:
                if fi.path != keep.path:
                    if not dry_run:
                        trash_dir = Path.home() / ".sortai" / "trash"
                        trash_dir.mkdir(parents=True, exist_ok=True)
                        dest = trash_dir / fi.name
                        counter = 1
                        while dest.exists():
                            dest = trash_dir / f"{fi.path.stem}_{counter}{fi.extension}"
                            counter += 1
                        shutil.move(str(fi.path), str(dest))
                    removed.append(fi.path)

        return removed

    # ── Statistics ───────────────────────────────────────────────────────

    def stats(self) -> dict[str, Any]:
        """Get comprehensive statistics about the source directory."""
        scan_result = self.scan()
        summary = scan_result.summary()

        # Add detailed breakdowns
        summary["top_extensions"] = self._top_extensions(scan_result.files)
        summary["largest_files"] = [
            {"name": f.name, "size": format_size(f.size)}
            for f in sorted(scan_result.files, key=lambda x: x.size, reverse=True)[:10]
        ]
        summary["oldest_files"] = [
            {"name": f.name, "modified": time.ctime(f.modified)}
            for f in sorted(scan_result.files, key=lambda x: x.modified)[:10]
        ]

        return summary

    def _top_extensions(self, files: list[FileInfo]) -> dict[str, int]:
        """Count files by extension."""
        counts: dict[str, int] = {}
        for fi in files:
            ext = fi.extension.lower() or "(none)"
            counts[ext] = counts.get(ext, 0) + 1
        return dict(sorted(counts.items(), key=lambda x: x[1], reverse=True)[:20])
