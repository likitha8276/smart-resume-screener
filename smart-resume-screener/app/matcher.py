"""
matcher.py
----------
Computes a 1-10 fit score + justification for a (resume, job description) pair.

Primary path : Claude (Anthropic API) does semantic matching and returns
                structured JSON.
Fallback path: deterministic keyword-overlap scorer, used when no API key
                is configured or the LLM call fails/errors. Mirrors the
                "rule-based fallback when the AI service is unavailable"
                pattern from the DataSense project this repo pairs with.

Both paths return the exact same shape so callers (API layer, dashboard,
tests) never need to know which one ran:

{
    "score": int (1-10),
    "justification": str,
    "matched_skills": [str, ...],
    "missing_skills": [str, ...],
    "method": "llm" | "fallback",
}
"""

from __future__ import annotations

import json
import os
from typing import Optional

try:
    import anthropic  # optional; only needed for the LLM path
except ImportError:  # pragma: no cover
    anthropic = None

CLAUDE_MODEL = os.environ.get("CLAUDE_MODEL", "claude-sonnet-5")

MATCH_SYSTEM_PROMPT = """You are a precise, unbiased technical recruiter. \
You compare a candidate's resume against a job description and produce a \
calibrated fit score. Be skeptical of buzzword-stuffing: only credit a \
skill if the resume demonstrates it (a project, role, or explicit skill \
listing), not just if the word appears once in passing. Score based on: \
(1) required skill overlap, (2) depth of relevant project/work experience, \
(3) seniority/education fit. Respond with ONLY a JSON object, no prose, no \
markdown fences, matching this exact schema:
{
  "score": <integer 1-10>,
  "justification": "<2-4 sentences explaining the score, citing specific \
resume evidence>",
  "matched_skills": ["<skill>", ...],
  "missing_skills": ["<required skill the resume does not demonstrate>", ...]
}"""

MATCH_USER_PROMPT_TEMPLATE = """JOB DESCRIPTION:
{jd_text}

---

CANDIDATE RESUME:
{resume_text}

---

Rate this candidate's fit for the role on a 1-10 scale and return the JSON \
object described in your instructions."""


def build_match_prompt(resume_text: str, jd_text: str) -> str:
    """Exposed separately so the exact prompt sent to the LLM is inspectable
    and testable without making a network call."""
    return MATCH_USER_PROMPT_TEMPLATE.format(
        jd_text=jd_text.strip(), resume_text=resume_text.strip()
    )


def match_with_llm(resume_text: str, jd_text: str) -> dict:
    """Calls the Anthropic API. Raises on any failure — caller decides
    whether to fall back."""
    if anthropic is None:
        raise RuntimeError("anthropic package not installed")

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        raise RuntimeError("ANTHROPIC_API_KEY not set")

    client = anthropic.Anthropic(api_key=api_key)
    response = client.messages.create(
        model=CLAUDE_MODEL,
        max_tokens=500,
        system=MATCH_SYSTEM_PROMPT,
        messages=[
            {"role": "user", "content": build_match_prompt(resume_text, jd_text)}
        ],
    )

    raw = "".join(
        block.text for block in response.content if getattr(block, "type", "") == "text"
    ).strip()
    raw = raw.removeprefix("```json").removeprefix("```").removesuffix("```").strip()

    parsed = json.loads(raw)
    return {
        "score": int(parsed["score"]),
        "justification": parsed["justification"],
        "matched_skills": parsed.get("matched_skills", []),
        "missing_skills": parsed.get("missing_skills", []),
        "method": "llm",
    }


def match_with_fallback(resume_skills: list[str], jd_skills: list[str]) -> dict:
    """
    Deterministic keyword-overlap scorer. No network, no API key needed.
    score = round(1 + 9 * overlap_ratio) so it always lands in [1, 10]
    even with zero overlap, mirroring the LLM scale.
    """
    resume_set = {s.lower() for s in resume_skills}
    jd_set = {s.lower() for s in jd_skills}

    matched = sorted(resume_set & jd_set)
    missing = sorted(jd_set - resume_set)

    if not jd_set:
        overlap_ratio = 0.0
    else:
        overlap_ratio = len(matched) / len(jd_set)

    score = round(1 + 9 * overlap_ratio)
    score = max(1, min(10, score))

    if jd_set:
        justification = (
            f"Rule-based match: {len(matched)}/{len(jd_set)} required skills found "
            f"in the resume ({', '.join(matched) if matched else 'none'}). "
            f"Missing: {', '.join(missing) if missing else 'none'}. "
            "This is a keyword-overlap estimate — no AI service was available."
        )
    else:
        justification = (
            "Rule-based match: the job description listed no recognizable "
            "required skills from the taxonomy, so no overlap could be computed."
        )

    return {
        "score": score,
        "justification": justification,
        "matched_skills": matched,
        "missing_skills": missing,
        "method": "fallback",
    }


def compute_match(
    resume_text: str,
    jd_text: str,
    resume_skills: list[str],
    jd_skills: list[str],
    prefer_llm: bool = True,
) -> dict:
    """Single entry point used by the API layer. Tries the LLM first (if
    requested and configured), transparently falls back on any failure."""
    if prefer_llm:
        try:
            return match_with_llm(resume_text, jd_text)
        except Exception as exc:  # noqa: BLE001 - deliberately broad; any
            # LLM failure (no key, network error, bad JSON, rate limit) should
            # degrade gracefully rather than break the request.
            fallback = match_with_fallback(resume_skills, jd_skills)
            fallback["justification"] = (
                f"[LLM unavailable: {exc}] " + fallback["justification"]
            )
            return fallback
    return match_with_fallback(resume_skills, jd_skills)
