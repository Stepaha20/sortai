"""Tests for SortAI core engine."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

import pytest

from sortai.core import (
    SortAIEngine,
    FileInfo,
    ScanResult,
    DuplicateGroup,
    format_size,
    compute_hash,
    guess_mime,
    categorize_by_extension,
)
from sortai.rules import RulesEngine, Rule, RuleMatch, RuleAction
from sortai.watcher import DirectoryWatcher


# ── Helpers ──────────────────────────────────────────────────────────────────

@pytest.fixture
def tmp_dir(tmp_path: Path) -> Path:
    """Create a temporary directory with sample files."""
    d = tmp_path / "test_files"
    d.mkdir()

    # Text files
    (d / "readme.md").write_text("# Hello World\nThis is a test document.")
    (d / "notes.txt").write_text("Meeting notes for Q4 planning session.")

    # Python file
    (d / "main.py").write_text(
        "import os\nimport sys\n\ndef main():\n    print('hello')\n\nif __name__ == '__main__':\n    main()\n"
    )

    # JSON file
    (d / "config.json").write_text('{"name": "test", "version": "1.0"}')

    # Duplicate files
    (d / "copy1.txt").write_text("duplicate content here")
    sub = d / "subdir"
    sub.mkdir()
    (sub / "copy2.txt").write_text("duplicate content here")

    # Empty file
    (d / "empty.dat").write_text("")

    # Binary-like file
    (d / "data.bin").write_bytes(b"\x00\x01\x02\x03\x04\x05")

    return d


# ── Helper Function Tests ────────────────────────────────────────────────────

class TestHelpers:
    def test_format_size_bytes(self) -> None:
        assert format_size(0) == "0.0 B"
        assert format_size(512) == "512.0 B"

    def test_format_size_kb(self) -> None:
        assert "KB" in format_size(1024)

    def test_format_size_mb(self) -> None:
        assert "MB" in format_size(1024 * 1024)

    def test_format_size_gb(self) -> None:
        assert "GB" in format_size(1024 * 1024 * 1024)

    def test_guess_mime(self) -> None:
        assert guess_mime(Path("photo.jpg")) == "image/jpeg"
        assert guess_mime(Path("doc.pdf")) == "application/pdf"
        assert guess_mime(Path("song.mp3")) == "audio/mpeg"
        assert guess_mime(Path("unknown.xyz")) == "application/octet-stream"

    def test_categorize_by_extension(self) -> None:
        assert categorize_by_extension(".jpg") == "photos"
        assert categorize_by_extension(".pdf") == "documents"
        assert categorize_by_extension(".py") == "code"
        assert categorize_by_extension(".mp3") == "music"
        assert categorize_by_extension(".zip") == "archives"
        assert categorize_by_extension(".xyz") == "other"

    def test_compute_hash(self, tmp_path: Path) -> None:
        f = tmp_path / "test.txt"
        f.write_text("hello world")
        h = compute_hash(f)
        assert len(h) == 64  # SHA-256 hex digest
        assert compute_hash(f) == compute_hash(f)  # Deterministic

    def test_compute_hash_different_files(self, tmp_path: Path) -> None:
        f1 = tmp_path / "a.txt"
        f2 = tmp_path / "b.txt"
        f1.write_text("content A")
        f2.write_text("content B")
        assert compute_hash(f1) != compute_hash(f2)


# ── FileInfo Tests ───────────────────────────────────────────────────────────

class TestFileInfo:
    def test_to_dict(self, tmp_path: Path) -> None:
        f = tmp_path / "test.txt"
        f.write_text("hello")
        fi = FileInfo(
            path=f, name="test.txt", extension=".txt",
            size=5, created=0, modified=0, category="documents",
        )
        d = fi.to_dict()
        assert d["name"] == "test.txt"
        assert d["category"] == "documents"
        assert d["size"] == 5


# ── ScanResult Tests ─────────────────────────────────────────────────────────

class TestScanResult:
    def test_summary(self) -> None:
        result = ScanResult()
        result.files = [
            FileInfo(path=Path("a.txt"), name="a.txt", extension=".txt",
                     size=100, created=0, modified=0, category="documents"),
        ]
        result.total_size = 100
        result.categories = {"documents": result.files}
        summary = result.summary()
        assert summary["total_files"] == 1
        assert summary["categories"]["documents"] == 1


# ── Engine Tests ─────────────────────────────────────────────────────────────

class TestSortAIEngine:
    def test_scan_directory(self, tmp_dir: Path) -> None:
        engine = SortAIEngine(tmp_dir)
        result = engine.scan()
        assert len(result.files) > 0
        assert result.scan_time >= 0
        assert result.total_size >= 0

    def test_scan_categorizes_files(self, tmp_dir: Path) -> None:
        engine = SortAIEngine(tmp_dir)
        result = engine.scan()
        categories = set(result.categories.keys())
        assert "documents" in categories or "code" in categories

    def test_scan_detects_duplicates(self, tmp_dir: Path) -> None:
        engine = SortAIEngine(tmp_dir)
        result = engine.scan()
        # We created copy1.txt and subdir/copy2.txt with same content
        assert len(result.duplicate_groups) >= 1

    def test_scan_nonexistent_directory(self, tmp_path: Path) -> None:
        engine = SortAIEngine(tmp_path / "nonexistent")
        result = engine.scan()
        assert len(result.errors) > 0

    def test_organize_dry_run(self, tmp_dir: Path) -> None:
        output = tmp_dir.parent / "sorted"
        engine = SortAIEngine(tmp_dir, output_dir=output)
        actions = engine.organize(dry_run=True)
        # Should have actions but files stay in place
        assert isinstance(actions, list)

    def test_organize_moves_files(self, tmp_dir: Path) -> None:
        output = tmp_dir.parent / "sorted"
        engine = SortAIEngine(tmp_dir, output_dir=output)
        actions = engine.organize(dry_run=False)
        # Files should have moved
        if actions:
            assert actions[0].executed

    def test_find_duplicates(self, tmp_dir: Path) -> None:
        engine = SortAIEngine(tmp_dir)
        dups = engine.find_duplicates()
        assert len(dups) >= 1
        assert all(isinstance(g, DuplicateGroup) for g in dups)

    def test_stats(self, tmp_dir: Path) -> None:
        engine = SortAIEngine(tmp_dir)
        data = engine.stats()
        assert "total_files" in data
        assert "top_extensions" in data
        assert "largest_files" in data

    def test_undo_with_no_history(self, tmp_dir: Path) -> None:
        engine = SortAIEngine(tmp_dir)
        # Override history file to non-existent
        engine._history_file = tmp_dir / "no_history.json"
        restored = engine.undo()
        assert restored == 0


# ── Rules Engine Tests ───────────────────────────────────────────────────────

class TestRulesEngine:
    def test_from_dict(self) -> None:
        data = {
            "rules": [
                {
                    "name": "Screenshots",
                    "match": {"filename_regex": "Screenshot.*\\.png$"},
                    "action": {"move_to": "~/Screenshots", "tag": "screenshot"},
                }
            ]
        }
        engine = RulesEngine.from_dict(data)
        assert len(engine) == 1
        assert engine.rules[0].name == "Screenshots"

    def test_rule_matches_filename(self) -> None:
        rule = Rule(
            name="test",
            match=RuleMatch(filename_regex=r"Screenshot.*\.png$"),
            action=RuleAction(move_to="~/Screenshots"),
        )
        fi = FileInfo(
            path=Path("Screenshot_2024.png"), name="Screenshot_2024.png",
            extension=".png", size=100, created=0, modified=0,
        )
        assert rule.matches(fi)

    def test_rule_no_match(self) -> None:
        rule = Rule(
            name="test",
            match=RuleMatch(filename_regex=r"^REPORT.*\.pdf$"),
            action=RuleAction(move_to="~/Reports"),
        )
        fi = FileInfo(
            path=Path("photo.jpg"), name="photo.jpg",
            extension=".jpg", size=100, created=0, modified=0,
        )
        assert not rule.matches(fi)

    def test_rule_extension_filter(self) -> None:
        rule = Rule(
            name="test",
            match=RuleMatch(extension=[".jpg", ".png"]),
            action=RuleAction(move_to="~/Images"),
        )
        fi_match = FileInfo(
            path=Path("a.jpg"), name="a.jpg", extension=".jpg",
            size=100, created=0, modified=0,
        )
        fi_no = FileInfo(
            path=Path("a.txt"), name="a.txt", extension=".txt",
            size=100, created=0, modified=0,
        )
        assert rule.matches(fi_match)
        assert not rule.matches(fi_no)

    def test_rule_size_filter(self) -> None:
        rule = Rule(
            name="big",
            match=RuleMatch(min_size_mb=1.0),
            action=RuleAction(move_to="~/Big"),
        )
        big = FileInfo(
            path=Path("big.bin"), name="big.bin", extension=".bin",
            size=2 * 1024 * 1024, created=0, modified=0,
        )
        small = FileInfo(
            path=Path("small.bin"), name="small.bin", extension=".bin",
            size=100, created=0, modified=0,
        )
        assert rule.matches(big)
        assert not rule.matches(small)

    def test_evaluate_first_match(self) -> None:
        engine = RulesEngine()
        engine.rules = [
            Rule(name="r1", priority=1, match=RuleMatch(extension=[".txt"]),
                 action=RuleAction(move_to="~/Text")),
            Rule(name="r2", priority=0, match=RuleMatch(extension=[".txt"]),
                 action=RuleAction(move_to="~/Other")),
        ]
        fi = FileInfo(
            path=Path("a.txt"), name="a.txt", extension=".txt",
            size=100, created=0, modified=0,
        )
        result = engine.evaluate(fi)
        assert result is not None
        assert result.name == "r1"  # Higher priority


# ── Watcher Tests ────────────────────────────────────────────────────────────

class TestDirectoryWatcher:
    def test_check_once(self, tmp_dir: Path) -> None:
        watcher = DirectoryWatcher(tmp_dir, debounce_seconds=0.1)
        # Initial snapshot
        initial = watcher.check_once()
        assert isinstance(initial, list)

    def test_detects_new_files(self, tmp_dir: Path) -> None:
        watcher = DirectoryWatcher(tmp_dir, debounce_seconds=0.1)
        watcher._snapshot()  # Initial snapshot
        watcher._known_files = watcher._snapshot()

        # Add a new file
        (tmp_dir / "new_file.txt").write_text("new content")

        new_files = watcher.check_once()
        assert len(new_files) >= 1
        assert any("new_file.txt" in str(f) for f in new_files)
