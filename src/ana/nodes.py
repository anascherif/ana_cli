"""LangGraph nodes for the ana workflow."""

from __future__ import annotations

import json
import os
import sys
from functools import partial
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage

from .prompts import (
    ANSWER_PLAN, ANSWER_GENERATE, ANSWER_REFLECT,
    COMPARE_PLAN, COMPARE_GENERATE, COMPARE_REFLECT,
    STUDY_PLAN, STUDY_GENERATE, STUDY_REFLECT,
    RESEARCH_PLAN_QUERIES, RESEARCH_CRITIQUE_QUERIES,
    build_research_section, build_critique_section,
)
from .state import AgentState, Source

def _call_llm(llm: BaseChatModel, prompt: str) -> str:
    response = llm.invoke([HumanMessage(content=prompt)])
    return response.content  # type: ignore[return-value]


def _parse_json_array(text: str) -> list:
    """Extract and parse first JSON array found in text."""
    text = text.strip()
    start = text.find("[")
    end = text.rfind("]") + 1
    if start == -1 or end == 0:
        return []
    try:
        return json.loads(text[start:end])
    except json.JSONDecodeError:
        return []


def _print_progress(label: str, msg: str = "") -> None:
    from rich.console import Console
    console = Console()
    if msg:
        console.print(f"[bold cyan][{label}][/bold cyan] {msg}")
    else:
        console.print(f"[bold cyan][{label}][/bold cyan] ...")

def plan_node(state: AgentState, llm: BaseChatModel) -> dict[str, Any]:
    _print_progress("planner")
    mode = state["mode"]

    if mode == "compare":
        prompt = COMPARE_PLAN.format(
            thing_a=state["thing_a"],
            thing_b=state["thing_b"],
        )
    elif mode == "study":
        prompt = STUDY_PLAN.format(topic=state["topic"])
    else:
        prompt = ANSWER_PLAN.format(question=state["question"])

    plan = _call_llm(llm, prompt)

    if state.get("show_plan"):
        from rich.console import Console
        from rich.panel import Panel
        Console().print(Panel(plan, title="Plan", border_style="dim"))

    return {"plan": plan}

def research_plan_node(state: AgentState, llm: BaseChatModel) -> dict[str, Any]:
    _print_progress("research_plan", "searching the web…")
    prompt = RESEARCH_PLAN_QUERIES.format(
        question=state["question"],
        plan=state.get("plan", ""),
    )
    raw = _call_llm(llm, prompt)
    queries = _parse_json_array(raw)[:3]

    sources = _run_tavily(queries)

    if state.get("show_sources") and sources:
        from rich.console import Console
        Console().print(f"  Found {len(sources)} source(s)")

    return {"research_queries": queries, "sources": sources}

def generate_node(state: AgentState, llm: BaseChatModel) -> dict[str, Any]:
    rev = state.get("revision_count", 0)
    label = "generate" if rev == 0 else f"generate (rev {rev})"
    _print_progress(label)

    mode = state["mode"]
    research_sec = build_research_section(state.get("sources", []))
    critique_sec = build_critique_section(state.get("critique"))

    if mode == "compare":
        prompt = COMPARE_GENERATE.format(
            thing_a=state["thing_a"],
            thing_b=state["thing_b"],
            plan=state.get("plan", ""),
            research_section=research_sec,
            critique_section=critique_sec,
        )
    elif mode == "study":
        prompt = STUDY_GENERATE.format(
            topic=state["topic"],
            plan=state.get("plan", ""),
            research_section=research_sec,
            critique_section=critique_sec,
        )
    else:
        prompt = ANSWER_GENERATE.format(
            question=state["question"],
            plan=state.get("plan", ""),
            research_section=research_sec,
            critique_section=critique_sec,
        )

    draft = _call_llm(llm, prompt)
    return {"draft": draft, "final_output": draft}

def reflect_node(state: AgentState, llm: BaseChatModel) -> dict[str, Any]:
    _print_progress("reflect")
    mode = state["mode"]

    if mode == "compare":
        prompt = COMPARE_REFLECT.format(
            thing_a=state["thing_a"],
            thing_b=state["thing_b"],
            draft=state.get("draft", ""),
        )
    elif mode == "study":
        prompt = STUDY_REFLECT.format(
            topic=state["topic"],
            draft=state.get("draft", ""),
        )
    else:
        prompt = ANSWER_REFLECT.format(
            question=state["question"],
            draft=state.get("draft", ""),
        )

    critique = _call_llm(llm, prompt)
    revision_count = state.get("revision_count", 0) + 1

    if state.get("show_critique"):
        from rich.console import Console
        from rich.panel import Panel
        Console().print(Panel(critique, title="Critique", border_style="dim yellow"))

    return {"critique": critique, "revision_count": revision_count}

def research_critique_node(state: AgentState, llm: BaseChatModel) -> dict[str, Any]:
    _print_progress("research_critique", "searching for additional sources…")
    prompt = RESEARCH_CRITIQUE_QUERIES.format(
        critique=state.get("critique", ""),
        question=state["question"],
    )
    raw = _call_llm(llm, prompt)
    queries = _parse_json_array(raw)[:2]

    sources = _run_tavily(queries)

    if state.get("show_sources") and sources:
        from rich.console import Console
        Console().print(f"  Found {len(sources)} additional source(s)")

    return {"research_queries": state.get("research_queries", []) + queries, "sources": sources}

def should_continue(state: AgentState) -> str:
    if state.get("revision_count", 0) < state.get("max_revisions", 1):
        return "continue"
    return "end"

def _run_tavily(queries: list[str]) -> list[Source]:
    if not queries:
        return []
    api_key = os.getenv("TAVILY_API_KEY")
    if not api_key:
        print(
            "\n[ana] ERROR: --research requires TAVILY_API_KEY.\n"
            "  Windows CMD : set TAVILY_API_KEY=tvly-...\n"
            "  PowerShell  : $env:TAVILY_API_KEY='tvly-...'\n"
            "  Get a key at: https://app.tavily.com\n"
        )
        sys.exit(1)

    try:
        from tavily import TavilyClient
    except ImportError:
        print("[ana] ERROR: tavily-python is not installed.\n  pip install tavily-python\n")
        sys.exit(1)

    client = TavilyClient(api_key=api_key)
    sources: list[Source] = []
    seen_urls: set[str] = set()

    for query in queries:
        try:
            results = client.search(query=query, max_results=2).get("results", [])
            for r in results:
                url = r.get("url", "")
                if url and url not in seen_urls:
                    seen_urls.add(url)
                    sources.append(
                        Source(
                            title=r.get("title", url),
                            url=url,
                            snippet=r.get("content", "")[:300],
                        )
                    )
        except Exception as exc:  # noqa: BLE001
            print(f"  [research] Warning: Tavily query failed — {exc}")

    return sources

def make_nodes(llm: BaseChatModel) -> dict:
    """Return node callables with the llm already bound."""
    return {
        "plan_node": partial(plan_node, llm=llm),
        "research_plan_node": partial(research_plan_node, llm=llm),
        "generate_node": partial(generate_node, llm=llm),
        "reflect_node": partial(reflect_node, llm=llm),
        "research_critique_node": partial(research_critique_node, llm=llm),
    }
