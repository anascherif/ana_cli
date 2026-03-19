"""Typer CLI — commands: answer (default), compare, study."""

from __future__ import annotations

import os
import sys
import uuid
from pathlib import Path
from typing import Optional

import typer
from dotenv import load_dotenv
from rich.console import Console

load_dotenv()

app = typer.Typer(
    name="ana",
    help="AI-powered CLI: answers, comparisons, and study sessions.",
    add_completion=False,
    no_args_is_help=True,
)
console = Console()

_OPT_REVISIONS = typer.Option(1, "--revisions", "-r", help="Number of revision loops (default 1).")
_OPT_THREAD_ID = typer.Option(None, "--thread-id", help="Checkpoint thread ID (auto-generated if omitted).")
_OPT_RESEARCH   = typer.Option(False, "--research", is_flag=True, help="Enable Tavily web research.")
_OPT_SHOW_PLAN  = typer.Option(False, "--show-plan", is_flag=True, help="Print the planner output.")
_OPT_SHOW_CRIT  = typer.Option(False, "--show-critique", is_flag=True, help="Print the reflect critique.")
_OPT_SHOW_SRC   = typer.Option(False, "--show-sources", is_flag=True, help="Print source table (research only).")
_OPT_FORMAT     = typer.Option("text", "--format", "-f", help="Output format: text | md | json.")
_OPT_PROVIDER   = typer.Option(
    "gemini",
    "--provider",
    "-p",
    help="LLM provider: gemini | ollama | openai | openrouter.",
)
_OPT_MODEL      = typer.Option(None, "--model", "-m", help="Override model name.")
_OPT_SAVE       = typer.Option(False, "--save", is_flag=True, help="Save output to ~/.ana/outputs/<thread>.md.")

def _make_thread_id() -> str:
    return uuid.uuid4().hex[:8]


def _validate_research(research: bool) -> None:
    if research and not os.getenv("TAVILY_API_KEY"):
        console.print(
            "\n[red][ana] ERROR:[/red] --research requires TAVILY_API_KEY.\n"
            "  Windows CMD : set TAVILY_API_KEY=tvly-...\n"
            "  PowerShell  : $env:TAVILY_API_KEY='tvly-...'\n"
            "  Get a key   : https://app.tavily.com\n"
        )
        raise typer.Exit(1)


def _run_graph(initial_state: dict, thread_id: str, research: bool) -> dict:
    """Build, compile and run the LangGraph workflow."""
    from .graph import build_graph, get_checkpointer
    from .llm import get_chat_model

    llm = get_chat_model(
        provider=initial_state["provider"],
        model=initial_state["model_name"] or None,
    )
    checkpointer = get_checkpointer()
    graph = build_graph(llm, research_enabled=research, checkpointer=checkpointer)

    config = {"configurable": {"thread_id": thread_id}}
    final_state: dict = {}

    for chunk in graph.stream(initial_state, config=config, stream_mode="values"):
        final_state = chunk

    return final_state


def _finish(
    final_state: dict,
    thread_id: str,
    *,
    output_format: str,
    save: bool,
    mode: str,
    question: str = "",
    thing_a: str = "",
    thing_b: str = "",
    topic: str = "",
    show_sources: bool = False,
) -> None:
    from .render import render_output, save_output

    content = final_state.get("final_output", "")
    sources = final_state.get("sources", [])
    plan    = final_state.get("plan") if final_state.get("show_plan") else None

    rendered = render_output(
        content,
        output_format=output_format,
        sources=sources,
        mode=mode,
        thing_a=thing_a,
        thing_b=thing_b,
        topic=topic,
        question=question,
        plan=plan,
        show_sources=show_sources,
    )

    if save or output_format == "md":
        path = save_output(rendered, thread_id)
        console.print(f"\n[dim]Saved → {path}[/dim]")

    console.print(f"\n[dim]Thread: {thread_id}[/dim]")

@app.command("answer")
def cmd_answer(
    question: str = typer.Argument(..., help="The question to answer."),
    revisions: int   = _OPT_REVISIONS,
    thread_id: Optional[str] = _OPT_THREAD_ID,
    research: bool   = _OPT_RESEARCH,
    show_plan: bool  = _OPT_SHOW_PLAN,
    show_critique: bool = _OPT_SHOW_CRIT,
    show_sources: bool  = _OPT_SHOW_SRC,
    output_format: str  = _OPT_FORMAT,
    provider: str    = _OPT_PROVIDER,
    model: Optional[str] = _OPT_MODEL,
    save: bool       = _OPT_SAVE,
) -> None:
    """Answer a question with an AI-powered plan→generate→reflect loop."""
    _validate_research(research)
    tid = thread_id or _make_thread_id()
    console.print(f"[dim]Thread: {tid}[/dim]")

    initial: dict = {
        "mode": "answer",
        "question": question,
        "thing_a": None,
        "thing_b": None,
        "topic": None,
        "plan": None,
        "draft": None,
        "critique": None,
        "revision_count": 0,
        "max_revisions": revisions,
        "research_enabled": research,
        "sources": [],
        "research_queries": [],
        "final_output": None,
        "provider": provider,
        "model_name": model or "",
        "show_plan": show_plan,
        "show_critique": show_critique,
        "show_sources": show_sources,
        "output_format": output_format,
    }

    final = _run_graph(initial, tid, research)
    _finish(
        final, tid,
        output_format=output_format,
        save=save,
        mode="answer",
        question=question,
        show_sources=show_sources,
    )

@app.command("compare")
def cmd_compare(
    thing_a: str = typer.Argument(..., help="First thing to compare."),
    thing_b: str = typer.Argument(..., help="Second thing to compare."),
    revisions: int   = _OPT_REVISIONS,
    thread_id: Optional[str] = _OPT_THREAD_ID,
    research: bool   = _OPT_RESEARCH,
    show_plan: bool  = _OPT_SHOW_PLAN,
    show_critique: bool = _OPT_SHOW_CRIT,
    show_sources: bool  = _OPT_SHOW_SRC,
    output_format: str  = _OPT_FORMAT,
    provider: str    = _OPT_PROVIDER,
    model: Optional[str] = _OPT_MODEL,
    save: bool       = _OPT_SAVE,
) -> None:
    """Compare two things with a structured table + narrative."""
    _validate_research(research)
    tid = thread_id or _make_thread_id()
    console.print(f"[dim]Thread: {tid}[/dim]")

    initial: dict = {
        "mode": "compare",
        "question": f"Compare {thing_a} vs {thing_b}",
        "thing_a": thing_a,
        "thing_b": thing_b,
        "topic": None,
        "plan": None,
        "draft": None,
        "critique": None,
        "revision_count": 0,
        "max_revisions": revisions,
        "research_enabled": research,
        "sources": [],
        "research_queries": [],
        "final_output": None,
        "provider": provider,
        "model_name": model or "",
        "show_plan": show_plan,
        "show_critique": show_critique,
        "show_sources": show_sources,
        "output_format": output_format,
    }

    final = _run_graph(initial, tid, research)
    _finish(
        final, tid,
        output_format=output_format,
        save=save,
        mode="compare",
        thing_a=thing_a,
        thing_b=thing_b,
        show_sources=show_sources,
    )

@app.command("study")
def cmd_study(
    topic: str = typer.Argument(..., help="Topic to study."),
    quiz: int = typer.Option(3, "--quiz", "-q", help="Number of quiz questions (0 to skip quiz)."),
    revisions: int   = _OPT_REVISIONS,
    thread_id: Optional[str] = _OPT_THREAD_ID,
    research: bool   = _OPT_RESEARCH,
    show_plan: bool  = _OPT_SHOW_PLAN,
    show_critique: bool = _OPT_SHOW_CRIT,
    show_sources: bool  = _OPT_SHOW_SRC,
    output_format: str  = _OPT_FORMAT,
    provider: str    = _OPT_PROVIDER,
    model: Optional[str] = _OPT_MODEL,
    save: bool       = _OPT_SAVE,
) -> None:
    """Learn a topic with a lesson + optional interactive quiz."""
    _validate_research(research)
    tid = thread_id or _make_thread_id()
    console.print(f"[dim]Thread: {tid}[/dim]")

    initial: dict = {
        "mode": "study",
        "question": f"Teach me about {topic}",
        "thing_a": None,
        "thing_b": None,
        "topic": topic,
        "plan": None,
        "draft": None,
        "critique": None,
        "revision_count": 0,
        "max_revisions": revisions,
        "research_enabled": research,
        "sources": [],
        "research_queries": [],
        "final_output": None,
        "provider": provider,
        "model_name": model or "",
        "show_plan": show_plan,
        "show_critique": show_critique,
        "show_sources": show_sources,
        "output_format": output_format,
    }

    final = _run_graph(initial, tid, research)
    _finish(
        final, tid,
        output_format=output_format,
        save=save,
        mode="study",
        topic=topic,
        show_sources=show_sources,
    )
    if quiz > 0 and output_format != "json":
        lesson = final.get("final_output", "")
        if lesson:
            from .llm import get_chat_model
            from .study import run_quiz

            llm = get_chat_model(provider=provider, model=model or None)
            run_quiz(llm, lesson=lesson, topic=topic, n=quiz)

def main() -> None:
    """Package entrypoint — routes bare `ana "QUESTION"` to `ana answer`."""
    # Ensure UTF-8 output on Windows (avoids cp1252 UnicodeEncodeError)
    if sys.platform == "win32":
        for stream in (sys.stdout, sys.stderr):
            if hasattr(stream, "reconfigure"):
                try:
                    stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
                except Exception:
                    pass

    # If first real arg is not a known subcommand, inject "answer"
    known = {"answer", "compare", "study", "--help", "-h", "--version", "--install-completion"}
    if len(sys.argv) > 1 and sys.argv[1] not in known and not sys.argv[1].startswith("-"):
        sys.argv.insert(1, "answer")
    app()
