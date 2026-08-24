import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.matcher import build_match_prompt, compute_match, match_with_fallback  # noqa: E402


def test_perfect_overlap_scores_ten():
    result = match_with_fallback(
        resume_skills=["python", "fastapi", "sql"],
        jd_skills=["python", "fastapi", "sql"],
    )
    assert result["score"] == 10
    assert result["method"] == "fallback"
    assert result["missing_skills"] == []


def test_zero_overlap_scores_one():
    result = match_with_fallback(
        resume_skills=["java", "spring"],
        jd_skills=["python", "django"],
    )
    assert result["score"] == 1
    assert set(result["missing_skills"]) == {"django", "python"}


def test_partial_overlap_is_between_bounds():
    result = match_with_fallback(
        resume_skills=["python", "sql"],
        jd_skills=["python", "sql", "aws", "docker"],
    )
    assert 1 < result["score"] < 10


def test_empty_jd_skills_handled_without_crash():
    result = match_with_fallback(resume_skills=["python"], jd_skills=[])
    assert result["score"] == 1  # no requirements -> can't measure overlap, be conservative


def test_compute_match_falls_back_when_llm_unavailable():
    # No ANTHROPIC_API_KEY in this environment / anthropic may be uninstalled,
    # so prefer_llm=True must still return a usable result via fallback.
    result = compute_match(
        resume_text="Python, FastAPI, PostgreSQL developer",
        jd_text="Looking for a Python and FastAPI backend engineer",
        resume_skills=["python", "fastapi", "postgresql"],
        jd_skills=["python", "fastapi"],
        prefer_llm=True,
    )
    assert result["score"] >= 1
    assert result["method"] in ("llm", "fallback")


def test_build_match_prompt_contains_both_texts():
    prompt = build_match_prompt("MY RESUME CONTENT", "MY JD CONTENT")
    assert "MY RESUME CONTENT" in prompt
    assert "MY JD CONTENT" in prompt


if __name__ == "__main__":
    import inspect
    import sys as _sys

    failures = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and inspect.isfunction(fn):
            try:
                fn()
                print(f"PASS {name}")
            except AssertionError as e:
                failures += 1
                print(f"FAIL {name}: {e}")
    if failures:
        _sys.exit(1)
    print(f"\nAll tests passed.")
