"""Output renderers: text, markdown, JSON, citations, comparison table."""

from __future__ import annotations

import json
from typing import List, Optional

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.table import Table

from .state import Source

console = Console()

def deduplicate_sources(sources: List[Source]) -> List[Source]:
    """Return sources with duplicates (by URL) removed, preserving order."""
    seen: set[str] = set()
    result: List[Source] = []
    for s in sources:
        if s.url not in seen:
            seen.add(s.url)
            result.append(s)
    return result


def format_citations(sources: List[Source], text: str) -> str:
    """Append a Sources section to *text* if sources are present."""
    if not sources:
        return text
    lines = [text, "", "---", "**Sources**", ""]
    for i, s in enumerate(sources, 1):
        lines.append(f"[{i}] [{s.title}]({s.url})")
        if s.snippet:
            lines.append(f"    > {s.snippet[:160]}")
    return "\n".join(lines)

def format_comparison_table(thing_a: str, thing_b: str, content: str) -> str:
    """Extract the markdown table from *content* and render it via rich.
    Returns the original content unchanged — rendering happens as a side-effect.
    """
    return content


def render_comparison_rich(thing_a: str, thing_b: str, content: str) -> None:
    """Render a comparison result using rich tables where applicable."""
    if "| Dimension |" in content or "| --- |" in content or "|---" in content:
        console.print(Markdown(content))
    else:
        console.print(Markdown(content))

def render_output(
    content: str,
    *,
    output_format: str = "text",
    sources: Optional[List[Source]] = None,
    mode: str = "answer",
    thing_a: str = "",
    thing_b: str = "",
    topic: str = "",
    question: str = "",
    plan: Optional[str] = None,
    show_sources: bool = False,
) -> str:
    """Render the final output and return the string representation."""
    sources = deduplicate_sources(sources or [])

    if output_format == "json":
        data: dict = {"mode": mode, "output": content}
        if question:
            data["question"] = question
        if thing_a:
            data["thing_a"] = thing_a
        if thing_b:
            data["thing_b"] = thing_b
        if topic:
            data["topic"] = topic
        if plan:
            data["plan"] = plan
        if sources:
            data["sources"] = [s.model_dump() for s in sources]
        rendered = json.dumps(data, indent=2, ensure_ascii=False)
        console.print(rendered)
        return rendered
    if sources:
        full_content = format_citations(sources, content)
    else:
        full_content = content

    if output_format == "md":
        console.print(full_content)
        return full_content
    if mode == "compare":
        render_comparison_rich(thing_a, thing_b, full_content)
    else:
        console.print(Markdown(full_content))

    if show_sources and sources:
        tbl = Table(title="Sources", show_lines=True)
        tbl.add_column("#", style="dim", width=3)
        tbl.add_column("Title")
        tbl.add_column("URL", style="blue")
        for i, s in enumerate(sources, 1):
            tbl.add_row(str(i), s.title, s.url)
        console.print(tbl)

    return full_content

def save_output(content: str, thread_id: str) -> str:
    """Save *content* to ~/.ana/outputs/<thread_id>.md and return the path."""
    import os
    from pathlib import Path

    out_dir = Path(os.environ.get("USERPROFILE", Path.home())) / ".ana" / "outputs"
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{thread_id}.md"
    path.write_text(content, encoding="utf-8")
    return str(path)
