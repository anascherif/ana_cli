"""Build and compile the reusable LangGraph workflow."""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

from langchain_core.language_models import BaseChatModel
from langgraph.graph import END, START, StateGraph

from .nodes import make_nodes, should_continue
from .state import AgentState


def _get_db_path() -> Path:
    base = Path(os.environ.get("USERPROFILE", Path.home())) / ".ana"
    base.mkdir(parents=True, exist_ok=True)
    return base / "ana.sqlite"


def build_graph(
    llm: BaseChatModel,
    research_enabled: bool = False,
    checkpointer=None,
):
    """Compile the LangGraph StateGraph.

    Parameters
    ----------
    llm:               Chat model to use in all nodes.
    research_enabled:  Whether to include Tavily research nodes.
    checkpointer:      Optional LangGraph checkpointer (SqliteSaver etc.).
    """
    nodes = make_nodes(llm)

    wf = StateGraph(AgentState)

    # Always-present nodes
    wf.add_node("planner", nodes["plan_node"])
    wf.add_node("generator", nodes["generate_node"])
    wf.add_node("reflector", nodes["reflect_node"])

    if research_enabled:
        wf.add_node("research_plan", nodes["research_plan_node"])
        wf.add_node("research_critique", nodes["research_critique_node"])

        wf.add_edge(START, "planner")
        wf.add_edge("planner", "research_plan")
        wf.add_edge("research_plan", "generator")
        wf.add_edge("generator", "reflector")
        wf.add_conditional_edges(
            "reflector",
            should_continue,
            {"continue": "research_critique", "end": END},
        )
        wf.add_edge("research_critique", "generator")
    else:
        wf.add_edge(START, "planner")
        wf.add_edge("planner", "generator")
        wf.add_edge("generator", "reflector")
        wf.add_conditional_edges(
            "reflector",
            should_continue,
            {"continue": "generator", "end": END},
        )

    return wf.compile(checkpointer=checkpointer)


def get_checkpointer():
    """Return a persistent SqliteSaver (or None if unavailable)."""
    try:
        from langgraph.checkpoint.sqlite import SqliteSaver  # type: ignore

        db_path = _get_db_path()
        conn = sqlite3.connect(str(db_path), check_same_thread=False)
        return SqliteSaver(conn)
    except Exception:  # noqa: BLE001
        # Fall back to in-memory checkpointing if sqlite module unavailable
        try:
            from langgraph.checkpoint.memory import MemorySaver  # type: ignore
            return MemorySaver()
        except Exception:  # noqa: BLE001
            return None
