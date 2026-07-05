"""YAML-based rules engine for SortAI — regex patterns, content rules, custom actions."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

import yaml

from .core import FileInfo


@dataclass
class RuleMatch:
    """Conditions that must all match for a rule to fire."""

    filename_regex: str = ""
    extension: list[str] = field(default_factory=list)
    content_contains: list[str] = field(default_factory=list)
    min_size_mb: float = 0.0
    max_size_mb: float = 0.0
    category: str = ""
    tag: str = ""
    metadata_key: str = ""
    metadata_value: str = ""

    def matches(self, fi: FileInfo) -> bool:
        """Check if FileInfo matches all defined conditions."""
        # Filename regex
        if self.filename_regex:
            if not re.search(self.filename_regex, fi.name, re.IGNORECASE):
                return False

        # Extension filter
        if self.extension:
            exts = [e.lower() if e.startswith(".") else f".{e.lower()}" for e in self.extension]
            if fi.extension.lower() not in exts:
                return False

        # Content keywords
        if self.content_contains:
            text = fi.content_summary.lower()
            meta_text = " ".join(str(v) for v in fi.metadata.values()).lower()
            combined = f"{text} {meta_text}"
            if not any(kw.lower() in combined for kw in self.content_contains):
                return False

        # Size bounds
        size_mb = fi.size / (1024 * 1024)
        if self.min_size_mb > 0 and size_mb < self.min_size_mb:
            return False
        if self.max_size_mb > 0 and size_mb > self.max_size_mb:
            return False

        # Category
        if self.category and fi.category != self.category:
            return False

        # Tag
        if self.tag and self.tag not in fi.tags:
            return False

        # Metadata match
        if self.metadata_key:
            actual = fi.metadata.get(self.metadata_key)
            if actual is None:
                return False
            if self.metadata_value and self.metadata_value not in str(actual):
                return False

        return True


@dataclass
class RuleAction:
    """Action to perform when a rule matches."""

    move_to: str = ""
    rename: str = ""
    copy_to: str = ""
    tag: str = ""

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {}
        if self.move_to:
            d["move_to"] = self.move_to
        if self.rename:
            d["rename"] = self.rename
        if self.copy_to:
            d["copy_to"] = self.copy_to
        if self.tag:
            d["tag"] = self.tag
        return d


@dataclass
class Rule:
    """A single sorting rule with match conditions and an action."""

    name: str
    priority: int = 0
    enabled: bool = True
    match: RuleMatch = field(default_factory=RuleMatch)
    action: RuleAction = field(default_factory=RuleAction)

    def matches(self, fi: FileInfo) -> bool:
        """Check if this rule applies to the given file."""
        if not self.enabled:
            return False
        return self.match.matches(fi)

    def get_action(self) -> dict[str, Any]:
        """Return the action dict for this rule."""
        return self.action.to_dict()


class RulesEngine:
    """Load, manage, and evaluate sorting rules from YAML config."""

    def __init__(self) -> None:
        self.rules: list[Rule] = []
        self._source_path: Optional[Path] = None

    @classmethod
    def from_file(cls, path: str | Path) -> RulesEngine:
        """Load rules from a YAML file."""
        engine = cls()
        engine._source_path = Path(path)
        engine._load(path)
        return engine

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> RulesEngine:
        """Load rules from a dict (already parsed YAML)."""
        engine = cls()
        engine._parse_rules(data)
        return engine

    def _load(self, path: str | Path) -> None:
        """Parse YAML file and populate rules."""
        p = Path(path)
        if not p.exists():
            raise FileNotFoundError(f"Rules file not found: {p}")

        with open(p, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}

        self._parse_rules(data)

    def _parse_rules(self, data: dict[str, Any]) -> None:
        """Parse rules from dict structure."""
        for rule_data in data.get("rules", []):
            match_data = rule_data.get("match", {})
            action_data = rule_data.get("action", {})

            match = RuleMatch(
                filename_regex=match_data.get("filename_regex", ""),
                extension=match_data.get("extension", []),
                content_contains=match_data.get("content_contains", []),
                min_size_mb=match_data.get("min_size_mb", 0),
                max_size_mb=match_data.get("max_size_mb", 0),
                category=match_data.get("category", ""),
                tag=match_data.get("tag", ""),
                metadata_key=match_data.get("metadata_key", ""),
                metadata_value=match_data.get("metadata_value", ""),
            )

            action = RuleAction(
                move_to=action_data.get("move_to", ""),
                rename=action_data.get("rename", ""),
                copy_to=action_data.get("copy_to", ""),
                tag=action_data.get("tag", ""),
            )

            rule = Rule(
                name=rule_data.get("name", "Unnamed Rule"),
                priority=rule_data.get("priority", 0),
                enabled=rule_data.get("enabled", True),
                match=match,
                action=action,
            )
            self.rules.append(rule)

        # Sort by priority (higher = first)
        self.rules.sort(key=lambda r: r.priority, reverse=True)

    def evaluate(self, fi: FileInfo) -> Optional[Rule]:
        """Find the first matching rule for a file."""
        for rule in self.rules:
            if rule.matches(fi):
                return rule
        return None

    def evaluate_all(self, fi: FileInfo) -> list[Rule]:
        """Find all matching rules for a file."""
        return [r for r in self.rules if r.matches(fi)]

    def add_rule(self, rule: Rule) -> None:
        """Add a rule programmatically."""
        self.rules.append(rule)
        self.rules.sort(key=lambda r: r.priority, reverse=True)

    def save(self, path: str | Path | None = None) -> None:
        """Save rules to YAML file."""
        target = Path(path) if path else self._source_path
        if not target:
            raise ValueError("No path specified and no source path known")

        data: dict[str, Any] = {"rules": []}
        for rule in self.rules:
            entry: dict[str, Any] = {
                "name": rule.name,
                "priority": rule.priority,
                "enabled": rule.enabled,
            }
            match_dict: dict[str, Any] = {}
            if rule.match.filename_regex:
                match_dict["filename_regex"] = rule.match.filename_regex
            if rule.match.extension:
                match_dict["extension"] = rule.match.extension
            if rule.match.content_contains:
                match_dict["content_contains"] = rule.match.content_contains
            if rule.match.min_size_mb:
                match_dict["min_size_mb"] = rule.match.min_size_mb
            if rule.match.max_size_mb:
                match_dict["max_size_mb"] = rule.match.max_size_mb
            if rule.match.category:
                match_dict["category"] = rule.match.category
            if rule.match.tag:
                match_dict["tag"] = rule.match.tag
            if match_dict:
                entry["match"] = match_dict

            action_dict = rule.action.to_dict()
            if action_dict:
                entry["action"] = action_dict

            data["rules"].append(entry)

        target.parent.mkdir(parents=True, exist_ok=True)
        with open(target, "w", encoding="utf-8") as f:
            yaml.dump(data, f, default_flow_style=False, allow_unicode=True)

    def __len__(self) -> int:
        return len(self.rules)

    def __repr__(self) -> str:
        return f"RulesEngine({len(self.rules)} rules)"
