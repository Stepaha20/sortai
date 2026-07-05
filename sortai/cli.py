"""Click-based CLI for SortAI — scan, organize, duplicates, stats, watch, undo."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Optional

import click

from .core import SortAIEngine, ScanResult, format_size
from .rules import RulesEngine


# ── Helpers ──────────────────────────────────────────────────────────────────

def _load_config(config_path: str | None) -> dict[str, Any]:
    """Load configuration from YAML file."""
    if config_path:
        p = Path(config_path)
    else:
        p = Path.home() / ".sortai" / "config.yaml"

    if p.exists():
        try:
            import yaml
            with open(p, "r", encoding="utf-8") as f:
                return yaml.safe_load(f) or {}
        except Exception:
            pass
    return {}


def _load_rules(rules_path: str | None, config: dict[str, Any]) -> RulesEngine | None:
    """Load rules engine from file."""
    path = rules_path or config.get("rules_file")
    if path:
        p = Path(path).expanduser()
        if p.exists():
            return RulesEngine.from_file(p)
    return None


def _print_scan_result(result: ScanResult) -> None:
    """Pretty-print scan results to terminal."""
    click.echo()
    click.secho("═══ Scan Results ═══", fg="cyan", bold=True)
    click.echo(f"  Total files:   {len(result.files)}")
    click.echo(f"  Total size:    {format_size(result.total_size)}")
    click.echo(f"  Scan time:     {result.scan_time:.2f}s")
    click.echo(f"  Errors:        {len(result.errors)}")
    click.echo()

    # Category breakdown
    click.secho("─── Categories ───", fg="yellow")
    emoji_map = {
        "photos": "📸", "documents": "📄", "music": "🎵",
        "videos": "🎬", "code": "💻", "archives": "📦",
        "fonts": "🔤", "other": "📁",
    }
    for cat, files in sorted(result.categories.items(), key=lambda x: len(x[1]), reverse=True):
        emoji = emoji_map.get(cat, "📁")
        total = sum(f.size for f in files)
        click.echo(f"  {emoji} {cat:<12} {len(files):>5} files  ({format_size(total)})")

    # Duplicate summary
    if result.duplicate_groups:
        click.echo()
        click.secho("─── Duplicates ───", fg="red")
        total_wasted = sum(g.wasted_size for g in result.duplicate_groups)
        click.echo(f"  Groups:  {len(result.duplicate_groups)}")
        click.echo(f"  Wasted:  {format_size(total_wasted)}")

    click.echo()


# ── CLI Commands ─────────────────────────────────────────────────────────────

@click.group()
@click.version_option(version="1.0.0", prog_name="sortai")
def cli() -> None:
    """📂 SortAI — Smart File Organizer.

    Analyze and organize files by content, not just by name.
    """
    pass


@cli.command()
@click.argument("directory", type=click.Path(exists=True))
@click.option("--output", "-o", type=click.Path(), help="Save report to HTML file.")
@click.option("--config", type=click.Path(), help="Path to config.yaml.")
@click.option("--recursive/--no-recursive", default=True, help="Scan recursively.")
@click.option("--max-size", type=float, default=None, help="Max file size in MB to include.")
@click.option("--json-output", is_flag=True, help="Output as JSON.")
def scan(
    directory: str,
    output: Optional[str],
    config: Optional[str],
    recursive: bool,
    max_size: Optional[float],
    json_output: bool,
) -> None:
    """Scan a directory and analyze its contents."""
    cfg = _load_config(config)
    engine = SortAIEngine(directory, config=cfg)
    result = engine.scan(recursive=recursive, max_size_mb=max_size)

    if json_output:
        data = result.summary()
        data["files"] = [f.to_dict() for f in result.files]
        click.echo(json.dumps(data, indent=2))
    else:
        _print_scan_result(result)

    if output:
        from .report import ReportGenerator
        gen = ReportGenerator()
        gen.generate(result, output)
        click.secho(f"  📊 Report saved to: {output}", fg="green")


@cli.command()
@click.argument("directory", type=click.Path(exists=True))
@click.option("--output-dir", "-o", type=click.Path(), help="Destination base directory.")
@click.option("--dry-run", is_flag=True, help="Preview actions without executing.")
@click.option("--rules", type=click.Path(), help="Path to rules.yaml.")
@click.option("--config", type=click.Path(), help="Path to config.yaml.")
@click.option("--yes", "-y", is_flag=True, help="Skip confirmation.")
def organize(
    directory: str,
    output_dir: Optional[str],
    dry_run: bool,
    rules: Optional[str],
    config: Optional[str],
    yes: bool,
) -> None:
    """Organize files into categorized folders."""
    cfg = _load_config(config)
    output = output_dir or cfg.get("output_dir", directory)
    rules_engine = _load_rules(rules, cfg)

    engine = SortAIEngine(directory, output_dir=output, config=cfg)

    click.secho("🔍 Scanning files...", fg="cyan")
    actions = engine.organize(dry_run=dry_run, rules=rules_engine)

    if not actions:
        click.secho("  ✅ No files to organize!", fg="green")
        return

    click.secho(f"\n─── {'DRY RUN: ' if dry_run else ''}Actions ({len(actions)}) ───", fg="yellow")
    for act in actions[:50]:
        icon = "→" if not dry_run or True else "→"
        click.echo(f"  {icon} {act.source.name}")
        click.echo(f"    → {act.destination}")

    if len(actions) > 50:
        click.echo(f"  ... and {len(actions) - 50} more")

    if dry_run:
        click.secho(f"\n  ℹ️  Dry run — no files were moved.", fg="yellow")
        return

    if not yes:
        if not click.confirm(f"\nMove {len(actions)} files?"):
            click.secho("  ❌ Cancelled.", fg="red")
            return

    click.secho(f"  ✅ Moved {len(actions)} files.", fg="green")


@cli.command()
@click.argument("directory", type=click.Path(exists=True))
@click.option("--remove", is_flag=True, help="Remove duplicates (keeps newest).")
@click.option("--strategy", type=click.Choice(["keep_newest", "keep_oldest", "keep_largest"]), default="keep_newest")
@click.option("--dry-run", is_flag=True, help="Preview without removing.")
@click.option("--config", type=click.Path(), help="Path to config.yaml.")
def duplicates(
    directory: str,
    remove: bool,
    strategy: str,
    dry_run: bool,
    config: Optional[str],
) -> None:
    """Find and optionally remove duplicate files."""
    cfg = _load_config(config)
    engine = SortAIEngine(directory, config=cfg)

    click.secho("🔍 Scanning for duplicates...", fg="cyan")
    result = engine.scan()

    if not result.duplicate_groups:
        click.secho("  ✅ No duplicates found!", fg="green")
        return

    total_wasted = sum(g.wasted_size for g in result.duplicate_groups)
    click.secho(f"\n─── Duplicates ({len(result.duplicate_groups)} groups) ───", fg="yellow")

    for group in result.duplicate_groups[:20]:
        click.echo(f"\n  [{group.group_id}] {group.files[0].name}")
        click.echo(f"    Hash: {group.hash_value[:16]}...")
        for fi in group.files:
            click.echo(f"    • {fi.path}")
        click.echo(f"    Wasted: {format_size(group.wasted_size)}")

    if len(result.duplicate_groups) > 20:
        click.echo(f"\n  ... and {len(result.duplicate_groups) - 20} more groups")

    click.echo(f"\n  Total wasted: {format_size(total_wasted)}")

    if remove:
        if dry_run:
            click.secho(f"\n  ℹ️  Dry run — would remove duplicates.", fg="yellow")
        else:
            if click.confirm(f"\nRemove duplicates ({strategy})?"):
                removed = engine.remove_duplicates(strategy=strategy)
                click.secho(f"  ✅ Removed {len(removed)} duplicate files.", fg="green")
            else:
                click.secho("  ❌ Cancelled.", fg="red")


@cli.command()
@click.argument("directory", type=click.Path(exists=True))
@click.option("--config", type=click.Path(), help="Path to config.yaml.")
@click.option("--json-output", is_flag=True, help="Output as JSON.")
def stats(directory: str, config: Optional[str], json_output: bool) -> None:
    """Show detailed statistics about a directory."""
    cfg = _load_config(config)
    engine = SortAIEngine(directory, config=cfg)

    click.secho("📊 Computing statistics...", fg="cyan")
    data = engine.stats()

    if json_output:
        click.echo(json.dumps(data, indent=2))
        return

    click.echo()
    click.secho("═══ Directory Statistics ═══", fg="cyan", bold=True)
    click.echo(f"  Total files:  {data['total_files']}")
    click.echo(f"  Total size:   {data['total_size_human']}")
    click.echo(f"  Scan time:    {data['scan_time']}")
    click.echo(f"  Errors:       {data['errors']}")
    click.echo(f"  Duplicates:   {data['duplicate_groups']} groups")

    click.echo()
    click.secho("─── Top Extensions ───", fg="yellow")
    for ext, count in list(data.get("top_extensions", {}).items())[:15]:
        bar = "█" * min(count, 40)
        click.echo(f"  {ext:<8} {count:>5}  {bar}")

    click.echo()
    click.secho("─── Largest Files ───", fg="yellow")
    for item in data.get("largest_files", []):
        click.echo(f"  {item['size']:>10}  {item['name']}")

    click.echo()


@cli.command()
@click.argument("directory", type=click.Path(exists=True))
@click.option("--rules", type=click.Path(), help="Path to rules.yaml.")
@click.option("--config", type=click.Path(), help="Path to config.yaml.")
def watch(directory: str, rules: Optional[str], config: Optional[str]) -> None:
    """Watch a directory and auto-organize new files."""
    cfg = _load_config(config)
    rules_engine = _load_rules(rules, cfg)

    click.secho(f"👁️  Watching: {directory}", fg="cyan")
    click.secho("  Press Ctrl+C to stop.\n", fg="yellow")

    from .watcher import DirectoryWatcher

    def on_change(path: Path) -> None:
        click.secho(f"  📥 New file: {path.name}", fg="green")
        engine = SortAIEngine(directory, config=cfg)
        actions = engine.organize(rules=rules_engine)
        for act in actions:
            click.echo(f"    → {act.destination}")

    watcher = DirectoryWatcher(directory, callback=on_change, config=cfg)
    try:
        watcher.start()
    except KeyboardInterrupt:
        click.secho("\n  👋 Stopped watching.", fg="yellow")


@cli.command()
@click.option("--batch", "-b", type=int, default=-1, help="Batch index to undo (default: last).")
@click.option("--config", type=click.Path(), help="Path to config.yaml.")
def undo(batch: int, config: Optional[str]) -> None:
    """Undo the last organize operation."""
    cfg = _load_config(config)
    # We need any directory to create engine — use home as dummy
    engine = SortAIEngine(Path.home(), config=cfg)
    restored = engine.undo(batch_index=batch)

    if restored:
        click.secho(f"  ↩️  Restored {restored} files to original locations.", fg="green")
    else:
        click.secho("  ℹ️  Nothing to undo.", fg="yellow")


def main() -> None:
    """Entry point for the CLI."""
    cli()


if __name__ == "__main__":
    main()
