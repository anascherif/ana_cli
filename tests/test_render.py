"""Tests for render.py pure functions."""

from __future__ import annotations

import pytest

from ana.state import Source
from ana.render import deduplicate_sources, format_citations, format_comparison_table

def test_deduplicate_sources_removes_duplicate_urls():
    sources = [
        Source(title="A", url="https://example.com", snippet="first"),
        Source(title="A again", url="https://example.com", snippet="second"),
        Source(title="B", url="https://other.com", snippet="third"),
    ]
    result = deduplicate_sources(sources)
    assert len(result) == 2
    assert result[0].url == "https://example.com"
    assert result[0].title == "A"           # first occurrence kept
    assert result[1].url == "https://other.com"


def test_deduplicate_sources_empty():
    assert deduplicate_sources([]) == []


def test_deduplicate_sources_all_unique():
    sources = [
        Source(title="A", url="https://a.com", snippet=""),
        Source(title="B", url="https://b.com", snippet=""),
        Source(title="C", url="https://c.com", snippet=""),
    ]
    assert len(deduplicate_sources(sources)) == 3

def test_format_citations_adds_sources_section():
    sources = [
        Source(title="Wiki Page", url="https://en.wikipedia.org/wiki/Test", snippet="A test snippet."),
        Source(title="Blog Post", url="https://blog.example.com/post", snippet="Another snippet."),
    ]
    text = "This is the answer [1] and more info [2]."
    result = format_citations(sources, text)

    assert "**Sources**" in result
    assert "[1]" in result
    assert "Wiki Page" in result
    assert "https://en.wikipedia.org/wiki/Test" in result
    assert "[2]" in result
    assert "Blog Post" in result


def test_format_citations_no_sources_returns_unchanged():
    text = "Plain answer with no sources."
    assert format_citations([], text) == text


def test_format_citations_snippet_truncated():
    long_snippet = "x" * 500
    sources = [Source(title="T", url="https://x.com", snippet=long_snippet)]
    result = format_citations(sources, "answer")
    # snippet in output should be at most 160 chars
    lines = [l for l in result.splitlines() if "x" * 10 in l]
    for line in lines:
        # strip markdown quote prefix
        content = line.lstrip(" >").strip()
        assert len(content) <= 160 + 5  # small tolerance for ellipsis etc.

def test_format_comparison_table_returns_content():
    content = "## Comparison Table\n| A | B |\n|---|---|\n| x | y |"
    result = format_comparison_table("Python", "JavaScript", content)
    assert "Python" in result or content in result or "Comparison" in result


def test_format_comparison_table_preserves_content():
    content = "some comparison content"
    result = format_comparison_table("A", "B", content)
    assert content in result
