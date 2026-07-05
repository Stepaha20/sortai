"""HTML report generator with charts for SortAI scan results."""

from __future__ import annotations

import html
import time
from pathlib import Path
from typing import Any

from .core import ScanResult, format_size


class ReportGenerator:
    """Generate HTML reports from scan results with embedded CSS charts."""

    def generate(self, result: ScanResult, output_path: str | Path) -> Path:
        """Generate an HTML report and write it to disk."""
        p = Path(output_path)
        p.parent.mkdir(parents=True, exist_ok=True)

        content = self._build_html(result)
        p.write_text(content, encoding="utf-8")
        return p

    def _build_html(self, result: ScanResult) -> str:
        """Build the full HTML document."""
        summary = result.summary()
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")

        cat_chart = self._category_chart(result.categories)
        ext_chart = self._extension_chart(result.files)
        dup_table = self._duplicates_table(result.duplicate_groups)
        file_table = self._file_table(result.files)

        return f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>📂 SortAI Report — {timestamp}</title>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
               background: #0f172a; color: #e2e8f0; padding: 2rem; }}
        .container {{ max-width: 1200px; margin: 0 auto; }}
        h1 {{ color: #38bdf8; font-size: 2rem; margin-bottom: 0.5rem; }}
        h2 {{ color: #7dd3fc; font-size: 1.4rem; margin: 2rem 0 1rem; border-bottom: 1px solid #1e293b; padding-bottom: 0.5rem; }}
        .meta {{ color: #94a3b8; font-size: 0.9rem; margin-bottom: 2rem; }}
        .stats-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 1rem; margin-bottom: 2rem; }}
        .stat-card {{ background: #1e293b; border-radius: 12px; padding: 1.5rem; text-align: center; }}
        .stat-value {{ font-size: 2rem; font-weight: 700; color: #38bdf8; }}
        .stat-label {{ font-size: 0.85rem; color: #94a3b8; margin-top: 0.25rem; }}
        .chart {{ background: #1e293b; border-radius: 12px; padding: 1.5rem; margin-bottom: 1.5rem; }}
        .bar-row {{ display: flex; align-items: center; margin: 0.4rem 0; }}
        .bar-label {{ width: 120px; font-size: 0.85rem; color: #cbd5e1; text-align: right; padding-right: 1rem; }}
        .bar-track {{ flex: 1; background: #334155; border-radius: 4px; height: 24px; overflow: hidden; }}
        .bar-fill {{ height: 100%; border-radius: 4px; transition: width 0.5s ease;
                     background: linear-gradient(90deg, #38bdf8, #818cf8); }}
        .bar-value {{ width: 80px; font-size: 0.8rem; color: #94a3b8; padding-left: 0.5rem; }}
        table {{ width: 100%; border-collapse: collapse; margin-bottom: 1.5rem; }}
        th {{ background: #1e293b; color: #7dd3fc; text-align: left; padding: 0.75rem; font-size: 0.85rem; }}
        td {{ padding: 0.6rem 0.75rem; border-bottom: 1px solid #1e293b; font-size: 0.85rem; }}
        tr:hover td {{ background: #1e293b; }}
        .dup-group {{ background: #1e293b; border-radius: 8px; padding: 1rem; margin-bottom: 1rem; }}
        .dup-header {{ color: #fb923c; font-weight: 600; margin-bottom: 0.5rem; }}
        .dup-file {{ color: #94a3b8; font-size: 0.85rem; padding-left: 1rem; }}
        .error {{ color: #f87171; }}
    </style>
</head>
<body>
<div class="container">
    <h1>📂 SortAI Report</h1>
    <p class="meta">Generated: {timestamp} | Scan time: {summary['scan_time']}</p>

    <div class="stats-grid">
        <div class="stat-card">
            <div class="stat-value">{summary['total_files']}</div>
            <div class="stat-label">Total Files</div>
        </div>
        <div class="stat-card">
            <div class="stat-value">{summary['total_size_human']}</div>
            <div class="stat-label">Total Size</div>
        </div>
        <div class="stat-card">
            <div class="stat-value">{len(summary['categories'])}</div>
            <div class="stat-label">Categories</div>
        </div>
        <div class="stat-card">
            <div class="stat-value">{summary['duplicate_groups']}</div>
            <div class="stat-label">Duplicate Groups</div>
        </div>
    </div>

    <h2>📁 Categories</h2>
    <div class="chart">{cat_chart}</div>

    <h2>📋 Top Extensions</h2>
    <div class="chart">{ext_chart}</div>

    <h2>🔄 Duplicates</h2>
    {dup_table}

    <h2>📄 All Files</h2>
    {file_table}

    {self._errors_section(result.errors)}
</div>
</body>
</html>"""

    def _category_chart(self, categories: dict[str, list[Any]]) -> str:
        """Generate horizontal bar chart for categories."""
        if not categories:
            return "<p>No categories found.</p>"

        emoji_map = {
            "photos": "📸", "documents": "📄", "music": "🎵",
            "videos": "🎬", "code": "💻", "archives": "📦",
            "fonts": "🔤", "other": "📁",
        }
        max_count = max(len(v) for v in categories.values())
        rows: list[str] = []

        for cat, files in sorted(categories.items(), key=lambda x: len(x[1]), reverse=True):
            count = len(files)
            pct = (count / max_count * 100) if max_count else 0
            emoji = emoji_map.get(cat, "📁")
            total_size = format_size(sum(f.size for f in files))
            rows.append(
                f'<div class="bar-row">'
                f'<span class="bar-label">{emoji} {html.escape(cat)}</span>'
                f'<div class="bar-track"><div class="bar-fill" style="width:{pct}%"></div></div>'
                f'<span class="bar-value">{count} ({total_size})</span>'
                f'</div>'
            )

        return "\n".join(rows)

    def _extension_chart(self, files: list[Any]) -> str:
        """Generate bar chart for top extensions."""
        ext_counts: dict[str, int] = {}
        for f in files:
            ext = f.extension.lower() or "(none)"
            ext_counts[ext] = ext_counts.get(ext, 0) + 1

        sorted_exts = sorted(ext_counts.items(), key=lambda x: x[1], reverse=True)[:15]
        if not sorted_exts:
            return "<p>No extensions found.</p>"

        max_count = sorted_exts[0][1]
        rows: list[str] = []
        for ext, count in sorted_exts:
            pct = count / max_count * 100
            rows.append(
                f'<div class="bar-row">'
                f'<span class="bar-label">{html.escape(ext)}</span>'
                f'<div class="bar-track"><div class="bar-fill" style="width:{pct}%"></div></div>'
                f'<span class="bar-value">{count}</span>'
                f'</div>'
            )

        return "\n".join(rows)

    def _duplicates_table(self, groups: list[Any]) -> str:
        """Generate duplicate groups display."""
        if not groups:
            return '<p style="color:#4ade80">✅ No duplicates found!</p>'

        parts = [
            f'<p style="color:#fb923c">Found {len(groups)} duplicate groups '
            f'({format_size(sum(g.wasted_size for g in groups))} wasted)</p>'
        ]

        for group in groups[:20]:
            parts.append(f'<div class="dup-group">')
            parts.append(f'<div class="dup-header">[{group.group_id}] — {group.files[0].name} '
                        f'({format_size(group.files[0].size)} each)</div>')
            for fi in group.files:
                parts.append(f'<div class="dup-file">• {html.escape(str(fi.path))}</div>')
            parts.append(f'<div class="dup-file" style="color:#fb923c">Wasted: {format_size(group.wasted_size)}</div>')
            parts.append('</div>')

        if len(groups) > 20:
            parts.append(f'<p>... and {len(groups) - 20} more groups</p>')

        return "\n".join(parts)

    def _file_table(self, files: list[Any]) -> str:
        """Generate file listing table."""
        rows: list[str] = []
        for fi in sorted(files, key=lambda x: x.size, reverse=True)[:200]:
            cat_emoji = {
                "photos": "📸", "documents": "📄", "music": "🎵",
                "videos": "🎬", "code": "💻", "archives": "📦",
            }.get(fi.category, "📁")
            dup = f' ⚠️ {fi.duplicate_group}' if fi.duplicate_group else ''
            tags = ", ".join(fi.tags[:3]) if fi.tags else ""
            rows.append(
                f"<tr>"
                f"<td>{cat_emoji} {html.escape(fi.name)}</td>"
                f"<td>{format_size(fi.size)}</td>"
                f"<td>{html.escape(fi.category)}</td>"
                f"<td>{html.escape(fi.analyzer_used)}</td>"
                f"<td>{html.escape(tags)}</td>"
                f"<td>{dup}</td>"
                f"</tr>"
            )

        return (
            "<table><thead><tr>"
            "<th>Name</th><th>Size</th><th>Category</th>"
            "<th>Analyzer</th><th>Tags</th><th>Status</th>"
            "</tr></thead><tbody>"
            + "\n".join(rows)
            + "</tbody></table>"
        )

    def _errors_section(self, errors: list[str]) -> str:
        """Generate errors section if any."""
        if not errors:
            return ""
        items = "".join(f"<li>{html.escape(e)}</li>" for e in errors[:50])
        return f'<h2 class="error">⚠️ Errors ({len(errors)})</h2><ul class="error">{items}</ul>'
