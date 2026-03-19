"""AgentState and Source model shared across the LangGraph workflow."""

from __future__ import annotations

from typing import Annotated, List, Optional
from typing_extensions import TypedDict

from pydantic import BaseModel


class Source(BaseModel):
    """A research source fetched via Tavily."""

    title: str
    url: str
    snippet: str


def _merge_sources(a: List[Source], b: List[Source]) -> List[Source]:
    """Reducer that appends new sources, deduplicating by URL."""
    seen = {s.url for s in a}
    result = list(a)
    for s in b:
        if s.url not in seen:
            seen.add(s.url)
            result.append(s)
    return result


class AgentState(TypedDict):
    mode: str           # "answer" | "compare" | "study"
    question: str       # main prompt / question text
    thing_a: Optional[str]
    thing_b: Optional[str]
    topic: Optional[str]
    plan: Optional[str]
    draft: Optional[str]
    critique: Optional[str]
    revision_count: int
    max_revisions: int
    research_enabled: bool
    sources: Annotated[List[Source], _merge_sources]
    research_queries: List[str]
    final_output: Optional[str]
    provider: str
    model_name: str
    show_plan: bool
    show_critique: bool
    show_sources: bool
    output_format: str   # "text" | "md" | "json"
