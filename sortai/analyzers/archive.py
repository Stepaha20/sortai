"""Archive analyzer — preview archive contents without extraction."""

from __future__ import annotations

import zipfile
import tarfile
from pathlib import Path
from typing import Any


class ArchiveAnalyzer:
    """Inspect archive file contents and metadata."""

    SUPPORTED = {".zip", ".tar", ".gz", ".tgz", ".tar.gz", ".bz2", ".tar.bz2", ".xz", ".tar.xz", ".7z", ".rar"}

    def analyze(self, path: Path) -> dict[str, Any]:
        """Analyze an archive file — list contents and detect type."""
        result: dict[str, Any] = {
            "metadata": {},
            "summary": "",
            "tags": [],
            "subcategory": "",
        }

        ext = path.suffix.lower()
        name_lower = path.name.lower()

        # Determine archive type
        if ext == ".zip" or name_lower.endswith(".zip"):
            return self._analyze_zip(path, result)
        elif ext in (".tar", ".tgz") or name_lower.endswith((".tar.gz", ".tar.bz2", ".tar.xz")):
            return self._analyze_tar(path, result)
        elif ext in (".gz", ".bz2", ".xz"):
            return self._analyze_compressed(path, result)
        else:
            result["summary"] = f"Archive ({ext})"
            return result

    def _analyze_zip(self, path: Path, result: dict[str, Any]) -> dict[str, Any]:
        """Analyze ZIP archive."""
        try:
            with zipfile.ZipFile(str(path), "r") as zf:
                entries = zf.namelist()
                total_uncompressed = sum(info.file_size for info in zf.infolist())
                total_compressed = sum(info.compress_size for info in zf.infolist())

                result["metadata"]["entry_count"] = len(entries)
                result["metadata"]["uncompressed_size"] = total_uncompressed
                result["metadata"]["compressed_size"] = total_compressed
                result["metadata"]["entries"] = entries[:50]

                # Compression ratio
                if total_uncompressed > 0:
                    ratio = (1 - total_compressed / total_uncompressed) * 100
                    result["metadata"]["compression_ratio"] = round(ratio, 1)

                # Detect archive contents type
                result["subcategory"] = self._classify_contents(entries)
                result["tags"] = self._content_tags(entries)

                # Summary
                result["summary"] = (
                    f"{len(entries)} files, "
                    f"{self._human_size(total_uncompressed)} uncompressed"
                )

        except zipfile.BadZipFile:
            result["summary"] = "Corrupted ZIP archive"
            result["tags"].append("corrupted")
        except Exception as e:
            result["summary"] = f"ZIP archive — error: {e}"

        return result

    def _analyze_tar(self, path: Path, result: dict[str, Any]) -> dict[str, Any]:
        """Analyze TAR archive."""
        try:
            if not tarfile.is_tarfile(str(path)):
                result["summary"] = "Invalid TAR archive"
                return result

            with tarfile.open(str(path), "r:*") as tf:
                entries = [m.name for m in tf.getmembers()]
                total_size = sum(m.size for m in tf.getmembers() if m.isfile())

                result["metadata"]["entry_count"] = len(entries)
                result["metadata"]["total_size"] = total_size
                result["metadata"]["entries"] = entries[:50]
                result["metadata"]["has_symlinks"] = any(m.issym() for m in tf.getmembers())

                result["subcategory"] = self._classify_contents(entries)
                result["tags"] = self._content_tags(entries)

                result["summary"] = (
                    f"{len(entries)} entries, "
                    f"{self._human_size(total_size)} uncompressed"
                )

        except tarfile.TarError as e:
            result["summary"] = f"TAR archive — error: {e}"
        except Exception as e:
            result["summary"] = f"TAR archive — error: {e}"

        return result

    def _analyze_compressed(self, path: Path, result: dict[str, Any]) -> dict[str, Any]:
        """Analyze a single compressed file (.gz, .bz2, .xz)."""
        result["metadata"]["type"] = "compressed"
        result["summary"] = f"Compressed file ({path.suffix})"
        result["subcategory"] = "Compressed"
        return result

    def _classify_contents(self, entries: list[str]) -> str:
        """Classify archive contents based on filenames."""
        extensions: dict[str, int] = {}
        for entry in entries:
            ext = Path(entry).suffix.lower()
            if ext:
                extensions[ext] = extensions.get(ext, 0) + 1

        if not extensions:
            return "Data"

        # Dominant file type detection
        total = sum(extensions.values())
        for ext, count in extensions.items():
            if count / total > 0.7:
                from .code import CodeAnalyzer
                lang = CodeAnalyzer.LANGUAGE_MAP.get(ext, "")
                if lang:
                    return f"{lang} Project"
                if ext in (".jpg", ".jpeg", ".png", ".gif"):
                    return "Image Collection"
                if ext in (".mp3", ".wav", ".flac"):
                    return "Music Collection"
                if ext in (".doc", ".docx", ".pdf"):
                    return "Document Collection"

        # Mixed content
        code_exts = {".py", ".js", ".ts", ".java", ".c", ".cpp", ".go", ".rs", ".rb"}
        if any(e in code_exts for e in extensions):
            return "Source Code"

        return "Mixed Contents"

    def _content_tags(self, entries: list[str]) -> list[str]:
        """Generate tags based on archive contents."""
        tags: list[str] = []
        dirs = set()
        for entry in entries:
            parts = Path(entry).parts
            if len(parts) > 1:
                dirs.add(parts[0])

        if len(dirs) == 1:
            tags.append("single-root")
        if any("__pycache__" in e for e in entries):
            tags.append("python-artifacts")
        if any(".git" in e for e in entries):
            tags.append("git-repo")
        if any("node_modules" in e for e in entries):
            tags.append("nodejs")
        if any(e.endswith(".exe") for e in entries):
            tags.append("executable")

        return tags

    @staticmethod
    def _human_size(size: int) -> str:
        """Format bytes as human-readable string."""
        for unit in ("B", "KB", "MB", "GB"):
            if abs(size) < 1024:
                return f"{size:.1f} {unit}"
            size /= 1024  # type: ignore[assignment]
        return f"{size:.1f} TB"
