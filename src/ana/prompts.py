"""Prompt templates for all modes and nodes."""

from __future__ import annotations

ANSWER_PLAN = """\
Create a concise numbered plan (max 5 steps) to answer this question thoroughly.

Question: {question}

Output ONLY the numbered plan. No explanations, no preamble.
"""

ANSWER_GENERATE = """\
Answer the following question using the plan below.
{research_section}
Plan:
{plan}

Question: {question}
{critique_section}
Write a clear, direct answer (150–400 words). Use markdown formatting.
"""

ANSWER_REFLECT = """\
Review this draft answer for the question below and suggest 2–3 specific, \
actionable improvements. Be concise.

Question: {question}

Draft:
{draft}

Output ONLY the critique — numbered list of improvements.
"""

COMPARE_PLAN = """\
Create a concise numbered plan (max 5 steps) to compare {thing_a} vs {thing_b}.

Cover: key differences, use-cases, trade-offs, when to choose each.
Output ONLY the numbered plan.
"""

COMPARE_GENERATE = """\
Produce a structured comparison of **{thing_a}** vs **{thing_b}** using the plan.
{research_section}
Plan:
{plan}
{critique_section}
Structure your output with these exact sections:
## Overview
(2–3 sentences each)

## Comparison Table
| Dimension | {thing_a} | {thing_b} |
|-----------|-----------|-----------|
(at least 6 meaningful rows)

## Key Differences
(bullet list)

## When to Use {thing_a}
(bullet list)

## When to Use {thing_b}
(bullet list)

## Summary
(2–3 sentences)
"""

COMPARE_REFLECT = """\
Review this comparison of {thing_a} vs {thing_b} and suggest 2–3 specific \
improvements (missing dimensions, inaccuracies, clarity).

Draft:
{draft}

Output ONLY the numbered critique.
"""

STUDY_PLAN = """\
Create a concise numbered lesson plan (max 5 steps) to teach: {topic}

Cover: core concepts, analogies, examples, common pitfalls.
Output ONLY the numbered plan.
"""

STUDY_GENERATE = """\
Write a clear teaching lesson on **{topic}** using the plan below.
{research_section}
Plan:
{plan}
{critique_section}
Structure your output:
## Lesson: {topic}
(Clear explanation with examples and analogies — 300–600 words)

## Key Takeaways
- (5–7 bullet points)

## Common Pitfalls
- (2–4 bullet points)
"""

STUDY_REFLECT = """\
Review this lesson on {topic}. Suggest 2–3 improvements: clarity, missing \
concepts, better examples.

Draft:
{draft}

Output ONLY the numbered critique.
"""

RESEARCH_PLAN_QUERIES = """\
Generate up to 3 short, specific web search queries to gather facts for:

Task: {question}
Plan: {plan}

Output ONLY a JSON array of strings. Example: ["query 1", "query 2", "query 3"]
"""

RESEARCH_CRITIQUE_QUERIES = """\
Given this critique of the draft, generate up to 2 focused web search queries \
to find information that addresses the critique.

Critique: {critique}
Topic: {question}

Output ONLY a JSON array of strings.
"""

QUIZ_GENERATE = """\
Based on this lesson, generate exactly {n} quiz questions to test understanding.

Lesson:
{lesson}

Output a JSON array of objects with this schema:
[
  {{"question": "...", "answer": "...", "explanation": "..."}}
]

Make questions progressively harder. Mix conceptual and applied questions.
Output ONLY valid JSON.
"""

QUIZ_GRADE = """\
Grade these quiz answers. For each item, decide if the student's answer is \
correct or partially correct given the expected answer and explanation.

Questions and answers:
{qa_pairs}

Output a JSON array of grade objects:
[
  {{"index": 0, "score": 1, "feedback": "..."}}
]
score: 1 = correct, 0.5 = partially correct, 0 = incorrect.
Output ONLY valid JSON.
"""

def build_research_section(sources: list) -> str:
    if not sources:
        return ""
    lines = ["", "Research sources (use inline citations [N]):", ""]
    for i, s in enumerate(sources, 1):
        lines.append(f"[{i}] {s.title} — {s.url}")
        lines.append(f"    {s.snippet[:200]}")
    lines.append("")
    return "\n".join(lines)


def build_critique_section(critique: str | None) -> str:
    if not critique:
        return ""
    return f"\nAddress this critique in your revision:\n{critique}\n"
