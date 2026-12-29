# AI agents (LangGraph)

All agents live in `backend/apps/ai/`. Each is a compiled LangGraph `StateGraph` built by a function in `graphs/`, taking an `LLMService` instance:

```python
from apps.ai.graphs import build_course_designer
from apps.ai.llm import LLMService

graph = build_course_designer(LLMService())          # provider from settings
state = graph.invoke({"topic": "SQL for analysts", "level": "beginner", "weeks": 4})
state["outline"], state["review"], state["trace"]
```

Every node is wrapped by `@traced`, which appends `{node, label, detail, ms}` to the state's `trace` through a list-concatenating reducer. The trace is stored with each job or tutor message and shown in the UI ("How this answer was put together", and the numbered steps in AI Studio).

## Provider layer

`llm.py → LLMService` offers two calls to graph nodes:

| Call | Online behaviour | Offline behaviour |
|---|---|---|
| `structured(schema, system=, prompt=, fallback=)` | `chat_model.with_structured_output(schema).invoke(...)`, validated as Pydantic | `fallback()` |
| `text(system=, messages=, fallback=)` | `chat_model.invoke(...)` | `fallback()` |

- `AI_PROVIDER`: `offline` (default), `openai` or `anthropic`. `AI_MODEL` overrides the default model (`gpt-4.1-mini` or `claude-haiku-5-5`).
- If a provider call raises and `AI_FALLBACK_ON_ERROR=true` (the default), the offline fallback answers, so a flaky provider degrades output quality instead of breaking the feature.
- `offline.py` is a deterministic engine: template-driven course design, rule-based review, extractive quiz generation from lesson text, rubric-keyword grading and extractive tutoring. Its output is stable for the same input, which makes every graph testable in CI without keys.

Tests drive the online code path with a fake chat model (`apps/ai/tests/fakes.py`) to prove revision loops, repairs and fallbacks.

## Course Designer

```mermaid
graph TD;
    __start__([start]) --> analyze_brief --> draft_outline --> review_outline;
    review_outline -. approved or budget spent .-> finalize --> __end__([end]);
    review_outline -. issues .-> revise_outline --> review_outline;
```

- **analyze_brief** normalises level and weeks (1–12) and builds the brief.
- **draft_outline** produces a `CourseOutline` (title, description, objectives, modules → lessons with Markdown content).
- **review_outline** always applies deterministic quality rules: module count for the duration, at least 2 lessons per module, no duplicate titles, at least 3 objectives, enough study time. With a real model it also gets an LLM critique, and both must approve.
- **revise_outline** fixes every listed issue. It loops until approved or `AI_MAX_REVISIONS` is reached.
- **finalize** computes stats. `POST /api/courses/{slug}/apply-outline/` turns the result into modules and lessons.

## Tutor (RAG with guardrails)

```mermaid
graph TD;
    __start__([start]) --> guardrail;
    guardrail -.-> refuse --> __end__([end]);
    guardrail -.-> classify_intent;
    classify_intent -.-> retrieve_materials --> generate_answer --> __end__;
    classify_intent -.-> lookup_course_facts --> generate_answer;
    classify_intent -.-> smalltalk --> __end__;
```

- **guardrail** blocks requests to complete graded work or reveal answers, abuse such as "hack the grading system", and empty or oversized input. It redirects to genuine help.
- **classify_intent** routes to `concept`, `logistics` or `smalltalk` (LLM with a rule-based fallback).
- **retrieve_materials** is a two-stage retrieval in `retrieval.py`:
  1. PostgreSQL full-text search ranks the course's lessons. It uses `to_tsvector('english', title || content)` against an OR-`tsquery`, with the same expression as the `lesson_search_idx` GIN index.
  2. The best lessons are split into paragraphs and re-ranked by term overlap. The top passages become the prompt context.
- **lookup_course_facts** collects the learner's own deadlines, submission state, grades, recent announcements and progress.
- **generate_answer** answers only from the context and facts, with the last 6 messages as history, citing lessons. Citations are returned as structured `{lesson_id, title}` and rendered as links.

## Quiz Generator

```mermaid
graph TD;
    __start__([start]) --> extract_concepts --> generate_questions --> validate_questions;
    validate_questions -.-> finalize --> __end__([end]);
    validate_questions -. problems .-> repair_questions --> validate_questions;
```

Validation is deterministic: exactly four distinct non-empty options, a valid answer index, no duplicate prompts, and the requested count. A model can never ship a broken quiz. Jobs save the result as a **draft** `Quiz` linked to the lesson, for the instructor to review and publish.

## Grading Assistant

```mermaid
graph TD;
    __start__([start]) --> parse_rubric --> evaluate_submission --> calibrate --> __end__([end]);
```

- **parse_rubric** turns the assignment's grading criteria into a list, stripping bullets and point suffixes. It falls back to four generic criteria when the rubric is empty.
- **evaluate_submission** scores each criterion from 0 to 1 with a one-line justification, and writes feedback, strengths and improvements.
- **calibrate** clamps scores and pulls the headline score back to the per-criterion evidence when they disagree by more than 10%. It rounds to 0.5.

The instructor always sees the suggestion first. "Use this suggestion" only pre-fills the grade form.

## Adding an agent

1. Define a Pydantic output schema in `schemas.py` and an offline fallback in `offline.py`.
2. Build the graph in `graphs/<name>.py`, using `@traced` on every node, and register it in `graphs/GRAPH_BUILDERS`.
3. For background work, add an `AIJob.Kind`, an input serializer in `serializers.py` and a runner in `services.RUNNERS`.
4. Test the offline path and the online path with `FakeChatModel`.

Diagrams for every graph are also served live from `GET /api/ai/graphs/` as Mermaid, generated from the compiled graphs.
