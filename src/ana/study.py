"""Interactive quiz generation, asking, and grading for study mode."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import List

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from .prompts import QUIZ_GENERATE, QUIZ_GRADE

console = Console()


@dataclass
class QuizQuestion:
    question: str
    answer: str
    explanation: str


@dataclass
class GradeResult:
    index: int
    score: float        # 0 / 0.5 / 1
    feedback: str


def generate_quiz(llm: BaseChatModel, lesson: str, n: int) -> List[QuizQuestion]:
    """Ask the LLM to generate *n* quiz questions from *lesson*."""
    prompt = QUIZ_GENERATE.format(n=n, lesson=lesson)
    response = llm.invoke([HumanMessage(content=prompt)])
    raw = response.content  # type: ignore[union-attr]

    # Parse JSON array
    raw = raw.strip()
    start = raw.find("[")
    end = raw.rfind("]") + 1
    if start == -1 or end == 0:
        console.print("[yellow]Warning: could not parse quiz JSON, using 0 questions.[/yellow]")
        return []

    try:
        items = json.loads(raw[start:end])
    except json.JSONDecodeError:
        console.print("[yellow]Warning: invalid quiz JSON.[/yellow]")
        return []

    questions = []
    for item in items[:n]:
        questions.append(
            QuizQuestion(
                question=item.get("question", ""),
                answer=item.get("answer", ""),
                explanation=item.get("explanation", ""),
            )
        )
    return questions


def ask_questions(questions: List[QuizQuestion]) -> List[str]:
    """Present each question interactively and collect user answers."""
    console.print()
    console.rule("[bold]Quiz Time[/bold]")
    user_answers: List[str] = []

    for i, q in enumerate(questions, 1):
        console.print(f"\n[bold]Q{i}.[/bold] {q.question}")
        answer = input("  Your answer: ").strip()
        user_answers.append(answer)

    return user_answers


def grade_answers(
    llm: BaseChatModel,
    questions: List[QuizQuestion],
    user_answers: List[str],
) -> List[GradeResult]:
    """Send all Q&A pairs to the LLM for grading."""
    pairs = []
    for i, (q, ua) in enumerate(zip(questions, user_answers)):
        pairs.append(
            f"Q{i}: {q.question}\n"
            f"  Expected: {q.answer}\n"
            f"  Student answered: {ua}\n"
            f"  Explanation: {q.explanation}"
        )

    prompt = QUIZ_GRADE.format(qa_pairs="\n\n".join(pairs))
    response = llm.invoke([HumanMessage(content=prompt)])
    raw = response.content  # type: ignore[union-attr]

    raw = raw.strip()
    start = raw.find("[")
    end = raw.rfind("]") + 1
    grades: List[GradeResult] = []

    if start != -1 and end != 0:
        try:
            items = json.loads(raw[start:end])
            for item in items:
                grades.append(
                    GradeResult(
                        index=item.get("index", 0),
                        score=float(item.get("score", 0)),
                        feedback=item.get("feedback", ""),
                    )
                )
        except (json.JSONDecodeError, ValueError):
            pass

    # Fallback: mark all as 0 if parsing failed
    if not grades:
        grades = [GradeResult(index=i, score=0, feedback="(grading failed)") for i in range(len(questions))]

    return grades


def show_results(
    questions: List[QuizQuestion],
    user_answers: List[str],
    grades: List[GradeResult],
    topic: str,
) -> None:
    """Print score table, per-question feedback, and study suggestions."""
    total = sum(g.score for g in grades)
    max_score = len(questions)
    pct = int(total / max_score * 100) if max_score else 0

    console.print()
    console.rule("[bold green]Results[/bold green]")

    # Score table
    tbl = Table(show_lines=True)
    tbl.add_column("#", style="dim", width=3)
    tbl.add_column("Question", min_width=30)
    tbl.add_column("Your Answer", min_width=20)
    tbl.add_column("Score", justify="center", width=7)
    tbl.add_column("Feedback")

    to_review: List[str] = []
    for i, (q, ua, g) in enumerate(zip(questions, user_answers, grades), 1):
        score_str = (
            "[green]✓[/green]" if g.score == 1
            else "[yellow]½[/yellow]" if g.score == 0.5
            else "[red]✗[/red]"
        )
        tbl.add_row(str(i), q.question[:60], ua[:40] or "(no answer)", score_str, g.feedback[:80])
        if g.score < 1:
            to_review.append(q.question)

    console.print(tbl)

    # Final score
    color = "green" if pct >= 80 else "yellow" if pct >= 50 else "red"
    console.print(
        Panel(
            f"[{color}]Score: {total:.1f} / {max_score}  ({pct}%)[/{color}]",
            title=f"Quiz — {topic}",
        )
    )

    # What to review
    if to_review:
        console.print("\n[bold]Topics to review:[/bold]")
        for item in to_review:
            console.print(f"  • {item}")
    else:
        console.print("\n[bold green]Excellent! No topics need review.[/bold green]")


def run_quiz(
    llm: BaseChatModel,
    lesson: str,
    topic: str,
    n: int,
) -> None:
    """Full quiz flow: generate → ask → grade → show results."""
    console.print(f"\n[bold cyan][quiz][/bold cyan] Generating {n} question(s)…")
    questions = generate_quiz(llm, lesson, n)

    if not questions:
        console.print("[yellow]No quiz questions generated.[/yellow]")
        return

    user_answers = ask_questions(questions)

    console.print("\n[bold cyan][quiz][/bold cyan] Grading…")
    grades = grade_answers(llm, questions, user_answers)

    show_results(questions, user_answers, grades, topic)
